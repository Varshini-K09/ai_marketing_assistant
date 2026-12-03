# Results

This file records what the audit tool found when run against real sites, what those runs revealed about the tool itself, and what was changed as a result.

Runs were made locally in December 2026 through the dashboard (`POST /api/audit/`).

## Summary

| Site | Pages analysed | Time | Score | Grade | Recommendations by |
|---|---|---|---|---|---|
| `example.com` | 1 | 0.77s | 40 | D | LLM |
| `quotes.toscrape.com` | 20 (page cap reached) | 9.38s | 42 | D | LLM |
| `python.org` | 29 (page cap of 30 reached) | 4.49s | 65 | C | LLM |
| `books.toscrape.com` (first run, 5 pages) | 5 (page cap reached) | 5.99s | 40 | D | Rule-based (Gemini call failed) |

The page cap counts fetches, not analysed pages, so a non-HTML fetch can leave the analysed count one or two below the cap (as with python.org).

## Metric scores

| Site | title_meta (25%) | broken_links (25%) | structured_data (20%) | headings (15%) | ai_crawler_access (15%) |
|---|---|---|---|---|---|
| example.com | 0 | 100 | 0 | 0 | 100 |
| quotes.toscrape.com | 0 | 100 | 0 | 10 | 100 |
| python.org | 3 | 100 | 100 | 31 | 100 |
| books.toscrape.com (5 pages) | 0 | 100 | 0 | 0 | 100 |

Check on the arithmetic for quotes.toscrape.com: (0×25 + 100×25 + 0×20 + 10×15 + 100×15) / 100 = 41.5, shown as 42.

## Run details

### example.com (1 page)

- Title "Example Domain" is 14 characters, below the 30-60 target.
- No meta description, no H1 (no headings at all), no JSON-LD.
- No `robots.txt`, so all six AI crawlers count as allowed.
- No links to check, so `broken_links` scored 100 with `unique_links_checked: 0` (see issue 3 below).

### quotes.toscrape.com (20 pages)

- All 20 pages share one title, "Quotes to Scrape" (16 characters): too short, and duplicated on every page.
- No page has a meta description or JSON-LD.
- Headings: only 2 of 20 pages pass (the home page and `/login`). The other 18 skip a level.
- Links: 70 unique links checked, 49 not checked, none broken.
- No `robots.txt`.
- Author pages were crawled with `http://` URLs while the rest used `https://`, because that is how the site links to them.

### python.org (29 pages analysed, cap of 30)

- **Titles:** 10 of 29 are under 30 characters (for example "Help | Python.org", 17 characters). The rest are within range.
- **Meta descriptions:** 27 too short and 1 too long (259 characters). **26 pages share the same description**, "The official home of the Python Programming Language". Only one page, `/doc/av/`, passes both title and meta rules, which gives `title_meta` a score of 3.
- **Structured data:** every page has valid `WebSite` JSON-LD, so the score is 100. Organization, Product and BreadcrumbList were not found (advice only).
- **Headings:** 9 of 29 pages pass. 16 pages have more than one H1 (up to 13 on `/about/quotes/`) and 18 skip a heading level.
- **Links:** 83 unique links checked, **4,344 not checked**, none broken, 1 unverified (a timeout on an old `.dmg` download link).
- `robots.txt` found; no AI crawler is blocked.

### books.toscrape.com (first run, 5 pages, before the fixes)

- 40 / D. Both `https://books.toscrape.com/` and `https://books.toscrape.com/index.html` were crawled as separate pages, which produced a false "1 title reused across 2 pages" finding and wasted one of the 5 page slots.
- All 5 pages skipped a heading level, had no JSON-LD and had missing or badly sized meta descriptions.
- The Gemini call failed with an HTTP error, so the rule-based list was shown.
- **Still to do:** re-run at 20 pages to confirm the `/` vs `/index.html` fix. Add the result here.

## What the runs showed about the tool

| # | Observation | Evidence | Status |
|---|---|---|---|
| 1 | Duplicate meta descriptions are measured but never reported as a finding. | python.org: 26 pages share one description; recorded in `duplicate_meta_descriptions`, absent from `findings`. | Open |
| 2 | LLM actions are vaguer than the rule-based fixes. | LLM wrote "appropriate length" and "target length" where the finding said 30-60 and 70-160 characters. | Open (prompt work) |
| 3 | `broken_links` can score 100 with little or no coverage. | example.com: 0 links checked. python.org: 83 checked, 4,344 not. | Open |
| 4 | The title rule is strict for well-run sites. | "Our Community \| Python.org" (26 characters) fails; python.org scores 3 on `title_meta`. | Decision recorded; see DECISIONS.md |
| 5 | The LLM misdescribed python.org's meta problem as "missing" when it is "too short" and duplicated. | Dashboard action text vs `meta_status` values in the JSON. | Open (prompt work) |
| 6 | `http://` and `https://` forms of a URL are not merged. | quotes.toscrape.com author pages crawled as `http://`. | Open |
| 7 | The homepage was crawled twice (`/` and `/index.html`). | books.toscrape.com first run. | **Fixed** |
| 8 | Dashboard crashed when drawing "Raw JSON". | "Cannot read properties of undefined (reading 'append')". | **Fixed** |
| 9 | Gemini failure gave no useful message. | Only `HTTPStatusError` shown; real cause was a retired model (HTTP 404). | **Fixed** |

## Changes made because of these runs

1. **Dashboard:** fixed the chained `append()` bug, separated network errors from display errors, and made example URLs show one per line.
2. **LLM client:** the HTTP status and Google's error message are now shown, which exposed the retired-model 404. The model is now set through `GEMINI_MODEL`.
3. **Crawler:** URLs are de-duplicated on a normalised key so `/` and `/index.html` count as one page.

## Reading the scores

- Scores reflect the **share of pages that pass**, not how bad the failures are. A page that misses the title range by 2 characters counts the same as a page with no title.
- The practice sites (`example.com`, `quotes.toscrape.com`, `books.toscrape.com`) score low because they are minimal pages with no meta tags or structured data, which is accurate.
- python.org scores much higher mainly because of valid structured data on every page and passing headings on about a third of pages.

## Reproducing a run

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/`, enter the URL and page limit from the table above, and click **Run audit**. Results depend on the live site at the time of the run, and on Gemini's wording for the action list, so exact text can differ between runs.