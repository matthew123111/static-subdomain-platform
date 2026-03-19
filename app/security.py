import re
import secrets
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: str) -> str:
    return value.strip().lower()


def normalize_username(value: str) -> str:
    return value.strip().lower()


def normalize_slug(value: str) -> str:
    return value.strip().lower()


def validate_email(value: str) -> str | None:
    if not value:
        return "Email is required."
    if len(value) > 255 or not EMAIL_RE.match(value):
        return "Enter a valid email address."
    return None


def validate_username(value: str) -> str | None:
    if not value:
        return "Username is required."
    if len(value) < 3 or len(value) > 32:
        return "Username must be 3 to 32 characters."
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,30}[a-z0-9])?", value):
        return "Username may contain lowercase letters, numbers, and hyphens only."
    return None


def validate_slug(value: str, config) -> str | None:
    if not value:
        return "Subdomain slug is required."
    min_len = config["MIN_SLUG_LENGTH"]
    max_len = config["MAX_SLUG_LENGTH"]
    if len(value) < min_len or len(value) > max_len:
        return f"Subdomain slug must be {min_len} to {max_len} characters."
    if value in config["RESERVED_SLUGS"]:
        return "That subdomain is reserved."
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,28}[a-z0-9])?", value):
        return "Use lowercase letters, numbers, and hyphens only. Do not start or end with a hyphen."
    return None


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def password_matches(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def ensure_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> bool:
    token = session.get("_csrf_token")
    submitted = request.form.get("csrf_token", "")
    return bool(token and submitted and secrets.compare_digest(token, submitted))


def login_user(user) -> None:
    session.clear()
    session["_csrf_token"] = secrets.token_urlsafe(32)
    session["user_id"] = user.id
    session["is_admin"] = user.is_admin
    session.permanent = True


def logout_user() -> None:
    session.clear()


def current_user():
    return getattr(g, "current_user", None)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Log in to continue.", "error")
            return redirect(url_for("panel.login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Log in as an admin to continue.", "error")
            return redirect(url_for("panel.admin_login"))
        if not user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
