# 07: C2: first check using the language model

Spec: `../spec.md`

**What to build:** The report says whether the privacy notice lists the personal data collected and the purpose, quoting the policy.

**Blocked by:** 03 First real scan: C1 through the API

**Status:** done

- [x] The policy is chunked and embedded locally, and the top chunks go to `judge()` with the exact clause text
- [x] `judge()` has an Ollama backend with schema-constrained output and a scripted fake for tests
- [x] `present` passes; `absent` and `partial` become findings; `unclear` is not assessed
- [x] `present` and `partial` need a quote, and any quote not found word for word in the crawled text makes the verdict `unclear`
- [x] With no notice found, the check is not assessed (`unreachable`)
- [x] Policy text is treated as untrusted data
- [x] The check has been run once against a real local model, and the outcome is noted here

**Run against `qwen3:4b` (22 December 2026, laptop processor, no graphics card):**

- Ten short made-up notices: nine as expected. A notice that only says "to improve our services and for other business purposes" became a finding, where review was expected. 20 to 40 seconds each.
- python.org's saved notices (31,000 characters): passed in 49 seconds. For the data collected, the model quoted "Information that you provide to us directly", which names no kind of data. The quote check shows that a quote is real, not that it proves the point. Measure this in ticket 12.
- In these results `partial` is a missing part. A single part the model itself calls `partial` goes to review (D20).
