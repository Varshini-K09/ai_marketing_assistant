# tests/test_priorities.py
from crawler.parser import PageData
from seo_analyzer.headings import analyze_headings
from seo_analyzer.priorities import build_findings
from seo_analyzer.title_meta import analyze_title_meta


def test_findings_are_ranked_by_score_impact():
    pages = [PageData(url=f"https://x.com/{i}", title=None, heading_levels=[]) for i in range(4)]
    findings = build_findings([analyze_headings(pages), analyze_title_meta(pages)])
    assert [f["priority"] for f in findings] == sorted((f["priority"] for f in findings), reverse=True)
    assert {"title_issues", "meta_description_issues", "missing_h1"} <= {f["id"] for f in findings}


def test_clean_site_has_no_findings():
    p = PageData(url="https://x.com/", title="T" * 40, meta_description="M" * 100, heading_levels=[1, 2])
    assert build_findings([analyze_headings([p]), analyze_title_meta([p])]) == []


def test_metric_without_score_is_skipped():
    noindex = PageData(url="https://x.com/", noindex=True)
    assert build_findings([analyze_headings([noindex])]) == []