# Design Decisions

This document records the main technical choices made while building the SEO audit tool, the alternatives considered, and the reasoning behind each. Items marked **Trade-off** are things I knowingly accepted and would revisit with more time.

---

## 1. Django as the web framework

**Decision:** Build the application on Django rather than Flask or FastAPI.

**Why:** The tool needs a UI, form handling, persistent storage of audit results, and an admin view for inspecting past runs. Django provides all of that out of the box, so effort went into the audit logic instead of wiring up infrastructure.

**Alternatives considered:**
- *Flask:* lighter, but I would have assembled the ORM, forms, and admin myself.
- *FastAPI:* strong for pure APIs, but a poor fit for a server-rendered dashboard.

**Trade-off:** Django is heavier than this project strictly needs.

---

## 2. Modular app structure

**Decision:** Split the project into separate apps with a single responsibility each:

| App | Responsibility |
|---|---|
| `crawler` | Fetches pages and extracts raw HTML |
| `seo_analyzer` | Computes SEO metrics from crawled content |
| `auditor` | Orchestrates a run, scores it, and stores results |
| `ai_recommendations` | Turns findings into written recommendations |
| `config` | Project settings and URL routing |

**Why:** Each stage can be tested and changed on its own. For example, the AI provider can be swapped without touching the crawler, and scoring rules can change without re-crawling anything.

---

## 3. Crawl scope and limits

**Decision:** Crawl a bounded set of pages (same domain only, capped page count, request timeouts, polite delay between requests).

**Why:** An uncapped crawler is slow, can hammer a target site, and can run forever on large or looping sites. Limits keep audits predictable and respectful.

**Trade-off:** Very large sites get a sample rather than a full audit. The cap is configurable.

---

## 4. Static HTML parsing instead of a headless browser

**Decision:** Parse server-rendered HTML with `requests` and an HTML parser rather than driving a headless browser.

**Why:** It is fast, light on resources, and easy to run anywhere. Most on-page SEO signals (titles, meta tags, headings, links, image alt text) are present in the initial HTML.

**Trade-off:** Content injected by client-side JavaScript is not seen. Sites that are fully JS-rendered will be under-analysed. Adding Playwright as an optional mode is the obvious next step.

---

## 5. Metrics included in the audit

**Decision:** Focus on a defined set of on-page and technical signals, including title and meta description presence and length, heading structure, image alt text, internal and broken links, canonical tags, and HTTP status codes.

**Why:** These are well understood, objectively measurable, and directly actionable. Subjective signals such as content quality are left to the AI layer rather than hard-coded rules.

---

## 6. Transparent, rule-based SEO score

**Decision:** Calculate the overall score from weighted, rule-based checks rather than asking an AI model to assign it.

**Why:** A score has to be repeatable. Running the same site twice should give the same number, and every point lost should trace back to a specific issue. A model-generated score would vary between runs and be hard to defend.

**Trade-off:** The weights are my judgement, not an industry standard. They are defined in one place so they can be tuned easily.

---

## 7. AI used for recommendations, not for measurement

**Decision:** The AI layer receives the structured findings produced by the analyzer and writes prioritised recommendations from them. It does not compute metrics or the score.

**Why:** Keeping facts deterministic and using the model only for explanation and prioritisation limits the chance of invented numbers. It also keeps the audit usable if the AI service is unavailable.

**Fallback:** If the AI call fails or no API key is set, the audit still completes and shows the issues and score without generated recommendations.

---

## 8. Secrets and configuration through environment variables

**Decision:** API keys and environment-specific settings are read from a `.env` file. Only `.env.example` is committed.

**Why:** Keeps credentials out of version control and makes local, test, and production setups easy to separate. `settings_audit.py` holds the audit-specific tunables (limits, weights, timeouts) so they are not scattered through the code.

---

## 9. Testing approach

**Decision:** Unit tests focus on the analyzer and scoring logic using fixed HTML samples, with network and AI calls mocked.

**Why:** These are the parts where a silent bug would produce wrong results. Mocking keeps the suite fast and independent of external services.

**Trade-off:** There is less end-to-end coverage of real crawls.

---

## Open questions and future work

- Optional JavaScript rendering for dynamic sites
- Performance metrics (page speed, Core Web Vitals)
- Scheduled re-audits and score history over time
- Exportable PDF or CSV reports
- Calibrating score weights against a larger set of real sites