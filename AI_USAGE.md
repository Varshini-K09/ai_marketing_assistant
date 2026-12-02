# AI Usage

This document explains where AI is used in this project, both inside the product and during development, and how its output is controlled and checked.

---

## 1. AI inside the product

**Where:** The `ai_recommendations` app.

**What it does:** After the crawler and analyzer finish, the structured findings (issues found, affected pages, severity, current score) are sent to a language model. The model returns a short set of prioritised, plain-language recommendations for improving the site's search visibility.

**What it does not do:**
- It does not crawl or fetch pages.
- It does not calculate metrics.
- It does not decide the SEO score. The score comes from rule-based checks so results stay repeatable.

**Inputs and outputs:**
- *Input:* a compact summary of the analyzer's findings, not raw page HTML.
- *Output:* recommendations ranked by likely impact, each tied to a specific finding.

**Configuration:** The provider, model name, and API key are set through environment variables (see `.env.example`). No keys are committed to the repository.

**Failure handling:** If the API call fails, times out, or no key is configured, the audit still completes. Issues and the score are shown without the AI-written section.

---

## 2. Guardrails

- **Grounding:** The prompt supplies only the audit's own findings and instructs the model to base advice on them rather than on assumptions about the site.
- **Separation of facts and advice:** Numbers and issue counts always come from the analyzer and are displayed independently of the model's text.
- **Data minimisation:** Only the summarised findings leave the application. No user credentials or unrelated data are sent.
- **Review:** Recommendations are treated as suggestions. A person should check them before acting, especially for changes that affect live pages.

---

## 3. AI during development

AI assistants were used as a development aid for:

- Discussing design options and trade-offs (summarised in `DECISIONS.md`)
- Drafting boilerplate and first versions of some functions
- Suggesting test cases and edge cases
- Reviewing and improving documentation wording

**How it was handled:**
- All generated code was read, run, and edited before being kept.
- The scoring rules, the architecture, and the final structure of the project were my decisions.
- Tests were run against the code regardless of where it originated.

> Note to self before submitting: edit this section so it matches exactly how you used AI tools. Name the tools and say which parts they helped with.

---

## 4. Known limitations

- Model output can be generic or occasionally wrong, so it is not a substitute for expert SEO review.
- Responses can vary between runs even with identical input.
- Quality depends on the detail of the findings passed in.

---

## 5. Possible improvements

- Cache recommendations for unchanged audits to reduce cost and latency
- Validate the model's response against a fixed schema
- Add a lightweight feedback control so users can mark recommendations as useful or not