# crawler/fetcher.py
import asyncio
from dataclasses import dataclass, field

import httpx

import settings_audit as cfg
from crawler.url_validator import InvalidURLError, normalize_url, validate_public_url


@dataclass
class FetchResult:
    url: str                                   # what we asked for
    final_url: str                             # where we ended up after redirects
    status: int | None = None                  # HTTP status, None if the request never completed
    content_type: str = ""
    body: bytes = b""                          # only filled for successful HTML pages
    redirect_chain: list[str] = field(default_factory=list)
    error: str | None = None                   # timeout, connection_error, blocked_address, ...

    @property
    def is_html(self) -> bool:
        ctype = self.content_type.lower()
        return self.status == 200 and ("text/html" in ctype or "application/xhtml+xml" in ctype)


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": cfg.USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        timeout=cfg.REQUEST_TIMEOUT,
        follow_redirects=False,                # we follow redirects ourselves, see fetch()
    )


async def _read_capped(resp: httpx.Response) -> bytes | None:
    """Read the body, but give up (return None) if it exceeds the size cap."""
    chunks, size = [], 0
    async for chunk in resp.aiter_bytes():
        size += len(chunk)
        if size > cfg.MAX_BODY_BYTES:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def fetch(
    client: httpx.AsyncClient,
    url: str,
    method: str = "GET",
    read_body: bool = True,
    any_body: bool = False,
) -> FetchResult:
    """Fetch `url`, following redirects manually with an SSRF check on every hop.

    method    -- "GET" or "HEAD" (HEAD is used by the link checker to save bandwidth)
    read_body -- False = only status/headers are needed, never download the body
    any_body  -- True = also read non-HTML bodies (needed for robots.txt, sitemaps)
    """
    result = FetchResult(url=url, final_url=url)
    current = url

    for _ in range(cfg.MAX_REDIRECTS + 1):
        # SSRF guard on EVERY hop, not just the first URL
        try:
            await asyncio.to_thread(validate_public_url, current)
        except InvalidURLError:
            result.error = "blocked_address"
            return result

        try:
            async with client.stream(method, current) as resp:
                result.status = resp.status_code
                result.final_url = current

                if resp.is_redirect:
                    location = resp.headers.get("location")
                    nxt = normalize_url(location, base=current) if location else None
                    if nxt is None:
                        result.error = "bad_redirect"
                        return result
                    result.redirect_chain.append(nxt)
                    current = nxt
                    continue                   # go round the loop with the new URL

                result.content_type = resp.headers.get("content-type", "")
                if read_body and method != "HEAD" and (result.is_html or (any_body and resp.status_code == 200)):
                    body = await _read_capped(resp)
                    if body is None:
                        result.error = "too_large"
                    else:
                        result.body = body
                return result

        except httpx.TimeoutException:
            result.error = "timeout"
            return result
        except (httpx.TransportError, httpx.InvalidURL):
            result.error = "connection_error"
            return result

    result.error = "too_many_redirects"
    return result