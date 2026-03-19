#!/usr/bin/env python3
import argparse
import io
import random
import re
import string
import sys
import zipfile

import requests


def extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    if not match:
        raise RuntimeError("Could not find CSRF token in response.")
    return match.group(1)


def random_suffix(length: int = 8) -> str:
    return "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(length))


def request(session: requests.Session, method: str, base_url: str, host: str, path: str, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers["Host"] = host
    response = session.request(method, f"{base_url.rstrip('/')}{path}", headers=headers, allow_redirects=True, **kwargs)
    response.raise_for_status()
    return response


def find_user_action_id(admin_html: str, email: str) -> int:
    pattern = re.compile(rf"<tr>.*?{re.escape(email)}.*?action=\"/admin/users/(\d+)/status\"", re.S)
    match = pattern.search(admin_html)
    if not match:
        raise RuntimeError(f"Could not find user row for {email}.")
    return int(match.group(1))


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test the approval and publish flow.")
    parser.add_argument("--base-url", required=True, help="Direct HTTP URL to Caddy, for example http://127.0.0.1:8080")
    parser.add_argument("--panel-host", required=True, help="Panel host, for example manage.example.com")
    parser.add_argument("--sites-domain", required=True, help="Sites domain, for example pages.example.com")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    args = parser.parse_args()

    suffix = random_suffix()
    username = f"user-{suffix}"
    email = f"{username}@example.net"
    password = f"SmokeTest-{suffix}-Pass!"
    slug = f"demo{suffix[:6]}"

    user_session = requests.Session()
    admin_session = requests.Session()

    signup_page = request(user_session, "GET", args.base_url, args.panel_host, "/signup")
    csrf = extract_csrf(signup_page.text)
    signup_response = request(
        user_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/signup",
        data={
            "csrf_token": csrf,
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    if "Account created" not in signup_response.text:
        raise RuntimeError("Signup did not complete successfully.")

    admin_login_page = request(admin_session, "GET", args.base_url, args.panel_host, "/admin/login")
    admin_csrf = extract_csrf(admin_login_page.text)
    admin_dashboard = request(
        admin_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/admin/login",
        data={
            "csrf_token": admin_csrf,
            "email": args.admin_email,
            "password": args.admin_password,
        },
    )
    if "Platform control plane" not in admin_dashboard.text:
        raise RuntimeError("Admin login failed.")

    admin_html = admin_dashboard.text
    user_id = find_user_action_id(admin_html, email)
    approve_response = request(
        admin_session,
        "POST",
        args.base_url,
        args.panel_host,
        f"/admin/users/{user_id}/status",
        data={
            "csrf_token": extract_csrf(admin_html),
            "action": "approve",
        },
    )
    if "is now approved" not in approve_response.text:
        raise RuntimeError("User approval failed.")

    login_page = request(user_session, "GET", args.base_url, args.panel_host, "/login")
    login_csrf = extract_csrf(login_page.text)
    dashboard = request(
        user_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/login",
        data={
            "csrf_token": login_csrf,
            "email": email,
            "password": password,
        },
    )
    if "User dashboard" not in dashboard.text:
        raise RuntimeError("User login failed.")

    claim_response = request(
        user_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/site/claim",
        data={
            "csrf_token": extract_csrf(dashboard.text),
            "slug": slug,
        },
    )
    if f"{slug}.{args.sites_domain}" not in claim_response.text:
        raise RuntimeError("Subdomain claim failed.")

    html_bytes = io.BytesIO(b"<html><body><h1>single-file-ok</h1></body></html>")
    upload_response = request(
        user_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/site/upload",
        data={"csrf_token": extract_csrf(claim_response.text)},
        files={"site_file": ("index.html", html_bytes, "text/html")},
    )
    if "Site published successfully" not in upload_response.text:
        raise RuntimeError("Single-file upload failed.")

    site_response = request(
        requests.Session(),
        "GET",
        args.base_url,
        f"{slug}.{args.sites_domain}",
        "/",
    )
    if "single-file-ok" not in site_response.text:
        raise RuntimeError("Published single-file site did not serve correctly.")

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.html", "<html><body><h1>zip-upload-ok</h1></body></html>")
        archive.writestr("style.css", "body { color: green; }")
    zip_buffer.seek(0)

    zip_response = request(
        user_session,
        "POST",
        args.base_url,
        args.panel_host,
        "/site/upload",
        data={"csrf_token": extract_csrf(upload_response.text)},
        files={"site_file": ("site.zip", zip_buffer, "application/zip")},
    )
    if "Site published successfully" not in zip_response.text:
        raise RuntimeError("ZIP replacement upload failed.")

    zipped_site_response = request(
        requests.Session(),
        "GET",
        args.base_url,
        f"{slug}.{args.sites_domain}",
        "/",
    )
    if "zip-upload-ok" not in zipped_site_response.text:
        raise RuntimeError("Published ZIP site did not serve correctly.")

    print(f"Smoke test passed for {slug}.{args.sites_domain}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Smoke test failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
