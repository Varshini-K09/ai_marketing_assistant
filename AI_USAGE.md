# AI usage

This file explains where AI is used in this project, where it is deliberately **not** used, what went wrong in practice, and how failures are handled.

## 1. Where AI is used in the product

### The "This week's actions" list (Google Gemini)

After the crawl and analysis are finished, the tool sends the structured **findings** to Google Gemini and asks it to write a short, prioritised action list. Each action has:

| Field | Meaning |
|---|---|
| `finding_id` | Which finding the action addresses (for example `title_issues`) |
| `action` | What to do |
| `why` | Why it matters |
| `effort` | `low`, `medium` or `high` |
| `severity` | `high`, `medium` or `low` |
| `examples` | Example URLs from the finding |

**Inputs:** the findings produced by `seo_analyzer/` (titles, counts, fix hints, example URLs). The model is not given the raw HTML of the site.

**How it is called** (`ai_recommendations/llm_client.py`):

- Gemini REST API through `httpx`, no SDK.
- A system instruction from `ai_recommendations/prompt.py`.
- JSON output requested (`responseMimeType: application/json`).
- Temperature 0.2, so output is stable but not identical between runs.
- 20-second timeout.
- The API key is sent in a request header, never in the URL.
- The model name comes from the `GEMINI_MODEL` environment variable.

## 2. Where AI is deliberately not used

- **Scoring.** Metric scores, the overall score and the grade are calculated by code in `seo_analyzer/`. The same crawl always gives the same score.
- **Findings and severity.** These come from fixed rules and priorities in `seo_analyzer/priorities.py`.
- **Deciding what to crawl.** The crawler follows its own rules, and `robots.txt` is always obeyed.

The model only writes the wording of recommendations. If it is wrong, the scores and findings on the page are still correct.

## 3. Failure handling

The call can fail in several ways. In every case the tool still returns a complete audit, using a **rule-based action list** built from the same findings.

| Situation | What the dashboard shows |
|---|---|
| `GEMINI_API_KEY` missing | `no_api_key` |
| HTTP error from Gemini | `llm_call_failed: HTTP <status> - <message from Google>` |
| Timeout or network error | `llm_call_failed: <error type>` |
| Response not in the expected shape | `llm_call_failed: bad_response (<error type>)` |

`recommendations.source` is `"llm"` when Gemini wrote the list and `"rules"` when the fallback was used, so the origin of the text is always visible. The dashboard states it above the list.

## 4. What was observed

| Date | Observation |
|---|---|
| Dec 2026, first runs | Every audit silently used the fallback. The error shown was only `HTTPStatusError`. After the client was changed to show the status and Google's message, the cause was clear: HTTP 404, "this model is no longer available to new users". The model had been retired. |
| Dec 2026, after the fix | The LLM list appeared on example.com, quotes.toscrape.com and python.org. It correctly ordered actions by severity and referenced the right finding ids. |
| Quality problem 1 | The model often **drops the numeric targets**. The findings say "30-60 characters" and "70-160 characters", but the LLM wrote "appropriate length" and "target length". The rule-based text is more specific. |
| Quality problem 2 | On python.org it described meta descriptions as "missing" when they were actually **too short and duplicated** across 26 pages. It was not given the duplicate-description information because no such finding exists yet (see DECISIONS.md, issue B). |
| Quality problem 3 | The reasons ("why") are generic, for example "improves click-through rates", and do not mention the actual values on the site. |
| Effort labels | The LLM labelled title and description fixes as "high" effort on quotes.toscrape.com but "low" on example.com. This is plausible (20 pages vs 1) but is the model's judgement, not a measured value. |

## 5. Planned improvements

1. **Tighter prompt.** Require the numeric targets from the finding's `fix` text, quote the current value (for example the actual title), and distinguish missing, too short, too long and duplicated.
2. **More facts in the input.** Add duplicate meta descriptions and link-coverage numbers to the findings so the model does not have to guess.
3. **Check the output.** Validate that each action's `finding_id` exists and that no finding is invented, and fall back to rules if not.
4. **Keep both lists.** Consider showing the rule-based fix next to the LLM wording so the precise numbers are never lost.

## 6. AI assistance during development

An AI assistant (Claude) was used while building and debugging this project to review code, locate bugs and draft documentation. Examples from this project:

- Finding that the dashboard's "Raw JSON" section crashed because `append()` returns nothing and cannot be chained.
- Showing that the LLM failure was hidden by an overly generic error message, and proposing the fix that revealed the retired-model 404.
- Proposing URL normalisation so `/` and `/index.html` are one page.
- Drafting and restructuring the documentation files.

All suggested code was run and checked locally before use. The assistant did not have access to the repository files or API keys directly, only to what was pasted into the chat.

## 7. Data and privacy

- Only audit findings (page titles, counts, example URLs of the audited site) are sent to Gemini. No user data is collected by this tool.
- API keys are kept in `.env`, which is git-ignored. If a key is ever shared outside that file, it is revoked and replaced.
- Gemini's usage terms and data handling apply to what is sent. Do not audit sites whose content you are not permitted to share with a third-party API.