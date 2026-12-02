# tests/test_crawler.py
import asyncio

import httpx
import pytest
import respx

import settings_audit as cfg
from crawler.crawler import Crawler
from crawler.url_validator import InvalidURLError

BASE = "https://example.com"


def page(title, links=()):
    anchors = "".join(f'<a href="{href}">x</a>' for href in links)
    return httpx.Response(200, html=f"<html><head><title>{title}</title></head><body>{anchors}</body></html>")


def mock_robots(text=None):
    if text is None:
        respx.get(f"{BASE}/robots.txt").mock(return_value=httpx.Response(404))
    else:
        respx.get(f"{BASE}/robots.txt").mock(return_value=httpx.Response(200, text=text))


def run_crawl(max_pages=30):
    return asyncio.run(Crawler(f"{BASE}/", max_pages).run())


@respx.mock
def test_follows_internal_links_and_visits_each_page_once():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/a", "/b", "/a"]))
    route_a = respx.get(f"{BASE}/a").mock(return_value=page("A", ["/b", "/"]))
    respx.get(f"{BASE}/b").mock(return_value=page("B", ["/a"]))
    result = run_crawl()
    assert {p.url for p in result.pages} == {f"{BASE}/", f"{BASE}/a", f"{BASE}/b"}
    assert route_a.call_count == 1


@respx.mock
def test_external_links_are_not_followed():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["https://other.com/x"]))
    result = run_crawl()
    assert "https://other.com/x" not in result.fetches
    assert len(result.pages) == 1


@respx.mock
def test_page_cap_stops_the_crawl_and_is_flagged():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/a", "/b", "/c"]))
    respx.get(f"{BASE}/a").mock(return_value=page("A"))        # /b and /c are deliberately NOT mocked
    result = run_crawl(max_pages=2)
    assert len(result.fetches) == 2 and result.hit_page_cap
    assert f"{BASE}/c" in result.discovered                      # seen, but not fetched


@respx.mock
def test_depth_limit_is_respected(monkeypatch):
    monkeypatch.setattr(cfg, "MAX_DEPTH", 1)
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/a"]))
    respx.get(f"{BASE}/a").mock(return_value=page("A", ["/deep"]))   # /deep is NOT mocked
    result = run_crawl()
    assert result.hit_depth_limit
    assert f"{BASE}/deep" in result.discovered and f"{BASE}/deep" not in result.fetches


@respx.mock
def test_robots_disallowed_urls_are_skipped():
    mock_robots("User-agent: *\nDisallow: /private")
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/private/x", "/ok"]))
    respx.get(f"{BASE}/ok").mock(return_value=page("OK"))
    result = run_crawl()
    assert f"{BASE}/private/x" in result.skipped_by_robots
    assert f"{BASE}/private/x" not in result.fetches


@respx.mock
def test_start_page_blocked_by_robots_raises():
    mock_robots("User-agent: *\nDisallow: /")
    with pytest.raises(InvalidURLError) as exc:
        run_crawl()
    assert exc.value.code == "blocked_by_robots"


@respx.mock
def test_404_page_is_recorded_with_its_source():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/gone"]))
    respx.get(f"{BASE}/gone").mock(return_value=httpx.Response(404, html="<html>nope</html>"))
    result = run_crawl()
    assert result.fetches[f"{BASE}/gone"].status == 404
    assert result.link_sources[f"{BASE}/gone"] == {f"{BASE}/"}
    assert len(result.pages) == 1                                 # a 404 is not a page


@respx.mock
def test_redirect_target_is_parsed_under_its_final_url():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/old"]))
    respx.get(f"{BASE}/old").mock(return_value=httpx.Response(301, headers={"location": "/new"}))
    respx.get(f"{BASE}/new").mock(return_value=page("New"))
    result = run_crawl()
    assert f"{BASE}/new" in {p.url for p in result.pages}
    assert result.fetches[f"{BASE}/old"].status == 200            # redirects are followed, not "broken"


@respx.mock
def test_unreachable_page_does_not_kill_the_crawl():
    mock_robots()
    respx.get(f"{BASE}/").mock(return_value=page("Home", ["/down", "/up"]))
    respx.get(f"{BASE}/down").mock(side_effect=httpx.ConnectError("x"))
    respx.get(f"{BASE}/up").mock(return_value=page("Up"))
    result = run_crawl()
    assert result.fetches[f"{BASE}/down"].error == "connection_error"
    assert len(result.pages) == 2
    