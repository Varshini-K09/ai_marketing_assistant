# seo_analyzer/ai_access.py
"""Metric 5 (chosen): can AI search engines reach and read the site?

Two signals:
  1. robots.txt: is each AI crawler (GPTBot, ClaudeBot, PerplexityBot ...) allowed on the homepage?
  2. Content without JavaScript: most AI crawlers do not run JS, so a page whose text only appears
     after scripts run is invisible to them. We flag pages with almost no text but several scripts.
"""
import settings_audit as cfg
from crawler.parser import PageData
from crawler.robots import RobotsInfo


def _is_thin(p: PageData) -> bool:
    return p.text_length < cfg.THIN_TEXT_MIN and p.script_count >= cfg.THIN_SCRIPT_MIN


def analyze_ai_access(pages: list[PageData], robots: RobotsInfo | None, site_root: str) -> dict:
    if robots is None:                                  # crawl never got as far as robots.txt
        return {"name": "ai_crawler_access", "score": None, "reason": "robots_unavailable"}

    bots = robots.ai_bot_access(site_root)
    blocked = sorted(b for b, allowed in bots.items() if not allowed)
    allowed_share = (len(bots) - len(blocked)) / len(bots)

    counted = [p for p in pages if not p.noindex]
    thin = [p.url for p in counted if _is_thin(p)]
    readable_share = 1 - len(thin) / len(counted) if counted else 1.0

    w = cfg.AI_ACCESS_BOT_WEIGHT
    score = round(100 * (w * allowed_share + (1 - w) * readable_share))

    return {
        "name": "ai_crawler_access",
        "score": score,
        "robots_txt_found": robots.found,
        "bots": bots,
        "bots_blocked": blocked,
        "pages_evaluated": len(counted),
        "js_dependent_pages": thin,
        "rules": {
            "bot_share_weight": w,
            "thin_page": f"under {cfg.THIN_TEXT_MIN} visible characters and at least {cfg.THIN_SCRIPT_MIN} scripts",
        },
        "warning": robots.warning,
    }