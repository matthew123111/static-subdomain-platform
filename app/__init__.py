import re
from uuid import uuid4

from flask import Flask, request
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config
from .db import SessionLocal, get_session, init_db
from .models import Site, User
from .routes import panel
from .security import hash_password, normalize_email, normalize_username
from .site_router import maybe_serve_site
from .storage import prepare_user_dirs, site_storage_path


def ensure_bootstrap_admin(app) -> None:
    db = get_session()
    email = normalize_email(app.config["ADMIN_EMAIL"])
    password = app.config["ADMIN_PASSWORD"]
    base_username = email.split("@", 1)[0].lower()
    base_username = re.sub(r"[^a-z0-9-]+", "-", base_username).strip("-") or "admin"
    base_username = base_username[:32]

    admin = db.query(User).filter(User.email == email).first()
    if not admin:
        username = base_username
        if db.query(User).filter(User.username == username).first():
            username = f"{base_username[:25]}-{uuid4().hex[:6]}"
        admin = User(
            public_id="bootstrap-admin",
            username=normalize_username(username),
            email=email,
            password_hash=hash_password(password),
            status="approved",
            is_admin=True,
        )
        db.add(admin)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            admin = db.query(User).filter(User.email == email).first()
            if not admin:
                raise
        else:
            site = Site(user=admin, storage_path=site_storage_path(admin), status="inactive")
            db.add(site)
            prepare_user_dirs(app.config, admin)
            db.commit()
            return

    changed = False
    if not admin.is_admin:
        admin.is_admin = True
        changed = True
    if admin.status != "approved":
        admin.status = "approved"
        changed = True
    if admin.site is None:
        db.add(Site(user=admin, storage_path=site_storage_path(admin), status="inactive"))
        changed = True
    if changed:
        prepare_user_dirs(app.config, admin)
        db.commit()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    if app.config["PANEL_DOMAIN"] in {"localhost", "127.0.0.1"}:
        app.config["SESSION_COOKIE_SECURE"] = False

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    init_db(app)
    ensure_bootstrap_admin(app)

    @app.before_request
    def serve_site_requests():
        return maybe_serve_site()

    @app.after_request
    def apply_security_headers(response):
        host = request.host.split(":", 1)[0].lower()
        if host == app.config["PANEL_DOMAIN"] or host in {"localhost", "127.0.0.1"}:
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Content-Security-Policy"] = app.config["PANEL_CSP"]
        else:
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.teardown_appcontext
    def cleanup_session(_exception=None):
        SessionLocal.remove()

    app.register_blueprint(panel)
    return app
