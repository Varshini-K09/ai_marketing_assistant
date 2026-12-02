# tests/test_api.py
import asyncio

import httpx
import pytest
import respx
from rest_framework.test import APIClient

from auditor import service, views
from crawler.url_validator import InvalidURLError

URL = "/api/audit/"
BASE = "https://shop.example.com"


@pytest.fixture
def client():
    return APIClient()


def test_missing_url_returns_400_with_field_errors(client):
    r = client.post(URL, {}, format="json")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_request"
    assert "url" in r.json()["error"]["fields"]


def test_max_pages_out_of_range_returns_400(client):
    r = client.post(URL, {"url": "example.com", "max_pages": 100000}, format="json")
    assert r.status_code == 400 and "max_pages" in r.json()["error"]["fields"]


def test_get_is_not_allowed(client):
    assert client.get(URL).status_code == 405


@pytest.mark.parametrize("code,status", [("invalid_url", 400), ("blocked_address", 400), ("unresolvable_host", 422)])
def test_url_errors_map_to_clear_status_codes(client, monkeypatch, code, status):
    async def fail(url, max_pages):
        raise InvalidURLError(code, "nope")
    monkeypatch.setattr(views, "run_audit", fail)
    r = client.post(URL, {"url": "x"}, format="json")
    assert r.status_code == status and r.json()["error"] == {"code": code, "detail": "nope"}


def test_unexpected_crash_returns_500_without_leaking_details(client, monkeypatch):
    async def crash(url, max_pages):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(views, "run_audit", crash)
    r = client.post(URL, {"url": "example.com"}, format="json")
    assert r.status_code == 500 and "secret" not in r.text


@respx.mock
def test_full_audit_of_a_small_site_end_to_end(client, monkeypatch):
    """Real crawler, analyzers, scoring and fallback; only the network and DNS are faked."""
    monkeypatch.setattr(service, "validate_public_url", lambda u: u if u.endswith("/") else u + "/")
    monkeypatch.setenv("GEMINI_API_KEY", "")                       # forces the rule-based fallback
    respx.get(f"{BASE}/robots.txt").mock(return_value=httpx.Response(404))
    html = ('<html><head><title>{t}</title></head><body><h1>Hi</h1>{a}</body></html>')
    respx.get(f"{BASE}/").mock(return_value=httpx.Response(
        200, html=html.format(t="Shop", a='<a href="/gone">x</a><a href="/about">y</a>')))
    respx.get(f"{BASE}/about").mock(return_value=httpx.Response(200, html=html.format(t="About", a="")))
    respx.route(method="HEAD", url=f"{BASE}/gone").mock(return_value=httpx.Response(404))
    respx.get(f"{BASE}/gone").mock(return_value=httpx.Response(404))

    r = client.post(URL, {"url": f"{BASE}/", "max_pages": 5}, format="json")
    assert r.status_code == 200, r.text
    data = r.json()
    assert set(data["metrics"]) == {"title_meta", "broken_links", "structured_data", "headings", "ai_crawler_access"}
    assert 0 <= data["overall"]["score"] <= 100
    assert [b["url"] for b in data["metrics"]["broken_links"]["broken"]] == [f"{BASE}/gone"]
    assert data["recommendations"]["source"] == "fallback" and data["recommendations"]["actions"]