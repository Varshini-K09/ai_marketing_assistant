# auditor/service.py
"""Runs one full audit: validate -> crawl -> check links -> five metrics -> score -> recommendations."""
import asyncio
from urllib.parse import urlsplit

from ai_recommendations.recommend import get_recommendations
from crawler.crawler import Crawler
from crawler.link_checker import check_links
from crawler.url_validator import InvalidURLError, validate_public_url
from seo_analyzer.ai_access import analyze_ai_access
from seo_analyzer.broken_links import analyze_links
from seo_analyzer.headings import analyze_headings
from seo_analyzer.priorities import build_findings
from seo_analyzer.scoring import overall_score
from seo_analyzer.structured_data import analyze_structured_data
from seo_analyzer.title_meta import analyze_title_meta


async def run_audit(raw_url: str, max_pages: int) -> dict:
    url = await asyncio.to_thread(validate_public_url, raw_url)     # DNS lookup blocks, keep it off the event loop
    crawl = await Crawler(url, max_pages).run()
    if not crawl.pages:
        raise InvalidURLError("no_html_pages", "The start URL did not return an HTML page we could audit.")

    extra = await check_links(crawl)
    root = urlsplit(crawl.root_url)
    site_root = f"{root.scheme}://{root.netloc}/"

    # Every number below comes from the crawler. The LLM only ever sees `findings` and writes advice text.
    metrics = [
        analyze_title_meta(crawl.pages),
        analyze_links(crawl, extra),
        analyze_structured_data(crawl.pages),
        analyze_headings(crawl.pages),
        analyze_ai_access(crawl.pages, crawl.robots, site_root),
    ]
    overall = overall_score(metrics)
    findings = build_findings(metrics)

    return {
        "url": url,
        "site": crawl.root_url,
        "overall": overall,
        "metrics": {m["name"]: m for m in metrics},
        "crawl": {
            "pages_crawled": len(crawl.pages),
            "elapsed_seconds": crawl.elapsed,
            "hit_page_cap": crawl.hit_page_cap,
            "hit_depth_limit": crawl.hit_depth_limit,
            "hit_time_budget": crawl.hit_time_budget,
            "pages_skipped_by_robots": len(crawl.skipped_by_robots),
        },
        "findings": findings,
        "recommendations": await get_recommendations(findings, overall),
    }