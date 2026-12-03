# AI Marketing Assistant: SEO Audit Tool

An SEO auditing tool built with **Django** and **Python**. Give it a website URL and it will:

1. **Crawl** the site politely (respecting `robots.txt`, rate limits and a page cap).
2. **Analyse** five SEO metrics on every page it fetches.
3. **Score** the site out of 100 and assign a letter grade.
4. **List findings** ranked by severity, with example URLs.
5. **Generate a "This week's actions" list**, written by an LLM (Google Gemini) from the crawler's findings, with an automatic rule-based fallback if the LLM is unavailable.

Everything runs locally. Results are shown in a simple web dashboard and are also available as JSON from an API endpoint.

---

## Table of contents

- [How it works](#how-it-works)
- [The five metrics](#the-five-metrics)
- [Scoring](#scoring)
- [AI recommendations](#ai-recommendations)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Using the tool](#using-the-tool)
- [API reference](#api-reference)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Security notes](#security-notes)
- [Known limitations](#known-limitations)
- [Further documentation](#further-documentation)

---

## How it works

```
 URL + page limit
        |
        v
  +-----------+     robots.txt, rate limit, depth limit,
  |  crawler  | --> time budget, page cap, URL de-duplication
  +-----------+
        |  pages (title, meta, headings, JSON-LD, links ...)
        v
  +--------------+   title_meta | broken_links | structured_data
  | seo_analyzer | --> headings | ai_crawler_access
  +--------------+
        |  metric scores + findings (ranked by priority)
        v
  +--------------------+   Gemini writes the action list;
  | ai_recommendations | --> falls back to rules if the call fails
  +--------------------+
        |
        v
  JSON response  -->  dashboard (templates/dashboard.html)
```

The crawler never fetches the same page twice, treats `/` and `/index.html` as the same page, stops at the page cap or time budget, and keeps going if a single page fails to parse.

## The five metrics

| Metric | Weight | What is checked |
|---|---|---|
| `title_meta` | 25% | Title length 30-60 characters. Meta description length 70-160 characters. Duplicate titles and descriptions are tracked. Pages marked `noindex` are excluded. |
| `broken_links` | 25% | Unique links are requested and sorted into *broken*, *unverified* (for example timeouts) and *not checked*. Redirect chains are recorded. |
| `structured_data` | 20% | A page passes if it has at least one valid JSON-LD block and none are invalid. The recommended types (Organization, Product, BreadcrumbList) are advice only and do not change the score. |
| `headings` | 15% | Exactly one H1 per page, and no skipped levels (for example H1 straight to H3). `noindex` pages are excluded. |
| `ai_crawler_access` | 15% | Whether `robots.txt` blocks GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended or CCBot, and whether pages look JavaScript-dependent (under 200 visible characters and at least 3 scripts). A missing `robots.txt` means nothing is blocked. |

## Scoring

- Page-based metrics score as the **share of pages that pass**, multiplied by 100. For example, 2 of 20 pages passing the heading rules gives a score of 10.
- The overall score is the **weighted average** of the metric scores using the weights above.
- If a metric cannot be evaluated, it is listed under `excluded_metrics` and the remaining weights are rescaled (`effective_weight`).
- Scores and findings are produced by code in `seo_analyzer/`. **The LLM never changes a score.**

## AI recommendations

The "This week's actions" list is written by Google Gemini from the structured findings (not from raw HTML). Each action has a finding id, an action, a reason, an effort level and a severity.

If the LLM call fails for any reason (missing key, retired model, quota, timeout, bad response), the tool falls back to a **rule-based list** built from the same findings, and the dashboard says why. See [AI_USAGE.md](AI_USAGE.md) for the details.

## Project structure

```
ai_marketing_assistant/
├── manage.py
├── settings_audit.py        # crawler and audit tunables (limits, delays, concurrency)
├── requirements.txt
├── .env.example             # variable names only, no real values
├── config/                  # Django project: settings and URL routing
├── auditor/                 # Django app: audit endpoint and dashboard view
├── crawler/
│   ├── crawler.py           # crawl loop, de-duplication, limits
│   ├── fetcher.py           # HTTP client and fetching
│   ├── parser.py            # HTML -> page data (title, meta, headings, links, JSON-LD)
│   ├── robots.py            # robots.txt loading and rules
│   └── url_validator.py     # URL validation and internal-link checks
├── seo_analyzer/
│   ├── title_meta.py
│   ├── broken_links.py
│   ├── structured_data.py
│   ├── headings.py
│   ├── ai_access.py
│   ├── scoring.py           # weights and overall score
│   └── priorities.py        # findings, priorities, rule-based actions
├── ai_recommendations/
│   ├── llm_client.py        # Gemini REST client
│   └── prompt.py            # system prompt
├── templates/
│   └── dashboard.html       # single-page dashboard
├── tests/
├── README.md
├── RESULTS.md               # audit results on real sites
├── DECISIONS.md             # design decisions and trade-offs
└── AI_USAGE.md              # how AI is used, and where it falls short
```

## Getting started

**Requirements:** Python 3.10 or newer, and a Google Gemini API key (optional: without one, the tool uses the rule-based fallback).

```bash
# 1. Get the code
git clone https://github.com/Varshini-K09/ai_marketing_assistant.git
cd ai_marketing_assistant

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your .env file from the template
cp .env.example .env
# then edit .env and fill in the values (see Configuration below)

# 5. Run the server
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in your browser.

## Configuration

Settings are read from `.env` when the server starts, so **restart the server after editing it**.

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | No | Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). If missing, the rule-based fallback is used. |
| `GEMINI_MODEL` | No | Model name. Defaults to the value in `ai_recommendations/llm_client.py`. Model names change over time; if you see a 404, update this. |
| `DJANGO_SECRET_KEY` | Yes | Django secret key. Generate one with the command below. |
| `DJANGO_DEBUG` | No | `True` for local development. Use `False` anywhere else. |
| `DJANGO_ALLOWED_HOSTS` | No | Comma-separated hosts, for example `localhost,127.0.0.1`. |

Generate a Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Wrap the value in single quotes in `.env`, because these keys can contain characters such as `#`, `$` and `%`.

Crawler limits (default and maximum pages, request delay, concurrency, depth, total time budget) are defined in `settings_audit.py`. The dashboard accepts 1 to 100 pages.

## Using the tool

1. Open the dashboard.
2. Enter a site URL, for example `https://example.com`, and the maximum number of pages to crawl.
3. Click **Run audit**. A crawl can take from a few seconds to a couple of minutes.
4. Read the overall score, the metric table, this week's actions, and the findings. The full JSON is under **Raw JSON**.

## API reference

### `POST /api/audit/`

Request body (JSON):

```json
{ "url": "https://example.com", "max_pages": 20 }
```

Example:

```bash
curl -s -X POST http://127.0.0.1:8000/api/audit/ \
  -H "Content-Type: application/json" \
  -d '{"url": "https://quotes.toscrape.com", "max_pages": 20}'
```

Successful response (abridged):

```json
{
  "url": "https://quotes.toscrape.com/",
  "site": "https://quotes.toscrape.com/",
  "overall": {
    "score": 42,
    "grade": "D",
    "excluded_metrics": [],
    "breakdown": {
      "title_meta": { "score": 0, "weight": 25, "effective_weight": 25 }
    }
  },
  "metrics": { "title_meta": {}, "broken_links": {}, "structured_data": {}, "headings": {}, "ai_crawler_access": {} },
  "crawl": { "pages_crawled": 20, "elapsed_seconds": 9.38, "hit_page_cap": true, "hit_depth_limit": false, "hit_time_budget": false, "pages_skipped_by_robots": 0 },
  "findings": [
    { "id": "no_structured_data", "metric": "structured_data", "severity": "high", "priority": 20,
      "title": "...", "detail": "...", "fix": "...", "affected": 20, "total": 20, "examples": ["..."] }
  ],
  "recommendations": {
    "source": "llm",
    "actions": [
      { "finding_id": "title_issues", "action": "...", "why": "...", "effort": "high", "severity": "high", "examples": ["..."] }
    ]
  }
}
```

When the LLM is not used, `recommendations.source` is `"rules"` and a `note` explains why.

Errors return a non-2xx status with this shape:

```json
{ "error": { "code": "blocked_by_robots", "detail": "This site's robots.txt does not allow crawling the start page." } }
```

## Testing

Unit tests live in `tests/`. Run them with:

```bash
python manage.py test
```

(If the suite uses pytest, run `pytest` instead.)

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Dashboard says "Rule-based list. LLM not used (llm_call_failed: HTTP 404 ...)" | The configured Gemini model is retired or unavailable to your key. Set `GEMINI_MODEL` in `.env` to a current model, then restart the server. |
| `llm_call_failed: HTTP 400/403 ...` | The API key is invalid, restricted or revoked. Create a new key in Google AI Studio. |
| `llm_call_failed: HTTP 429 ...` | Quota or rate limit reached. Wait, or reduce usage. |
| `no_api_key` | `GEMINI_API_KEY` is empty or missing from `.env`. |
| Changes to `.env` have no effect | `.env` is read at startup. Stop the server (Ctrl+C) and start it again. |
| `blocked_by_robots` | The site's `robots.txt` disallows crawling the start page. The tool respects this and will not crawl it. |
| "Display error: ..." on the dashboard | The API returned data, but the page could not render it. Open the browser console for details. |
| Page count lower than the limit | The cap counts fetches, not analysed pages. Non-HTML fetches (files, images) use a slot but are not analysed. |

## Security notes

- **Never commit `.env`.** It is listed in `.gitignore`; only `.env.example` (variable names with no values) belongs in the repo.
- If a key or secret is ever pasted into a chat, an issue or a commit, treat it as exposed and regenerate it.
- The Gemini key is sent in a request header, not in the URL, so it does not appear in error messages or logs.
- The dashboard builds its page with `textContent` only, so text from a crawled site cannot inject HTML or scripts into it.
- The crawler respects `robots.txt`, applies a delay between requests, and limits concurrency, depth, page count and total time.

## Known limitations

- **Broken-link coverage is partial.** Only a limited number of unique links are checked per audit, and the score does not yet show how many were skipped.
- **Duplicate meta descriptions** are measured but do not yet produce a finding.
- **Page-based scoring is all-or-nothing per page.** A page with one small problem counts as failed.
- **The 30-60 character title rule is strict.** Many reasonable titles (for example "Help | Python.org") fail it.
- **Schema advice assumes a shop.** The recommended types (Organization, Product, BreadcrumbList) will not suit every site.
- **`http://` and `https://` versions of the same URL are not merged** during de-duplication.
- **LLM wording can be vague** and sometimes drops the exact character ranges from the findings.

See [RESULTS.md](RESULTS.md) for the evidence behind these, and [DECISIONS.md](DECISIONS.md) for planned fixes.

## Further documentation

- [RESULTS.md](RESULTS.md): audit results on real sites and what they showed
- [DECISIONS.md](DECISIONS.md): design decisions, trade-offs and open issues
- [AI_USAGE.md](AI_USAGE.md): how the LLM is used, its limits, and how failures are handled