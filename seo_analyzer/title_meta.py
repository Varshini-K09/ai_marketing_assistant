# seo_analyzer/title_meta.py
"""Metric 1 (mandatory): title tag and meta description presence + length."""
import settings_audit as cfg
from crawler.parser import PageData


def _status(length: int, low: int, high: int) -> str:
    if length == 0:
        return "missing"
    if length < low:
        return "too_short"
    if length > high:
        return "too_long"
    return "ok"


def _duplicates(pages: list[PageData], attr: str) -> list[dict]:
    """Group pages that share the same title (or description), ignoring case."""
    groups: dict[str, dict] = {}
    for p in pages:
        value = getattr(p, attr)
        if value:
            entry = groups.setdefault(value.casefold(), {"value": value, "urls": []})
            entry["urls"].append(p.url)
    return [g for g in groups.values() if len(g["urls"]) > 1]


def analyze_title_meta(pages: list[PageData]) -> dict:
    rows, counted = [], []
    for p in pages:
        title_status = _status(p.title_length, cfg.TITLE_MIN, cfg.TITLE_MAX)
        meta_status = _status(p.meta_length, cfg.META_MIN, cfg.META_MAX)
        notes = ["multiple_titles"] if p.title_count > 1 else []
        rows.append({
            "url": p.url,
            "title": p.title,
            "title_length": p.title_length,
            "title_status": title_status,
            "meta_description": p.meta_description,
            "meta_length": p.meta_length,
            "meta_status": meta_status,
            "passed": title_status == "ok" and meta_status == "ok",
            "counted": not p.noindex,
            "notes": notes,
        })
        if not p.noindex:
            counted.append(p)

    passed = sum(1 for r in rows if r["counted"] and r["passed"])
    pass_rate = passed / len(counted) if counted else None

    return {
        "name": "title_meta",
        "score": round(pass_rate * 100) if pass_rate is not None else None,
        "pass_rate": pass_rate,
        "pages_evaluated": len(counted),
        "pages_passed": passed,
        "pages_excluded_noindex": len(pages) - len(counted),
        "rules": {
            "title": [cfg.TITLE_MIN, cfg.TITLE_MAX],
            "meta_description": [cfg.META_MIN, cfg.META_MAX],
        },
        "pages": rows,
        "duplicate_titles": _duplicates(counted, "title"),
        "duplicate_meta_descriptions": _duplicates(counted, "meta_description"),
    }