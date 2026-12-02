# crawler/url_validator.py
import ipaddress
import socket
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import settings_audit as cfg


class InvalidURLError(ValueError):
    """Raised when a user-supplied URL is unusable. Carries a machine-readable code."""

    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def normalize_url(url: str, base: str | None = None) -> str | None:
    """Return a canonical form of `url`, or None if it is not a crawlable http(s) URL."""
    if base:
        url = urljoin(base, url)          # resolves "/about" or "../x" against the page it was found on
    try:
        parts = urlsplit(url.strip())
        host = parts.hostname             # already lower-cased, userinfo removed
        port = parts.port                 # raises ValueError if the port is invalid
    except ValueError:
        return None

    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not host:
        return None                       # mailto:, tel:, javascript:, ftp: ... are not pages

    if ":" in host:                       # IPv6 literal needs brackets in a URL
        host = f"[{host}]"
    default_port = 80 if scheme == "http" else 443
    netloc = host if port in (None, default_port) else f"{host}:{port}"

    path = parts.path or "/"              # "https://x.com" and "https://x.com/" are the same page

    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith(cfg.TRACKING_PARAM_PREFIXES)
        and k.lower() not in cfg.TRACKING_PARAMS
    ]
    query = urlencode(sorted(kept))       # sorted, so ?a=1&b=2 equals ?b=2&a=1

    return urlunsplit((scheme, netloc, path, query, ""))   # "" = drop the #fragment


def _bare_host(host: str) -> str:
    host = host.lower()
    return host[4:] if host.startswith("www.") else host


def is_internal(url: str, root_url: str) -> bool:
    """True if `url` is on the same site as `root_url` (www and non-www count as the same)."""
    host = urlsplit(url).hostname
    root_host = urlsplit(root_url).hostname
    if not host or not root_host:
        return False
    return _bare_host(host) == _bare_host(root_host)


def _is_public_ip(ip_text: str) -> bool:
    ip = ipaddress.ip_address(ip_text)
    if ip.version == 6 and ip.ipv4_mapped:     # ::ffff:127.0.0.1 is really 127.0.0.1
        ip = ip.ipv4_mapped
    return ip.is_global                         # False for private, loopback, link-local, reserved


def validate_public_url(raw: str) -> str:
    """Validate a user-submitted URL and return its normalised form, or raise InvalidURLError."""
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidURLError("invalid_url", "A URL is required.")

    raw = raw.strip()
    if "://" not in raw:
        raw = "https://" + raw                  # friendly: allow "example.com"

    normalized = normalize_url(raw)
    if normalized is None:
        raise InvalidURLError("invalid_url", "URL must be a valid http or https address.")

    host = urlsplit(normalized).hostname
    if host == "localhost" or host.endswith(".localhost"):
        raise InvalidURLError("blocked_address", "Local addresses cannot be audited.")

    try:
        infos = socket.getaddrinfo(host, None)  # DNS lookup: every IP this name points to
    except socket.gaierror:
        raise InvalidURLError("unresolvable_host", f"Could not resolve host '{host}'.")

    for info in infos:
        if not _is_public_ip(info[4][0]):
            raise InvalidURLError("blocked_address", "That address points to a private or reserved network.")

    return normalized