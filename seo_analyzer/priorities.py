# seo_analyzer/priorities.py
"""Turn the five metric results into a ranked list of plain-language findings.

This is rule-based on purpose. Every number a finding contains comes from the crawler's metrics, so the
LLM (which only rewrites these findings into advice) can never invent a metric value.

priority = how many points of the overall score are at stake, i.e. metric weight x share of items affected.
"""
import settings_audit as cfg


def _finding(fid, metric, priority, title, detail, fix, affected, total, examples):
    severity = "high" if priority >= 10 else "medium" if priority >= 4 else "low"
    return {
        "id": fid,
        "metric": metric,
        "severity": severity,
        "priority": round(priority, 1),
        "title": title,
        "detail": detail,
        "fix": fix,
        "affected": affected,
        "total": total,
        "examples": examples[:3],
    }


def _share(metric: str, affected: int, total: int, factor: float = 1.0) -> float:
    return cfg.WEIGHTS[metric] * factor * affected / total if total else 0.0


def _count(values) -> dict:
    out: dict = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def _title_meta(m: dict) -> list[dict]:
    rows = [r for r in m["pages"] if r["counted"]]
    total, found = len(rows), []
    for kind, status_key, lo_hi in (
        ("title", "title_status", m["rules"]["title"]),
        ("meta_description", "meta_status", m["rules"]["meta_description"]),
    ):
        bad = [r for r in rows if r[status_key] != "ok"]
        if bad:
            counts = _count(r[status_key] for r in bad)
            label = "title" if kind == "title" else "meta description"
            found.append(_finding(
                f"{kind}_issues", "title_meta", _share("title_meta", len(bad), total, 0.5),
                f"{len(bad)} of {total} pages have a missing or badly sized {label}",
                f"Breakdown: {counts}. Target length is {lo_hi[0]}-{lo_hi[1]} characters.",
                f"Write a unique {label} of {lo_hi[0]}-{lo_hi[1]} characters for each flagged page.",
                len(bad), total, [r["url"] for r in bad],
            ))
    dup_urls = [u for g in m["duplicate_titles"] for u in g["urls"]]
    if dup_urls:
        found.append(_finding(
            "duplicate_titles", "title_meta", _share("title_meta", len(dup_urls), total, 0.25),
            f"{len(m['duplicate_titles'])} title(s) are reused across {len(dup_urls)} pages",
            "Pages that share one title compete with each other in search results.",
            "Give each page a title that describes that page specifically.",
            len(dup_urls), total, dup_urls,
        ))
    return found


def _broken_links(m: dict) -> list[dict]:
    if not m["broken"]:
        return []
    total = m["unique_links_checked"]
    return [_finding(
        "broken_links", "broken_links", _share("broken_links", len(m["broken"]), total),
        f"{len(m['broken'])} internal link(s) are broken",
        "Broken links waste crawl budget and send visitors to error pages. Example: "
        f"{m['broken'][0]['url']} (HTTP {m['broken'][0]['status']}), linked from {m['broken'][0]['found_on'][0]}.",
        "Fix each link or redirect the old URL to the right page.",
        len(m["broken"]), total, [b["url"] for b in m["broken"]],
    )]


def _structured_data(m: dict) -> list[dict]:
    rows = [r for r in m["pages"] if r["counted"]]
    total, found = len(rows), []
    invalid = [r for r in rows if r["invalid_blocks"] > 0]
    missing = [r for r in rows if not r["types"] and r["invalid_blocks"] == 0]
    if missing:
        found.append(_finding(
            "no_structured_data", "structured_data", _share("structured_data", len(missing), total),
            f"{len(missing)} of {total} pages have no structured data (JSON-LD)",
            "Structured data helps search engines and AI assistants understand what a page is about.",
            "Add JSON-LD schema.org markup, for example Product on product pages and Organization on the homepage.",
            len(missing), total, [r["url"] for r in missing],
        ))
    if invalid:
        found.append(_finding(
            "invalid_jsonld", "structured_data", _share("structured_data", len(invalid), total),
            f"{len(invalid)} page(s) contain JSON-LD that cannot be parsed",
            "Broken JSON-LD is ignored by search engines, so the markup gives no benefit.",
            "Validate the JSON-LD blocks and fix the syntax errors.",
            len(invalid), total, [r["url"] for r in invalid],
        ))
    if m["recommended_types_missing"]:
        n = len(m["recommended_types_missing"])
        found.append(_finding(
            "missing_schema_types", "structured_data", 0.0,
            f"Recommended schema types not found on the site: {', '.join(m['recommended_types_missing'])}",
            "This is advice only and does not change the score.",
            "Add these schema.org types where they apply.",
            n, len(cfg.RECOMMENDED_SCHEMA_TYPES), [],
        ))
    return found


def _headings(m: dict) -> list[dict]:
    rows = [r for r in m["pages"] if r["counted"] and r["issues"]]
    total, found = m["pages_evaluated"], []
    for issue, text, fix in (
        ("missing_h1", "have no H1 heading", "Add exactly one H1 that states the page topic."),
        ("multiple_h1", "have more than one H1 heading", "Keep one H1 and turn the others into H2 or lower."),
        ("skipped_level", "skip a heading level (for example H1 to H3)", "Use headings in order: H1, then H2, then H3."),
    ):
        hit = [r for r in rows if issue in r["issues"]]
        if hit:
            found.append(_finding(
                issue, "headings", _share("headings", len(hit), total, 1 / 3),
                f"{len(hit)} of {total} pages {text}",
                "A clear heading outline helps both readers and search engines.", fix,
                len(hit), total, [r["url"] for r in hit],
            ))
    return found


def _ai_access(m: dict) -> list[dict]:
    found, w = [], cfg.AI_ACCESS_BOT_WEIGHT
    blocked, n_bots = m.get("bots_blocked", []), len(m.get("bots", {}))
    if blocked:
        found.append(_finding(
            "ai_bots_blocked", "ai_crawler_access", _share("ai_crawler_access", len(blocked), n_bots, w),
            f"robots.txt blocks {len(blocked)} AI crawler(s): {', '.join(blocked)}",
            "Blocked AI crawlers cannot read the site, so it is less likely to be cited in AI answers.",
            "Review robots.txt and allow the AI crawlers you want to be visible to.",
            len(blocked), n_bots, [],
        ))
    thin, evaluated = m.get("js_dependent_pages", []), m.get("pages_evaluated", 0)
    if thin:
        found.append(_finding(
            "js_dependent_pages", "ai_crawler_access", _share("ai_crawler_access", len(thin), evaluated, 1 - w),
            f"{len(thin)} of {evaluated} pages look empty without JavaScript",
            "Most AI crawlers do not run JavaScript, so text that only appears after scripts run is invisible to them.",
            "Render the main content on the server (SSR or pre-rendering).",
            len(thin), evaluated, thin,
        ))
    return found


_BUILDERS = {
    "title_meta": _title_meta,
    "broken_links": _broken_links,
    "structured_data": _structured_data,
    "headings": _headings,
    "ai_crawler_access": _ai_access,
}


def build_findings(metrics: list[dict]) -> list[dict]:
    """Ranked findings, biggest score impact first. Metrics with no score are skipped."""
    found: list[dict] = []
    for m in metrics:
        if m.get("score") is not None and m["name"] in _BUILDERS:
            found.extend(_BUILDERS[m["name"]](m))
    return sorted(found, key=lambda f: f["priority"], reverse=True)