# seo_analyzer/headings.py
"""Metric 3 (chosen): heading structure. One H1 per page and no skipped levels (H1 -> H3)."""
from crawler.parser import PageData


def _issues(levels: list[int]) -> list[str]:
    issues = []
    h1 = levels.count(1)
    if h1 == 0:
        issues.append("missing_h1")
    elif h1 > 1:
        issues.append("multiple_h1")

    previous = 0
    for level in levels:
        if previous and level > previous + 1:        # e.g. an H3 straight after an H1
            issues.append("skipped_level")
            break
        previous = level
    return issues


def analyze_headings(pages: list[PageData]) -> dict:
    rows, counted_total, passed = [], 0, 0
    for p in pages:
        issues = _issues(p.heading_levels)
        counted = not p.noindex                       # noindex pages are not judged, same as title_meta
        rows.append({
            "url": p.url,
            "h1_count": p.h1_count,
            "heading_count": len(p.heading_levels),
            "issues": issues,
            "passed": not issues,
            "counted": counted,
        })
        if counted:
            counted_total += 1
            passed += not issues

    pass_rate = passed / counted_total if counted_total else None
    return {
        "name": "headings",
        "score": round(pass_rate * 100) if pass_rate is not None else None,
        "pass_rate": pass_rate,
        "pages_evaluated": counted_total,
        "pages_passed": passed,
        "pages_excluded_noindex": len(pages) - counted_total,
        "rules": {"h1_per_page": 1, "skipped_levels_allowed": False},
        "pages": rows,
    }