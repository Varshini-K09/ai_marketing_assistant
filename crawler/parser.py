# crawler/parser.py
import json
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from crawler.url_validator import normalize_url


@dataclass
class PageData:
    url: str
    title: str | None = None            # None = missing OR empty
    title_count: int = 0                # more than one <title> is a defect
    meta_description: str | None = None
    heading_levels: list[int] = field(default_factory=list)   # e.g. [1, 2, 2, 3] in document order
    links: list[str] = field(default_factory=list)            # normalised absolute http(s) URLs
    jsonld_types: list[str] = field(default_factory=list)     # e.g. ["Organization", "Product"]
    jsonld_invalid: int = 0             # JSON-LD blocks that failed to parse
    noindex: bool = False
    text_length: int = 0                # visible text characters
    script_count: int = 0

    @property
    def title_length(self) -> int:
        return len(self.title) if self.title else 0

    @property
    def meta_length(self) -> int:
        return len(self.meta_description) if self.meta_description else 0

    @property
    def h1_count(self) -> int:
        return self.heading_levels.count(1)


def _clean(text: str | None) -> str | None:
    """Collapse all whitespace; return None if nothing is left."""
    if text is None:
        return None
    collapsed = " ".join(text.split())
    return collapsed or None


def _collect_types(data, found: list[str]) -> None:
    """Gather @type values from a JSON-LD object, a list of objects, or an @graph."""
    if isinstance(data, list):
        for item in data:
            _collect_types(item, found)
    elif isinstance(data, dict):
        t = data.get("@type")
        if isinstance(t, str):
            found.append(t)
        elif isinstance(t, list):
            found.extend(x for x in t if isinstance(x, str))
        if "@graph" in data:
            _collect_types(data["@graph"], found)


def parse_page(url: str, body: bytes) -> PageData:
    soup = BeautifulSoup(body, "lxml")
    page = PageData(url=url)

    # --- title ---
    titles = soup.find_all("title")
    page.title_count = len(titles)
    if titles:
        page.title = _clean(titles[0].get_text())

    # --- meta tags ---
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").lower()
        if name == "description" and page.meta_description is None:
            page.meta_description = _clean(meta.get("content"))
        elif name == "robots" and "noindex" in (meta.get("content") or "").lower():
            page.noindex = True

    # --- headings ---
    page.heading_levels = [int(h.name[1]) for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]

    # --- links ---
    seen = dict.fromkeys(
        n for a in soup.find_all("a", href=True)
        if (n := normalize_url(a["href"].strip(), base=url)) is not None
    )
    page.links = list(seen)                     # dict keys keep order and remove duplicates

    # --- JSON-LD ---
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            _collect_types(json.loads(script.string or script.get_text()), page.jsonld_types)
        except ValueError:
            page.jsonld_invalid += 1

    # --- JavaScript-rendering signals (do this LAST: decompose() deletes tags) ---
    page.script_count = len(soup.find_all("script"))
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    page.text_length = len(" ".join(soup.get_text().split()))

    return page