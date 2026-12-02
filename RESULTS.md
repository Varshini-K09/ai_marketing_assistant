# Results

This document summarises what the tool produced when run against real websites, how it performed, and what was learned. Replace every `TODO` with your actual numbers after running the audits. Do not leave placeholder values in the final version.

---

## 1. Test setup

| Item | Value |
|---|---|
| Date of runs | TODO |
| Python / Django version | TODO |
| Pages crawled per site (cap) | TODO |
| AI model used | TODO |
| Sites audited | TODO |

---

## 2. Audit summary

| Site | Pages crawled | Issues found | SEO score | Run time |
|---|---|---|---|---|
| TODO (site 1) | TODO | TODO | TODO / 100 | TODO s |
| TODO (site 2) | TODO | TODO | TODO / 100 | TODO s |
| TODO (site 3) | TODO | TODO | TODO / 100 | TODO s |

---

## 3. Most common issues

Fill this in from your actual runs, most frequent first.

| Issue | Sites affected | Severity |
|---|---|---|
| Missing or duplicate meta descriptions | TODO | Medium |
| Missing image alt text | TODO | Medium |
| Titles too long or too short | TODO | Low |
| Broken internal links | TODO | High |
| Missing canonical tags | TODO | Medium |

---

## 4. Sample output

Paste one real example here, including the score breakdown and a few of the generated recommendations.

```
Site:   TODO
Score:  TODO / 100

Top findings:
  - TODO
  - TODO

Recommendations:
  1. TODO
  2. TODO
```

---

## 5. What worked well

- The crawler, analyzer, and scorer run independently, so each could be checked on its own.
- Scores were consistent across repeated runs of the same site.
- Recommendations were tied to specific findings rather than generic advice.

Edit these points to reflect what you actually observed.

---

## 6. Limitations observed

- JavaScript-rendered pages are analysed from their initial HTML only, so some content is missed.
- Large sites are sampled rather than fully crawled because of the page cap.
- Recommendation quality varies, and some suggestions were generic.

---

## 7. Testing

| Check | Result |
|---|---|
| Unit tests (`tests/`) | TODO passed / TODO total |
| Run with | `python manage.py test` |
| Not covered | Full end-to-end crawls of live sites |

---

## 8. Next steps

1. Add optional JavaScript rendering
2. Include page-speed metrics
3. Store score history so improvements can be tracked over time
4. Add report export (PDF or CSV)