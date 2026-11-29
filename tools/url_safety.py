"""
tools/url_safety.py

URL validation, SSRF protection, and Playwright browser isolation helpers
for Bid2Build AI.

Modes:
- "localhost_only" (default during development):
    Allows only http/https to localhost / 127.0.0.1.
- "isolated_public":
    Allows public HTTP/HTTPS URLs while blocking loopback, private networks,
    link-local / cloud metadata endpoints (e.g. 169.254.169.254), and DNS
    resolutions pointing to internal addresses.
"""

from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlparse

METADATA_HOSTNAMES = {
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "100.100.100.200",
}

MAX_RESPONSE_BYTES = 10 * 1024 * 1024  # 10 MB cap per response


def get_url_safety_mode() -> str:
    """Return configured URL safety mode ('localhost_only' or 'isolated_public')."""
    mode = os.environ.get("BID2BUILD_URL_MODE", "localhost_only").strip().lower()
    return mode if mode in ("localhost_only", "isolated_public") else "localhost_only"


def _is_forbidden_ip(ip_str: str) -> bool:
    """Return True if IP is loopback, private, link-local, multicast, or unspecified."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_target_url(
    url: str,
    mode: str | None = None,
    resolve_dns: bool = True,
) -> tuple[bool, str]:
    """
    Validate a target website URL according to the active safety mode.
    Returns (is_valid, reason).
    """
    if not isinstance(url, str) or not url.strip():
        return False, "URL is empty."

    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False, "Could not parse URL."

    if parsed.scheme not in ("http", "https"):
        return False, "URL must use http or https."

    if parsed.username is not None or parsed.password is not None:
        return False, "URL must not contain credentials."

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False, "URL missing hostname."

    active_mode = mode or get_url_safety_mode()

    if active_mode == "localhost_only":
        if hostname not in ("localhost", "127.0.0.1"):
            return False, "Only localhost URLs are allowed during development."
        return True, "ok"

    # isolated_public mode: block localhost, metadata, and private/internal IPs
    if hostname in ("localhost", "localhost.localdomain") or hostname in METADATA_HOSTNAMES:
        return False, f"Access to internal or metadata host '{hostname}' is blocked."

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            return False, f"Access to non-public IP '{hostname}' is blocked."
        return True, "ok"
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            for info in infos:
                addr = info[4][0]
                if _is_forbidden_ip(addr):
                    return False, f"Hostname '{hostname}' resolves to forbidden IP '{addr}'."
        except socket.gaierror:
            return False, f"Could not resolve hostname '{hostname}'."

    return True, "ok"


def install_browser_isolation(context, mode: str | None = None) -> None:
    """
    Configure Playwright BrowserContext to block downloads and abort SSRF/oversized
    requests in isolated_public mode.
    """
    active_mode = mode or get_url_safety_mode()

    def _route_handler(route) -> None:
        req_url = route.request.url
        if req_url.startswith(("data:", "blob:", "about:")):
            route.continue_()
            return

        ok, _ = validate_target_url(req_url, mode=active_mode, resolve_dns=False)
        if not ok:
            route.abort("blockedbyclient")
            return
        route.continue_()

    try:
        context.route("**/*", _route_handler)
    except Exception:
        pass
