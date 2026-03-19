from flask import abort, current_app, request, send_from_directory
from sqlalchemy.orm import joinedload
from werkzeug.utils import safe_join

from .db import get_session
from .models import Site
from .storage import user_current_site_dir


def extract_site_slug(host: str, sites_domain: str) -> str | None:
    clean_host = host.split(":", 1)[0].strip().lower()
    suffix = f".{sites_domain.lower()}"
    if not clean_host.endswith(suffix):
        return None

    slug = clean_host[: -len(suffix)]
    if not slug or "." in slug:
        return None
    return slug


def maybe_serve_site():
    slug = extract_site_slug(request.host, current_app.config["SITES_DOMAIN"])
    if not slug:
        return None

    db = get_session()
    site = (
        db.query(Site)
        .options(joinedload(Site.user))
        .filter(Site.slug == slug)
        .first()
    )

    if not site or site.status != "active" or not site.user or site.user.status != "approved":
        abort(404)

    site_root = user_current_site_dir(current_app.config, site.user)
    if not site_root.exists():
        abort(404)

    requested_path = request.path.lstrip("/")
    if not requested_path or request.path.endswith("/"):
        requested_path = f"{requested_path.rstrip('/') + '/' if requested_path else ''}index.html"

    safe_path = safe_join(site_root, requested_path)
    if not safe_path:
        abort(404)
    from pathlib import Path
    if not Path(safe_path).exists() or not Path(safe_path).is_file():
        abort(404)

    response = send_from_directory(site_root, requested_path, conditional=True)
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
