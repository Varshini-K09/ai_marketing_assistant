# seo_analyzer/scoring.py
"""Overall SEO score: a weighted average of the five metric scores (weights live in settings_audit.WEIGHTS).

A metric whose score is None (for example, every page was noindex so nothing could be judged) is left out
and the remaining weights are rescaled to add up to 100. Otherwise a metric we could not measure would
silently drag the score down or up.
"""
import settings_audit as cfg


def _grade(score: int) -> str:
    for floor, letter in ((90, "A"), (75, "B"), (60, "C"), (40, "D")):
        if score >= floor:
            return letter
    return "F"


def overall_score(metrics: list[dict]) -> dict:
    scored = {m["name"]: m["score"] for m in metrics if m.get("score") is not None}
    excluded = sorted(m["name"] for m in metrics if m.get("score") is None)
    total_weight = sum(cfg.WEIGHTS[name] for name in scored)

    if total_weight == 0:
        return {"score": None, "grade": None, "excluded_metrics": excluded, "breakdown": {}}

    score = round(sum(cfg.WEIGHTS[n] * s for n, s in scored.items()) / total_weight)
    breakdown = {
        name: {
            "score": s,
            "weight": cfg.WEIGHTS[name],
            "effective_weight": round(100 * cfg.WEIGHTS[name] / total_weight, 1),
        }
        for name, s in scored.items()
    }
    return {"score": score, "grade": _grade(score), "excluded_metrics": excluded, "breakdown": breakdown}