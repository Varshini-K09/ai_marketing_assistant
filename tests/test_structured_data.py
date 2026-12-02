from crawler.parser import PageData
from seo_analyzer.structured_data import analyze_structured_data


def page(types=(), invalid=0, url="https://example.com/", noindex=False):
    return PageData(url=url, jsonld_types=list(types), jsonld_invalid=invalid, noindex=noindex)


def test_valid_jsonld_passes():
    r = analyze_structured_data([page(["Organization"])])
    assert r["score"] == 100 and r["types_found"] == ["Organization"]


def test_page_without_jsonld_fails():
    assert analyze_structured_data([page()])["score"] == 0


def test_a_broken_block_fails_the_page_even_if_another_block_is_fine():
    assert analyze_structured_data([page(["Product"], invalid=1)])["score"] == 0


def test_full_schema_urls_and_prefixes_are_normalised():
    r = analyze_structured_data([page(["https://schema.org/Product", "schema:Organization"])])
    assert r["types_found"] == ["Organization", "Product"]


def test_missing_recommended_types_are_advice_only():
    r = analyze_structured_data([page(["Organization"])])
    assert r["recommended_types_missing"] == ["Product", "BreadcrumbList"] and r["score"] == 100


def test_score_is_share_of_pages_and_noindex_is_excluded():
    pages = [page(["Product"], url="https://example.com/a"), page(url="https://example.com/b"),
             page(url="https://example.com/c", noindex=True)]
    r = analyze_structured_data(pages)
    assert r["score"] == 50 and r["pages_evaluated"] == 2


def test_empty_crawl_has_no_score():
    assert analyze_structured_data([])["score"] is None