# tests/test_fetcher.py
import asyncio

import httpx
import pytest
import respx

import settings_audit as cfg
from crawler import fetcher
from crawler.url_validator import InvalidURLError


@pytest.fixture(autouse=True)
def fake_validation(monkeypatch):
    """No DNS in tests: only treat obviously private hosts as blocked."""
    def fake(url):
        if "169.254" in url or "localhost" in url:
            raise InvalidURLError("blocked_address", "blocked")
        return url
    monkeypatch.setattr(fetcher, "validate_public_url", fake)


def run_fetch(url):
    async def go():
        async with fetcher.make_client() as client:
            return await fetcher.fetch(client, url)
    return asyncio.run(go())


@respx.mock
def test_html_page_is_fetched():
    respx.get("https://example.com/").mock(
        return_value=httpx.Response(200, html="<html><title>Hi</title></html>"))
    r = run_fetch("https://example.com/")
    assert r.status == 200 and r.is_html and b"<title>Hi</title>" in r.body
    assert r.error is None


@respx.mock
def test_404_is_reported_not_raised():
    respx.get("https://example.com/missing").mock(return_value=httpx.Response(404, html="<html>no</html>"))
    r = run_fetch("https://example.com/missing")
    assert r.status == 404 and not r.is_html and r.error is None


@respx.mock
def test_non_html_body_is_not_downloaded():
    respx.get("https://example.com/f.pdf").mock(
        return_value=httpx.Response(200, content=b"%PDF-1.4", headers={"content-type": "application/pdf"}))
    r = run_fetch("https://example.com/f.pdf")
    assert not r.is_html and r.body == b""


@respx.mock
def test_redirect_is_followed_and_recorded():
    respx.get("https://example.com/old").mock(
        return_value=httpx.Response(301, headers={"location": "/new"}))
    respx.get("https://example.com/new").mock(return_value=httpx.Response(200, html="<html></html>"))
    r = run_fetch("https://example.com/old")
    assert r.status == 200
    assert r.final_url == "https://example.com/new"
    assert r.redirect_chain == ["https://example.com/new"]


@respx.mock
def test_redirect_to_private_address_is_blocked():
    respx.get("https://example.com/go").mock(
        return_value=httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data"}))
    r = run_fetch("https://example.com/go")
    assert r.error == "blocked_address"
    assert r.body == b""


@respx.mock
def test_redirect_loop_gives_up():
    respx.get("https://example.com/a").mock(return_value=httpx.Response(301, headers={"location": "/b"}))
    respx.get("https://example.com/b").mock(return_value=httpx.Response(301, headers={"location": "/a"}))
    assert run_fetch("https://example.com/a").error == "too_many_redirects"


@respx.mock
def test_timeout_becomes_error_code():
    respx.get("https://example.com/slow").mock(side_effect=httpx.ConnectTimeout("t"))
    assert run_fetch("https://example.com/slow").error == "timeout"


@respx.mock
def test_connection_failure_becomes_error_code():
    respx.get("https://example.com/down").mock(side_effect=httpx.ConnectError("x"))
    assert run_fetch("https://example.com/down").error == "connection_error"


@respx.mock
def test_oversized_body_is_rejected(monkeypatch):
    monkeypatch.setattr(cfg, "MAX_BODY_BYTES", 10)
    respx.get("https://example.com/big").mock(return_value=httpx.Response(200, html="<html>" + "x" * 100))
    r = run_fetch("https://example.com/big")
    assert r.error == "too_large" and r.body == b""
    
def run_fetch(url, **kwargs):
    async def go():
        async with fetcher.make_client() as client:
            return await fetcher.fetch(client, url, **kwargs)
    return asyncio.run(go())


@respx.mock
def test_any_body_reads_plain_text_when_asked():
    respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *"))
    assert run_fetch("https://example.com/robots.txt", any_body=True).body == b"User-agent: *"
    assert run_fetch("https://example.com/robots.txt").body == b""      # default: not downloaded