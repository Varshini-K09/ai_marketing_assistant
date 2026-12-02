# tests/test_robots.py
import asyncio

import httpx
import respx

from crawler.fetcher import make_client
from crawler.robots import load_robots

ROBOTS_URL = "https://example.com/robots.txt"


def load(response):
    respx.get(ROBOTS_URL).mock(return_value=response)

    async def go():
        async with make_client() as client:
            return await load_robots(client, "https://example.com/")
    return asyncio.run(go())


@respx.mock
def test_missing_robots_allows_everything():
    info = load(httpx.Response(404))
    assert not info.found and info.warning is None
    assert info.allows("https://example.com/anything")


@respx.mock
def test_disallow_rule_is_applied():
    info = load(httpx.Response(200, text="User-agent: *\nDisallow: /admin"))
    assert info.found
    assert not info.allows("https://example.com/admin/users")
    assert info.allows("https://example.com/pricing")


@respx.mock
def test_sitemaps_and_crawl_delay_are_read():
    info = load(httpx.Response(200, text="User-agent: *\nCrawl-delay: 3\nSitemap: https://example.com/sitemap.xml"))
    assert info.sitemaps == ["https://example.com/sitemap.xml"]
    assert info.crawl_delay == 3.0


@respx.mock
def test_huge_crawl_delay_is_capped():
    info = load(httpx.Response(200, text="User-agent: *\nCrawl-delay: 600"))
    assert info.crawl_delay == 5.0


@respx.mock
def test_ai_bot_specific_block_is_detected():
    text = "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /"
    access = load(httpx.Response(200, text=text)).ai_bot_access("https://example.com/")
    assert access["GPTBot"] is False
    assert access["ClaudeBot"] is True


@respx.mock
def test_server_error_allows_but_warns():
    info = load(httpx.Response(500))
    assert info.allows("https://example.com/x")
    assert info.warning is not None