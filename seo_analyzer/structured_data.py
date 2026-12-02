# seo_analyzer/structured_data.py
"""Metric 4 (chosen): schema.org structured data (JSON-LD). Machines, including AI search, read this to understand a page."""
import settings_audit as cfg
from crawler.parser import PageData


def _short(type_name: str) -> str:
    """'https://schema.org/Product' and 'schema:Product' both become 'Product'."""
    return type_name.rsplit("/", 1)[-1].rsplit(":", 1)[-1]


def analyze_structured_data(pages: list[PageData]) -> dict:
    rows, found_types = [], set()
    counted_total = passed = 0

    for p in pages:
        types = sorted({_short(t) for t in p.jsonld_types})
        ok = bool(types) and p.jsonld_invalid == 0     # something present AND nothing broken
        counted = not p.noindex
        rows.append({
            "url": p.url,
            "types": types,
            "invalid_blocks": p.jsonld_invalid,
            "passed": ok,
            "counted": counted,
        })
        if counted:
            counted_total += 1
            passed += ok
            found_types.update(types)

    pass_rate = passed / counted_total if counted_total else None
    missing = [t for t in cfg.RECOMMENDED_SCHEMA_TYPES if t not in found_types] if counted_total else []

    return {
        "name": "structured_data",
        "score": round(pass_rate * 100) if pass_rate is not None else None,
        "pass_rate": pass_rate,
        "pages_evaluated": counted_total,
        "pages_passed": passed,
        "types_found": sorted(found_types),
        "recommended_types_missing": missing,         # advice only, does not change the score
        "rules": {"needs": "at least one valid JSON-LD block, none invalid"},
        "pages": rows,
    }