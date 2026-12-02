# seo_analyzer/broken_links.py
"""Metric 2 (mandatory): broken internal links (HTTP 4xx/5xx), with the page each was found on."""
import settings_audit as cfg
from crawler.crawler import CrawlResult
from crawler.fetcher import FetchResult


def classify(res: FetchResult) -> tuple[str, str]:
    """Return (state, reason) where state is 'ok', 'broken' or 'unverified'."""
    if res.error == "too_many_redirects":
        return "broken", "redirect_loop"
    if res.status is None or res.error in cfg.UNVERIFIED_ERRORS:
        return "unverified", res.error or "no_response"
    if res.status in cfg.UNVERIFIED_STATUSES:
        return "unverified", f"http_{res.status}"
    if res.status >= 400:
        return "broken", f"http_{res.status}"
    return "ok", ""


def analyze_links(crawl: CrawlResult, extra: dict[str, FetchResult] | None = None) -> dict:
    extra = extra or {}
    page_urls = {p.url for p in crawl.pages}
    broken, unverified = [], []
    ok = not_checked = 0

    for target in sorted(crawl.link_sources):
        res = crawl.fetches.get(target)
        if res is None:
            res = extra.get(target)
        if res is None:
            if target in page_urls:
                ok += 1                       # fetched earlier under a redirect's final URL
            else:
                not_checked += 1
            continue

        state, reason = classify(res)
        if state == "ok":
            ok += 1
            continue
        entry = {
            "url": target,
            "status": res.status,
            "reason": reason,
            "found_on": sorted(crawl.link_sources[target]),
        }
        (broken if state == "broken" else unverified).append(entry)

    verified = ok + len(broken)
    score = 100 if verified == 0 else round(100 * ok / verified)

    chains = [
        {"url": url, "hops": len(r.redirect_chain), "final_url": r.final_url}
        for url, r in crawl.fetches.items() if len(r.redirect_chain) >= 2
    ]

    return {
        "name": "broken_links",
        "score": score,
        "passed": not broken,                 # the brief's rule: zero broken links
        "unique_links_checked": verified,
        "broken": broken,
        "unverified": unverified,
        "not_checked": not_checked,
        "redirect_chains": chains,
    }