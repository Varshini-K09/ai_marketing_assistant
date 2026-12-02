# crawler/link_checker.py
import asyncio
import time

import settings_audit as cfg
from crawler.crawler import CrawlResult
from crawler.fetcher import FetchResult, fetch, make_client


def links_to_check(crawl: CrawlResult) -> list[str]:
    """Internal link targets the crawler did not fetch itself and that robots.txt allows."""
    page_urls = {p.url for p in crawl.pages}
    return sorted(
        url for url in crawl.link_sources
        if url not in crawl.fetches
        and url not in page_urls
        and url not in crawl.skipped_by_robots
    )


async def _check_one(client, url, sem, deadline, delay) -> tuple[str, FetchResult | None]:
    async with sem:
        if time.monotonic() >= deadline:
            return url, None
        await asyncio.sleep(delay)
        res = await fetch(client, url, method="HEAD", read_body=False)
        if res.status is None or res.status >= 400:           # HEAD is unreliable: confirm with GET
            res = await fetch(client, url, read_body=False)
        return url, res


async def check_links(crawl: CrawlResult) -> dict[str, FetchResult]:
    targets = links_to_check(crawl)[: cfg.MAX_LINK_CHECKS]
    if not targets:
        return {}
    sem = asyncio.Semaphore(cfg.CONCURRENCY)
    deadline = time.monotonic() + cfg.LINK_CHECK_TIME_BUDGET
    delay = max(cfg.REQUEST_DELAY, (crawl.robots.crawl_delay or 0) if crawl.robots else 0)

    async with make_client() as client:
        done = await asyncio.gather(*(_check_one(client, u, sem, deadline, delay) for u in targets))
    return {url: res for url, res in done if res is not None}