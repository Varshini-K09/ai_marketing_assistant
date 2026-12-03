# crawler/crawler.py
import asyncio
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit
 
import settings_audit as cfg
from crawler.fetcher import FetchResult, fetch, make_client
from crawler.parser import PageData, parse_page
from crawler.robots import RobotsInfo, load_robots
from crawler.url_validator import InvalidURLError, is_internal
 
_INDEX_NAMES = ("index.html", "index.htm", "index.php")
 
 
def normalize_url(url: str) -> str:
    """Dedupe key only (the original URL is still what gets fetched).
 
    Drops the fragment, lowercases scheme and host, and treats '/dir/index.html' as '/dir/'
    so the homepage is not crawled twice as '/' and '/index.html'.
    """
    parts = urlsplit(url)
    path = parts.path or "/"
    for name in _INDEX_NAMES:
        if path.endswith("/" + name):
            path = path[: -len(name)]
            break
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))
 
 
@dataclass
class CrawlResult:
    start_url: str
    root_url: str
    pages: list[PageData] = field(default_factory=list)
    fetches: dict[str, FetchResult] = field(default_factory=dict)       # requested URL -> result
    link_sources: dict[str, set[str]] = field(default_factory=dict)     # target URL -> pages linking to it
    discovered: set[str] = field(default_factory=set)
    skipped_by_robots: set[str] = field(default_factory=set)
    robots: RobotsInfo | None = None
    hit_page_cap: bool = False
    hit_depth_limit: bool = False
    hit_time_budget: bool = False
    elapsed: float = 0.0
 
 
class Crawler:
    def __init__(self, start_url: str, max_pages: int = cfg.DEFAULT_MAX_PAGES):
        self.start_url = start_url
        self.max_pages = max(1, min(max_pages, cfg.MAX_PAGES_LIMIT))
        self.result = CrawlResult(start_url=start_url, root_url=start_url)
        # Normalized keys of URLs already queued, so nothing is fetched twice.
        self.scheduled: set[str] = {normalize_url(start_url)}
        self.delay = cfg.REQUEST_DELAY
        self.deadline = 0.0
        self._sem: asyncio.Semaphore | None = None
 
    async def run(self) -> CrawlResult:
        started = time.monotonic()
        self.deadline = started + cfg.TOTAL_TIME_BUDGET
        self._sem = asyncio.Semaphore(cfg.CONCURRENCY)
 
        async with make_client() as client:
            robots = await load_robots(client, self.start_url)
            self.result.robots = robots
            if not robots.allows(self.start_url):
                raise InvalidURLError("blocked_by_robots", "This site's robots.txt does not allow crawling the start page.")
            self.delay = max(cfg.REQUEST_DELAY, robots.crawl_delay or 0)
 
            frontier, depth = [self.start_url], 0
            while frontier:
                remaining = self.max_pages - len(self.result.fetches)
                if remaining <= 0:
                    self.result.hit_page_cap = True
                    break
                if time.monotonic() >= self.deadline:
                    self.result.hit_time_budget = True
                    break
                if len(frontier) > remaining:
                    self.result.hit_page_cap = True
                batch = frontier[:remaining]
 
                outcomes = await asyncio.gather(*(self._visit(client, url) for url in batch))
 
                frontier = []
                for page in outcomes:
                    if page is None:
                        continue
                    self.result.pages.append(page)
                    self._collect_links(page, depth, robots, frontier)
                depth += 1
 
        self.result.elapsed = round(time.monotonic() - started, 2)
        return self.result
 
    async def _visit(self, client, url: str) -> PageData | None:
        async with self._sem:                                   # at most CONCURRENCY requests at once
            if time.monotonic() >= self.deadline:
                self.result.hit_time_budget = True
                return None
            await asyncio.sleep(self.delay)                     # politeness pause
            res = await fetch(client, url)
 
        if url == self.start_url:
            self.result.root_url = res.final_url                # the start URL may redirect (http -> https, etc.)
        self.result.fetches[url] = res
        if res.final_url != url:                                # redirect target: don't fetch it again later
            self.scheduled.add(normalize_url(res.final_url))
            self.result.discovered.add(res.final_url)
 
        if not res.is_html or not is_internal(res.final_url, self.result.root_url):
            return None
        try:
            page = parse_page(res.final_url, res.body)
        except Exception:                                       # one broken page must never kill the audit
            res.error = "parse_error"
            return None
        finally:
            res.body = b""                                      # free memory, we only need the PageData now
        return page
 
    def _collect_links(self, page: PageData, depth: int, robots: RobotsInfo, frontier: list[str]) -> None:
        for link in page.links:
            if not is_internal(link, self.result.root_url):
                continue
            self.result.link_sources.setdefault(link, set()).add(page.url)
            self.result.discovered.add(link)
            key = normalize_url(link)
            if key in self.scheduled:
                continue
            if depth + 1 > cfg.MAX_DEPTH:
                self.result.hit_depth_limit = True
                continue
            if not robots.allows(link):
                self.result.skipped_by_robots.add(link)
                continue
            self.scheduled.add(key)
            frontier.append(link)
 