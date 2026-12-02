# crawler/robots.py
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import settings_audit as cfg
from crawler.fetcher import fetch


@dataclass
class RobotsInfo:
    url: str
    parser: RobotFileParser
    found: bool = False                      # True only if a real robots.txt was read
    status: int | None = None
    sitemaps: list[str] = field(default_factory=list)
    crawl_delay: float | None = None
    warning: str | None = None

    def allows(self, url: str) -> bool:
        return self.parser.can_fetch(cfg.ROBOT_TOKEN, url)

    def ai_bot_access(self, site_root: str) -> dict[str, bool]:
        """For each known AI bot: True if it may fetch the homepage, False if blocked."""
        return {bot: self.parser.can_fetch(bot, site_root) for bot in cfg.AI_BOTS}


async def load_robots(client, start_url: str) -> RobotsInfo:
    parts = urlsplit(start_url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    res = await fetch(client, robots_url, any_body=True)

    parser = RobotFileParser()
    info = RobotsInfo(url=robots_url, parser=parser, status=res.status)

    if res.status == 200 and res.error is None:
        text = res.body.decode("utf-8", errors="replace")
        parser.parse(text.splitlines())
        info.found = True
    else:
        parser.parse([])                      # no rules = everything allowed
        if res.error or (res.status or 0) >= 500:
            info.warning = "robots.txt could not be read, so the crawl assumed everything is allowed."

    info.sitemaps = parser.site_maps() or []
    delay = parser.crawl_delay(cfg.ROBOT_TOKEN)
    if delay:
        info.crawl_delay = min(float(delay), cfg.MAX_CRAWL_DELAY)
    return info