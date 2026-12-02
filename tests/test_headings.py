from crawler.parser import PageData
from seo_analyzer.headings import analyze_headings


def page(levels, url="https://example.com/", noindex=False):
    return PageData(url=url, heading_levels=levels, noindex=noindex)


def test_one_h1_and_ordered_levels_passes():
    r = analyze_headings([page([1, 2, 2, 3, 2])])
    assert r["score"] == 100 and r["pages"][0]["issues"] == []


def test_missing_h1_is_flagged():
    assert analyze_headings([page([2, 3])])["pages"][0]["issues"] == ["missing_h1"]


def test_multiple_h1_is_flagged():
    assert "multiple_h1" in analyze_headings([page([1, 1])])["pages"][0]["issues"]


def test_skipped_level_is_flagged_but_going_back_up_is_fine():
    assert "skipped_level" in analyze_headings([page([1, 3])])["pages"][0]["issues"]
    assert analyze_headings([page([1, 2, 3, 1, 2])])["pages"][0]["issues"] == ["multiple_h1"]


def test_page_with_no_headings_fails():
    assert analyze_headings([page([])])["pages"][0]["issues"] == ["missing_h1"]


def test_score_is_share_of_passing_pages():
    pages = [page([1], "https://example.com/a"), page([1], "https://example.com/b"),
             page([], "https://example.com/c"), page([1, 1], "https://example.com/d")]
    assert analyze_headings(pages)["score"] == 50


def test_noindex_pages_are_not_judged_and_empty_crawl_has_no_score():
    r = analyze_headings([page([1]), page([], "https://example.com/x", noindex=True)])
    assert r["score"] == 100 and r["pages_excluded_noindex"] == 1
    assert analyze_headings([])["score"] is None