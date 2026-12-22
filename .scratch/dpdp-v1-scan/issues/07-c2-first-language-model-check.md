# 07: C2: first check using the language model

Spec: `../spec.md`

**What to build:** The report says whether the privacy notice lists the personal data collected and the purpose, quoting the policy.

**Blocked by:** 03 First real scan: C1 through the API

**Status:** ready-for-agent

- [ ] The policy is chunked and embedded locally, and the top chunks go to `judge()` with the exact clause text
- [ ] `judge()` has an Ollama backend with schema-constrained output and a scripted fake for tests
- [ ] `present` passes; `absent` and `partial` become findings; `unclear` is not assessed
- [ ] `present` and `partial` need a quote, and any quote not found word for word in the crawled text makes the verdict `unclear`
- [ ] With no notice found, the check is not assessed (`unreachable`)
- [ ] Policy text is treated as untrusted data
- [ ] The check has been run once against a real local model, and the outcome is noted here
