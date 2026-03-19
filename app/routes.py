from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from .db import get_session
from .models import AuditLog, Site, User, utcnow
from .security import (
    admin_required,
    current_user,
    ensure_csrf_token,
    hash_password,
    login_required,
    login_user,
    logout_user,
    normalize_email,
    normalize_slug,
    normalize_username,
    password_matches,
    validate_csrf,
    validate_email,
    validate_slug,
    validate_username,
)
from .storage import (
    StorageValidationError,
    calculate_storage_usage,
    delete_published_site,
    has_published_content,
    prepare_user_dirs,
    site_storage_path,
    store_site_upload,
)
from .utils import format_bytes, fqdn_for_slug, get_client_ip, is_rate_limited, record_audit, record_rate_limit_event


panel = Blueprint("panel", __name__)


def get_or_create_site(db, user) -> Site:
    site = user.site
    if site:
        return site

    site = Site(
        user=user,
        storage_path=site_storage_path(user),
        status="inactive",
    )
    db.add(site)
    prepare_user_dirs(current_app.config, user)
    return site


def sync_site_state(user, site) -> None:
    if site.status == "disabled":
        return
    if user.status == "approved" and has_published_content(current_app.config, user):
        site.status = "active"
    else:
        site.status = "inactive"


@panel.before_app_request
def load_current_user():
    g.current_user = None
    user_id = session.get("user_id")
    if not user_id:
        return

    db = get_session()
    user = (
        db.query(User)
        .options(joinedload(User.site))
        .filter(User.id == user_id)
        .first()
    )
    if user:
        g.current_user = user
        session["is_admin"] = user.is_admin


@panel.app_context_processor
def inject_globals():
    return {
        "app_name": current_app.config["APP_NAME"],
        "panel_domain": current_app.config["PANEL_DOMAIN"],
        "sites_domain": current_app.config["SITES_DOMAIN"],
        "csrf_token": ensure_csrf_token,
        "current_user": current_user(),
    }


@panel.app_template_filter("bytesize")
def bytesize_filter(value):
    return format_bytes(int(value or 0))


@panel.route("/healthz")
def healthz():
    return jsonify({"ok": True, "app": current_app.config["APP_NAME"]})


@panel.route("/")
def home():
    user = current_user()
    if user:
        return redirect(url_for("panel.admin_dashboard" if user.is_admin else "panel.user_dashboard"))
    return render_template("index.html")


@panel.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user():
        return redirect(url_for("panel.user_dashboard"))

    db = get_session()
    if request.method == "POST":
        if not validate_csrf():
            abort(400)

        ip_key = f"signup:{get_client_ip()}"
        if is_rate_limited(
            db,
            action="signup",
            key=ip_key,
            limit=current_app.config["SIGNUP_RATE_LIMIT"],
            window_seconds=current_app.config["RATE_LIMIT_WINDOW_SECONDS"],
        ):
            flash("Too many signup attempts. Try again later.", "error")
            return render_template("signup.html")

        username = normalize_username(request.form.get("username", ""))
        email = normalize_email(request.form.get("email", ""))
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = [
            validate_username(username),
            validate_email(email),
        ]
        if len(password) < 12:
            errors.append("Password must be at least 12 characters.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if db.query(User).filter(User.username == username).first():
            errors.append("That username is already in use.")
        if db.query(User).filter(User.email == email).first():
            errors.append("That email address is already registered.")

        errors = [error for error in errors if error]
        if errors:
            for error in errors:
                flash(error, "error")
            record_rate_limit_event(db, "signup", ip_key, False)
            db.commit()
            return render_template("signup.html")

        user = User(
            public_id=str(uuid4()),
            username=username,
            email=email,
            password_hash=hash_password(password),
            status="approved" if not current_app.config["REQUIRE_APPROVAL"] else "pending",
        )
        db.add(user)
        db.flush()

        site = Site(user=user, storage_path=site_storage_path(user), status="inactive")
        db.add(site)
        prepare_user_dirs(current_app.config, user)

        record_audit(db, "signup", "user", str(user.id), f"User {user.email} signed up.", actor=user)
        record_rate_limit_event(db, "signup", ip_key, True)
        db.commit()

        login_user(user)
        if user.status == "approved":
            flash("Account created. You can claim your subdomain now.", "success")
        else:
            flash("Account created. Wait for admin approval before publishing.", "success")
        return redirect(url_for("panel.user_dashboard"))

    return render_template("signup.html")


def _handle_login(admin_only: bool = False):
    if current_user():
        user = current_user()
        if admin_only and user.is_admin:
            return redirect(url_for("panel.admin_dashboard"))
        if not admin_only:
            return redirect(url_for("panel.admin_dashboard" if user.is_admin else "panel.user_dashboard"))

    db = get_session()
    template_name = "admin_login.html" if admin_only else "login.html"
    if request.method == "POST":
        if not validate_csrf():
            abort(400)

        ip_key = f"login:{get_client_ip()}"
        if is_rate_limited(
            db,
            action="login",
            key=ip_key,
            limit=current_app.config["LOGIN_RATE_LIMIT"],
            window_seconds=current_app.config["RATE_LIMIT_WINDOW_SECONDS"],
        ):
            flash("Too many login attempts. Try again later.", "error")
            return render_template(template_name)

        email = normalize_email(request.form.get("email", ""))
        password = request.form.get("password", "")

        user = db.query(User).options(joinedload(User.site)).filter(User.email == email).first()
        if not user or not password_matches(user.password_hash, password):
            record_rate_limit_event(db, "login", ip_key, False)
            db.commit()
            flash("Invalid email or password.", "error")
            return render_template(template_name)

        if admin_only and not user.is_admin:
            record_rate_limit_event(db, "login", ip_key, False)
            db.commit()
            flash("That account is not an admin.", "error")
            return render_template(template_name)

        user.last_login_at = utcnow()
        login_user(user)
        record_audit(db, "login", "user", str(user.id), f"User {user.email} logged in.", actor=user)
        record_rate_limit_event(db, "login", ip_key, True)
        db.commit()

        return redirect(url_for("panel.admin_dashboard" if user.is_admin else "panel.user_dashboard"))

    return render_template(template_name)


@panel.route("/login", methods=["GET", "POST"])
def login():
    return _handle_login(admin_only=False)


@panel.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return _handle_login(admin_only=True)


@panel.route("/logout", methods=["POST"])
def logout():
    if not validate_csrf():
        abort(400)
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("panel.home"))


@panel.route("/dashboard")
@login_required
def user_dashboard():
    db = get_session()
    user = db.query(User).options(joinedload(User.site)).filter(User.id == current_user().id).first()
    site = user.site or get_or_create_site(db, user)
    full_domain = fqdn_for_slug(site.slug, current_app.config["SITES_DOMAIN"]) if site.slug else None
    can_publish = user.status == "approved" and site.status != "disabled"
    publish_label = {
        "inactive": "Not published",
        "active": "Published",
        "disabled": "Disabled by admin",
    }.get(site.status, site.status.title())

    return render_template(
        "user/dashboard.html",
        site=site,
        user=user,
        full_domain=full_domain,
        can_publish=can_publish,
        publish_label=publish_label,
        max_upload_mb=current_app.config["MAX_UPLOAD_MB"],
        max_total_mb=current_app.config["MAX_TOTAL_MB_PER_USER"],
        reserved_slugs=sorted(current_app.config["RESERVED_SLUGS"]),
    )


@panel.route("/site/claim", methods=["POST"])
@login_required
def claim_site():
    if not validate_csrf():
        abort(400)

    db = get_session()
    user = db.query(User).options(joinedload(User.site)).filter(User.id == current_user().id).first()
    site = get_or_create_site(db, user)

    if user.status != "approved":
        flash("Your account must be approved before you can claim a subdomain.", "error")
        return redirect(url_for("panel.user_dashboard"))

    slug = normalize_slug(request.form.get("slug", ""))
    error = validate_slug(slug, current_app.config)
    if error:
        flash(error, "error")
        return redirect(url_for("panel.user_dashboard"))

    existing = db.query(Site).filter(Site.slug == slug, Site.user_id != user.id).first()
    if existing:
        flash("That subdomain is already taken.", "error")
        return redirect(url_for("panel.user_dashboard"))

    site.slug = slug
    sync_site_state(user, site)
    record_audit(db, "subdomain_claim", "site", str(site.id or "pending"), f"{user.email} claimed {slug}.", actor=user)
    db.commit()

    flash(f"Subdomain saved: {fqdn_for_slug(slug, current_app.config['SITES_DOMAIN'])}", "success")
    return redirect(url_for("panel.user_dashboard"))


@panel.route("/site/upload", methods=["POST"])
@login_required
def upload_site():
    if not validate_csrf():
        abort(400)

    db = get_session()
    user = db.query(User).options(joinedload(User.site)).filter(User.id == current_user().id).first()
    site = get_or_create_site(db, user)

    if user.status != "approved":
        flash("Your account is not approved for publishing.", "error")
        return redirect(url_for("panel.user_dashboard"))
    if site.status == "disabled":
        flash("This site is disabled by an admin. Contact support before republishing.", "error")
        return redirect(url_for("panel.user_dashboard"))
    if not site.slug:
        flash("Claim a subdomain before uploading a site.", "error")
        return redirect(url_for("panel.user_dashboard"))

    uploaded_file = request.files.get("site_file")
    try:
        result = store_site_upload(current_app.config, user, uploaded_file)
    except StorageValidationError as exc:
        site.last_error = str(exc)
        db.commit()
        flash(str(exc), "error")
        return redirect(url_for("panel.user_dashboard"))

    site.uploaded_filename = result["uploaded_filename"]
    site.content_bytes = result["content_bytes"]
    site.storage_path = result["storage_path"]
    site.status = "active"
    site.published_at = utcnow()
    site.disabled_at = None
    site.last_error = None
    user.storage_used_bytes = calculate_storage_usage(current_app.config, user)

    record_audit(
        db,
        "publish",
        "site",
        str(site.id),
        f"{user.email} published {fqdn_for_slug(site.slug, current_app.config['SITES_DOMAIN'])}.",
        actor=user,
    )
    db.commit()

    flash("Site published successfully.", "success")
    return redirect(url_for("panel.user_dashboard"))


@panel.route("/site/delete", methods=["POST"])
@login_required
def delete_site():
    if not validate_csrf():
        abort(400)

    db = get_session()
    user = db.query(User).options(joinedload(User.site)).filter(User.id == current_user().id).first()
    site = get_or_create_site(db, user)

    delete_published_site(current_app.config, user)
    site.status = "inactive"
    site.content_bytes = 0
    site.published_at = None
    site.uploaded_filename = None
    site.last_error = None
    user.storage_used_bytes = 0

    record_audit(db, "delete", "site", str(site.id), f"{user.email} deleted their published site.", actor=user)
    db.commit()

    flash("Published site deleted.", "success")
    return redirect(url_for("panel.user_dashboard"))


@panel.route("/admin")
@admin_required
def admin_dashboard():
    db = get_session()
    query = request.args.get("q", "").strip().lower()

    user_query = db.query(User).options(joinedload(User.site))
    if query:
        user_query = user_query.outerjoin(Site).filter(
            or_(
                User.username.ilike(f"%{query}%"),
                User.email.ilike(f"%{query}%"),
                Site.slug.ilike(f"%{query}%"),
            )
        )

    users = user_query.order_by(User.created_at.desc()).limit(100).all()
    sites = (
        db.query(Site)
        .options(joinedload(Site.user))
        .order_by(Site.updated_at.desc())
        .limit(100)
        .all()
    )
    audit_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()

    stats = {
        "users": db.query(User).count(),
        "approved_users": db.query(User).filter(User.status == "approved").count(),
        "sites_live": db.query(Site).filter(Site.status == "active").count(),
        "storage_used": sum(user.storage_used_bytes for user in users),
    }

    return render_template(
        "admin/dashboard.html",
        users=users,
        sites=sites,
        audit_logs=audit_logs,
        stats=stats,
        query=query,
    )


@panel.route("/admin/users/<int:user_id>/status", methods=["POST"])
@admin_required
def admin_update_user_status(user_id: int):
    if not validate_csrf():
        abort(400)

    db = get_session()
    actor = db.query(User).filter(User.id == current_user().id).first()
    target = db.query(User).options(joinedload(User.site)).filter(User.id == user_id).first()
    if not target:
        abort(404)

    action = request.form.get("action", "")
    if actor.id == target.id and action in {"deny", "suspend"}:
        flash("You cannot deny or suspend your own admin account.", "error")
        return redirect(url_for("panel.admin_dashboard"))

    if action == "approve":
        target.status = "approved"
        target.approved_at = utcnow()
        target.denied_at = None
        target.suspended_at = None
        if target.site:
            sync_site_state(target, target.site)
    elif action == "deny":
        if target.is_admin:
            flash("Bootstrap admins cannot be denied.", "error")
            return redirect(url_for("panel.admin_dashboard"))
        target.status = "denied"
        target.denied_at = utcnow()
    elif action == "suspend":
        if target.is_admin:
            flash("Bootstrap admins cannot be suspended.", "error")
            return redirect(url_for("panel.admin_dashboard"))
        target.status = "suspended"
        target.suspended_at = utcnow()
    elif action == "pending":
        if target.is_admin:
            flash("Bootstrap admins cannot be moved back to pending.", "error")
            return redirect(url_for("panel.admin_dashboard"))
        target.status = "pending"
    else:
        abort(400)

    record_audit(db, "user_status", "user", str(target.id), f"{actor.email} set {target.email} to {target.status}.", actor=actor)
    db.commit()

    flash(f"{target.email} is now {target.status}.", "success")
    return redirect(url_for("panel.admin_dashboard"))


@panel.route("/admin/sites/<int:site_id>/status", methods=["POST"])
@admin_required
def admin_update_site_status(site_id: int):
    if not validate_csrf():
        abort(400)

    db = get_session()
    actor = db.query(User).filter(User.id == current_user().id).first()
    site = db.query(Site).options(joinedload(Site.user)).filter(Site.id == site_id).first()
    if not site:
        abort(404)

    action = request.form.get("action", "")
    if action == "enable":
        if site.user.status != "approved":
            flash("Approve the user before enabling the site.", "error")
            return redirect(url_for("panel.admin_dashboard"))
        if has_published_content(current_app.config, site.user):
            site.status = "active"
            site.disabled_at = None
        else:
            site.status = "inactive"
    elif action == "disable":
        site.status = "disabled"
        site.disabled_at = utcnow()
    elif action == "delete":
        delete_published_site(current_app.config, site.user)
        site.status = "inactive"
        site.content_bytes = 0
        site.uploaded_filename = None
        site.published_at = None
        site.last_error = None
        site.user.storage_used_bytes = 0
    else:
        abort(400)

    record_audit(db, "site_status", "site", str(site.id), f"{actor.email} ran {action} on site {site.slug or 'unclaimed'}.", actor=actor)
    db.commit()

    flash("Site updated.", "success")
    return redirect(url_for("panel.admin_dashboard"))
