# tests/test_link_checker.py
import asyncio

import httpx
import respx

import settings_audit as cfg
from crawler.crawler import CrawlResult
from crawler.fetcher import FetchResult
from crawler.link_checker import check_links, links_to_check

BASE = "https://example.com"


def crawl(sources, fetched=(), skipped=()):
    c = CrawlResult(start_url=f"{BASE}/", root_url=f"{BASE}/")
    c.link_sources = {u: {f"{BASE}/"} for u in sources}
    c.fetches = {u: FetchResult(url=u, final_url=u, status=200) for u in fetched}
    c.skipped_by_robots = set(skipped)
    return c


def run(c):
    return asyncio.run(check_links(c))


def test_already_fetched_and_robots_skipped_links_are_not_rechecked():
    c = crawl([f"{BASE}/a", f"{BASE}/b", f"{BASE}/c"], fetched=[f"{BASE}/a"], skipped=[f"{BASE}/b"])
    assert links_to_check(c) == [f"{BASE}/c"]


@respx.mock
def test_head_that_works_means_no_get():
    respx.head(f"{BASE}/ok").mock(return_value=httpx.Response(200))
    result = run(crawl([f"{BASE}/ok"]))
    assert result[f"{BASE}/ok"].status == 200                 # an unmocked GET would have failed the test


@respx.mock
def test_head_405_is_confirmed_with_get_and_working_page_is_not_broken():
    respx.head(f"{BASE}/p").mock(return_value=httpx.Response(405))
    respx.get(f"{BASE}/p").mock(return_value=httpx.Response(200, html="<html></html>"))
    assert run(crawl([f"{BASE}/p"]))[f"{BASE}/p"].status == 200


@respx.mock
def test_head_wrongly_says_404_but_get_says_200():
    respx.head(f"{BASE}/p").mock(return_value=httpx.Response(404))
    respx.get(f"{BASE}/p").mock(return_value=httpx.Response(200, html="<html></html>"))
    assert run(crawl([f"{BASE}/p"]))[f"{BASE}/p"].status == 200


@respx.mock
def test_genuine_404_is_confirmed_by_both_methods():
    respx.head(f"{BASE}/gone").mock(return_value=httpx.Response(404))
    respx.get(f"{BASE}/gone").mock(return_value=httpx.Response(404))
    assert run(crawl([f"{BASE}/gone"]))[f"{BASE}/gone"].status == 404


@respx.mock
def test_max_link_checks_cap_is_respected(monkeypatch):
    monkeypatch.setattr(cfg, "MAX_LINK_CHECKS", 1)
    respx.head(f"{BASE}/a").mock(return_value=httpx.Response(200))      # /b is NOT mocked
    result = run(crawl([f"{BASE}/a", f"{BASE}/b"]))
    assert list(result) == [f"{BASE}/a"]


@respx.mock
def test_timeout_is_returned_as_an_error_not_raised():
    respx.head(f"{BASE}/t").mock(side_effect=httpx.ConnectTimeout("t"))
    respx.get(f"{BASE}/t").mock(side_effect=httpx.ConnectTimeout("t"))
    assert run(crawl([f"{BASE}/t"]))[f"{BASE}/t"].error == "timeout"