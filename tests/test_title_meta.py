# tests/test_title_meta.py
import pytest

import settings_audit as cfg
from crawler.parser import PageData
from seo_analyzer.title_meta import analyze_title_meta


def make(path="/", title_len=45, meta_len=100, **kw):
    """Build a PageData with exact title/meta lengths. The path seeds the text so pages stay unique."""
    title = (path + "x" * title_len)[:title_len] if title_len else None
    meta = (path + "y" * meta_len)[:meta_len] if meta_len else None
    return PageData(url=f"https://example.com{path}", title=title, meta_description=meta, **kw)


@pytest.mark.parametrize("n,expected", [
    (0, "missing"), (29, "too_short"), (30, "ok"), (60, "ok"), (61, "too_long"),
])
def test_title_boundaries(n, expected):
    assert analyze_title_meta([make(title_len=n)])["pages"][0]["title_status"] == expected


@pytest.mark.parametrize("n,expected", [
    (0, "missing"), (69, "too_short"), (70, "ok"), (160, "ok"), (161, "too_long"),
])
def test_meta_boundaries(n, expected):
    assert analyze_title_meta([make(meta_len=n)])["pages"][0]["meta_status"] == expected


def test_page_passes_only_when_both_title_and_meta_are_ok():
    assert analyze_title_meta([make()])["pages"][0]["passed"] is True
    assert analyze_title_meta([make(meta_len=0)])["pages"][0]["passed"] is False
    assert analyze_title_meta([make(title_len=10)])["pages"][0]["passed"] is False


def test_score_is_percentage_of_passing_pages():
    result = analyze_title_meta([make("/a"), make("/b", meta_len=0), make("/c", title_len=10)])
    assert result["pages_passed"] == 1 and result["pages_evaluated"] == 3
    assert result["score"] == 33


def test_noindex_pages_are_listed_but_not_counted():
    result = analyze_title_meta([make("/a"), make("/hidden", title_len=0, noindex=True)])
    assert result["pages_evaluated"] == 1 and result["pages_excluded_noindex"] == 1
    assert result["score"] == 100
    assert len(result["pages"]) == 2


def test_no_countable_pages_gives_none_not_zero():
    assert analyze_title_meta([])["score"] is None
    assert analyze_title_meta([make(noindex=True)])["score"] is None


def test_duplicate_titles_are_found_ignoring_case():
    a = PageData(url="https://example.com/a", title="Same Title For Both Pages Here")
    b = PageData(url="https://example.com/b", title="same title for both pages here")
    dupes = analyze_title_meta([a, b])["duplicate_titles"]
    assert len(dupes) == 1 and len(dupes[0]["urls"]) == 2


def test_multiple_title_tags_is_a_note_not_a_failure():
    row = analyze_title_meta([make(title_count=2)])["pages"][0]
    assert "multiple_titles" in row["notes"] and row["passed"] is True


def test_unicode_length_is_counted_in_characters():
    page = PageData(url="https://example.com/", title="é" * 30, meta_description="ü" * 70)
    assert analyze_title_meta([page])["pages"][0]["passed"] is True


def test_thresholds_come_from_config(monkeypatch):
    page = make(title_len=65)
    assert analyze_title_meta([page])["pages"][0]["title_status"] == "too_long"
    monkeypatch.setattr(cfg, "TITLE_MAX", 70)                    # the "change it live" scenario
    assert analyze_title_meta([page])["pages"][0]["title_status"] == "ok"