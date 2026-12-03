# Design decisions

Each entry records what was decided, why, and what it costs. Open issues and planned changes are at the end.

## 1. Architecture

### 1.1 Django app with a JSON API and a single-page dashboard
**Decision:** Django serves one HTML page (`templates/dashboard.html`) and one JSON endpoint (`POST /api/audit/`). The page calls the API and draws the result in the browser.
**Why:** The API can be used on its own (curl, scripts), and the dashboard stays small with no front-end build step.
**Cost:** The crawl runs inside the request, so a large audit keeps the browser waiting. The time budget and page cap keep this bounded.

### 1.2 Asynchronous crawler using `httpx`
**Decision:** The crawler uses `asyncio` with a semaphore to fetch several pages at once, up to a configured concurrency.
**Why:** Crawling is network-bound. Concurrency makes a 20-30 page audit finish in seconds instead of minutes.
**Cost:** Concurrency has to be balanced against being polite to the site (see 2.1).

### 1.3 Separate packages for each stage
**Decision:** `crawler/`, `seo_analyzer/` and `ai_recommendations/` are separate. Each analyser works on parsed page data, not on raw HTML or the network.
**Why:** Each metric can be tested alone, and the LLM can be swapped or removed without touching scoring.

## 2. Crawling

### 2.1 Be polite by default
**Decision:** The crawler reads `robots.txt` and refuses to crawl a start page it disallows (`blocked_by_robots`). It honours `Crawl-delay` when it is larger than the configured delay, pauses between requests, limits concurrency, and stops at the page cap, depth limit or total time budget.
**Why:** An audit tool should not behave like a scraper that hammers a site.
**Cost:** Audits are slower than they could be, and `hit_page_cap`, `hit_depth_limit` and `hit_time_budget` can truncate coverage. These flags are reported in every response so the truncation is visible.

### 2.2 De-duplicate on a normalised URL
**Decision:** The queue uses a normalised key (fragment removed, scheme and host lower-cased, `/dir/index.html` treated as `/dir/`). The original URL is still the one fetched.
**Why:** The first books.toscrape.com run crawled `/` and `/index.html` as two pages, which wasted a page slot and produced a false "title reused across 2 pages" finding.
**Cost:** A server that really serves different content at `/index.html` would be merged with `/`. This is rare, so it was accepted.
**Not yet handled:** `http://` and `https://` forms of the same URL are still treated as different pages (see open issue A).

### 2.3 One broken page must not stop the audit
**Decision:** Parse errors are caught per page, the page is skipped, and the fetch is marked `parse_error`. Response bodies are released after parsing.
**Why:** Real sites contain malformed HTML. Losing the whole audit over one page is worse than losing one page.

### 2.4 Redirects are followed once
**Decision:** The redirect target is added to the already-scheduled set, and the start URL's final address becomes the site root.
**Why:** Avoids fetching the destination of a redirect a second time, and makes `http://` to `https://` start URLs work.

## 3. Metrics and scoring

### 3.1 Five metrics and their weights
| Metric | Weight | Reason |
|---|---|---|
| `title_meta` | 25% | Titles and descriptions are the most visible on-page signals in search results. |
| `broken_links` | 25% | Broken links hurt users and crawling directly. |
| `structured_data` | 20% | Helps search engines and AI assistants understand a page. |
| `headings` | 15% | Gives pages a clear outline. This was a chosen metric rather than a required one. |
| `ai_crawler_access` | 15% | Whether AI crawlers are allowed to read the site matters more each year. |

**Cost:** Weights are a judgement call. They live in `seo_analyzer/scoring.py` and are easy to change.

### 3.2 Score = share of pages that pass
**Decision:** Page-based metrics score as `pass rate × 100`. The overall score is the weighted average, and metrics that cannot be evaluated are listed in `excluded_metrics` with the other weights rescaled.
**Why:** Simple to explain and to verify by hand. For example, 2 of 20 pages passing gives 10.
**Cost:** All-or-nothing per page. A title missing by 2 characters counts the same as no title at all, so scores can look harsh (python.org scores 3 on `title_meta`). A graded score per page is a possible later change.

### 3.3 Fixed rules, shown in the output
**Decision:** Title 30-60 characters; meta description 70-160 characters; one H1 per page; no skipped heading levels; at least one valid JSON-LD block and none invalid. The rules are included in each metric's JSON.
**Why:** Concrete thresholds make results reproducible and the fixes obvious.
**Cost:** The title minimum is strict. Short, clear titles such as "Help | Python.org" fail it. It is kept because it is a widely used guideline, but it should be treated as a guideline, not a defect in the site.

### 3.4 `noindex` pages are excluded
**Decision:** Pages marked `noindex` do not count towards `title_meta` or `headings`. The number excluded is reported.
**Why:** Pages the site owner has asked search engines to ignore should not lower the score.

### 3.5 Recommended schema types are advice only
**Decision:** Missing Organization, Product or BreadcrumbList types produce a low-severity finding that does not change the score.
**Why:** Whether a type applies depends on the site. A blog does not need Product markup.
**Cost:** The advice is shop-oriented and can look irrelevant (see example.com).

### 3.6 Broken links: separate "broken", "unverified" and "not checked"
**Decision:** A link that times out is `unverified`, not `broken`. Links beyond the checking limit are counted as `not_checked`.
**Why:** A timeout is not proof that a link is dead. Counting it as broken would create false alarms.
**Cost:** The score does not yet reflect coverage (see open issue C).

### 3.7 AI crawler access
**Decision:** The metric checks six bots (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, CCBot), weights bot access at 0.7, and flags pages that look JavaScript-dependent (under 200 visible characters and at least 3 scripts). A missing `robots.txt` means everything is allowed.
**Why:** If the content is not in the HTML or the bot is blocked, AI tools cannot read the page.

## 4. AI recommendations

### 4.1 The LLM writes text, not scores
**Decision:** Scores and findings are computed by code. Gemini only turns the findings into a short action list.
**Why:** Numbers must be reproducible and explainable. An LLM is used where wording matters, not where correctness does.

### 4.2 Always have a deterministic fallback
**Decision:** If the LLM call fails for any reason, the response uses a rule-based action list built from the findings, and says why in `recommendations.note`.
**Why:** The tool must still give useful output without an API key, quota, or network access.

### 4.3 Gemini through its REST API
**Decision:** `ai_recommendations/llm_client.py` calls the REST endpoint with `httpx`. It sends a system instruction, asks for JSON output, uses temperature 0.2 and a 20-second timeout, and passes the API key in a request header.
**Why:** No extra SDK dependency, the same HTTP client as the crawler, and the key never appears in a URL.

### 4.4 The model name is configuration, not code
**Decision:** The model comes from `GEMINI_MODEL`, with a default in code.
**Why:** `gemini-2.5-flash` was retired for new users and returned HTTP 404, which silently pushed every audit onto the fallback list. A retired model should be fixable by editing `.env`, not the source. The default is now `gemini-3.5-flash-lite`.

### 4.5 Failures must be visible
**Decision:** The client keeps the HTTP status and a trimmed copy of Google's error message (200 characters), logs them, and passes them to the dashboard.
**Why:** The original error, `HTTPStatusError`, hid the real cause for several debugging rounds.

## 5. Dashboard

### 5.1 Build the page with `textContent` only
**Decision:** All text from a crawled site is inserted with `textContent`, never as HTML.
**Why:** Titles, URLs and headings come from sites we do not control. This prevents script injection into the dashboard.

### 5.2 Separate error types
**Decision:** The page distinguishes "request failed", an API error response, and a "display error" while rendering.
**Why:** A rendering bug (the chained `append()` call) was being reported as a "network error", which pointed the debugging in the wrong direction.

## 6. Secrets and configuration

**Decision:** Secrets live in `.env`, which is git-ignored. `.env.example` contains variable names only. Settings are read at startup.
**Why:** Keys must never be committed. If a key is ever shared in a chat, an issue or a commit, it is regenerated.

## Open issues and planned changes

| ID | Issue | Planned change |
|---|---|---|
| A | `http://` and `https://` versions of a URL are crawled as different pages. | Treat them as the same key during de-duplication, using the start URL's scheme. |
| B | Duplicate meta descriptions are measured but produce no finding (python.org: 26 pages share one). | Add a `duplicate_meta_descriptions` finding, like the one for titles. |
| C | `broken_links` can score 100 with few or zero links checked. | Report coverage, and exclude the metric (or mark it "n/a") when nothing was checked. |
| D | LLM actions are vague and sometimes drop the character ranges. | Tighten the prompt: keep the numeric targets, quote the current value, and describe the actual problem (missing vs too short vs duplicated). |
| E | Page-level scoring is all-or-nothing. | Consider partial credit, or weight by severity. |
| F | Title minimum of 30 characters is strict. | Keep as a guideline, or make it configurable. |
| G | Re-run books.toscrape.com at 20 pages to confirm the `/index.html` fix. | Add the result to RESULTS.md. |