# tests/test_url_validator.py
import socket

import pytest

from crawler.url_validator import (
    InvalidURLError, is_internal, normalize_url, validate_public_url,
)


@pytest.fixture
def public_dns(monkeypatch):
    """Pretend every hostname resolves to a public IP, so tests never use the network."""
    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)


# ---------- normalize_url ----------

def test_fragment_and_tracking_params_are_removed():
    url = "https://Example.com/page?utm_source=x&b=2&a=1#top"
    assert normalize_url(url) == "https://example.com/page?a=1&b=2"


def test_relative_link_is_resolved_against_base():
    assert normalize_url("/pricing", base="https://example.com/blog/post") == "https://example.com/pricing"


def test_empty_path_becomes_slash_and_default_port_dropped():
    assert normalize_url("https://example.com:443") == "https://example.com/"


@pytest.mark.parametrize("link", ["mailto:a@b.com", "tel:+123", "javascript:void(0)", "ftp://x.com/f"])
def test_non_http_links_return_none(link):
    assert normalize_url(link) is None


# ---------- is_internal ----------

def test_www_and_bare_host_are_the_same_site():
    assert is_internal("https://www.example.com/a", "https://example.com/")

def test_subdomain_and_other_domain_are_external():
    assert not is_internal("https://blog.example.com/", "https://example.com/")
    assert not is_internal("https://other.com/", "https://example.com/")


# ---------- validate_public_url: valid ----------

def test_valid_url_is_normalised(public_dns):
    assert validate_public_url("https://Example.com") == "https://example.com/"

def test_missing_scheme_defaults_to_https(public_dns):
    assert validate_public_url("example.com") == "https://example.com/"


# ---------- validate_public_url: invalid ----------

@pytest.mark.parametrize("bad", ["", "   ", "ftp://example.com", "javascript:alert(1)"])
def test_bad_input_is_rejected(bad, public_dns):
    with pytest.raises(InvalidURLError) as exc:
        validate_public_url(bad)
    assert exc.value.code == "invalid_url"


@pytest.mark.parametrize("blocked", [
    "http://localhost:8000",
    "http://127.0.0.1",
    "http://10.0.0.5",
    "http://192.168.1.1",
    "http://169.254.169.254/latest/meta-data",   # cloud metadata address
    "http://[::1]/",
])
def test_private_addresses_are_blocked(blocked):
    with pytest.raises(InvalidURLError) as exc:
        validate_public_url(blocked)
    assert exc.value.code == "blocked_address"


def test_unresolvable_host(monkeypatch):
    def boom(*a, **k):
        raise socket.gaierror
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    with pytest.raises(InvalidURLError) as exc:
        validate_public_url("https://no-such-host.invalid")
    assert exc.value.code == "unresolvable_host"