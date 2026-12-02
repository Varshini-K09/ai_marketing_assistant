# tests/test_broken_links.py
from crawler.crawler import CrawlResult
from crawler.fetcher import FetchResult
from crawler.parser import PageData
from seo_analyzer.broken_links import analyze_links

HOME = "https://example.com/"


def fr(url, status=200, error=None, chain=()):
    return FetchResult(url=url, final_url=url, status=status, error=error, redirect_chain=list(chain))


def crawl_with(fetches=(), sources=None, pages=()):
    c = CrawlResult(start_url=HOME, root_url=HOME)
    c.fetches = {f.url: f for f in fetches}
    c.link_sources = {k: set(v) for k, v in (sources or {}).items()}
    c.pages = [PageData(url=u) for u in pages]
    return c


def test_404_and_500_are_broken_with_their_source_pages():
    c = crawl_with(
        fetches=[fr("https://example.com/a", 404), fr("https://example.com/b", 500)],
        sources={"https://example.com/a": [HOME], "https://example.com/b": [HOME, "https://example.com/x"]},
    )
    r = analyze_links(c)
    assert [b["status"] for b in r["broken"]] == [404, 500]
    assert r["broken"][1]["found_on"] == ["https://example.com/x", HOME] or \
           sorted(r["broken"][1]["found_on"]) == sorted([HOME, "https://example.com/x"])
    assert r["passed"] is False


def test_redirect_that_ends_in_200_is_not_broken():
    c = crawl_with(fetches=[fr("https://example.com/old", 200, chain=["https://example.com/new"])],
                   sources={"https://example.com/old": [HOME]})
    r = analyze_links(c)
    assert r["broken"] == [] and r["passed"] is True and r["score"] == 100


def test_long_redirect_chain_is_reported_as_warning_only():
    chain = ["https://example.com/b", "https://example.com/c"]
    c = crawl_with(fetches=[fr("https://example.com/a", 200, chain=chain)],
                   sources={"https://example.com/a": [HOME]})
    r = analyze_links(c)
    assert r["redirect_chains"][0]["hops"] == 2 and r["broken"] == []


def test_timeout_and_429_are_unverified_not_broken():
    c = crawl_with(
        fetches=[fr("https://example.com/slow", None, "timeout"), fr("https://example.com/busy", 429)],
        sources={"https://example.com/slow": [HOME], "https://example.com/busy": [HOME]},
    )
    r = analyze_links(c)
    assert r["broken"] == [] and len(r["unverified"]) == 2
    assert r["score"] == 100


def test_redirect_loop_is_broken():
    c = crawl_with(fetches=[fr("https://example.com/a", 301, "too_many_redirects")],
                   sources={"https://example.com/a": [HOME]})
    r = analyze_links(c)
    assert r["broken"][0]["reason"] == "redirect_loop"


def test_score_is_share_of_working_unique_links():
    c = crawl_with(
        fetches=[fr("https://example.com/1"), fr("https://example.com/2"),
                 fr("https://example.com/3"), fr("https://example.com/4", 404)],
        sources={f"https://example.com/{i}": [HOME] for i in range(1, 5)},
    )
    assert analyze_links(c)["score"] == 75


def test_no_links_scores_100_and_passes():
    r = analyze_links(crawl_with())
    assert r["score"] == 100 and r["passed"] is True


def test_extra_checks_cover_links_beyond_the_crawl():
    c = crawl_with(sources={"https://example.com/deep": [HOME]})
    r = analyze_links(c, extra={"https://example.com/deep": fr("https://example.com/deep", 404)})
    assert r["broken"][0]["url"] == "https://example.com/deep"


def test_unchecked_links_are_counted_not_hidden():
    r = analyze_links(crawl_with(sources={"https://example.com/never": [HOME]}))
    assert r["not_checked"] == 1 and r["broken"] == []