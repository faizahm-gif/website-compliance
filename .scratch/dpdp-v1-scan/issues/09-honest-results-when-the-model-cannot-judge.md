# 09: Honest results when the model can't judge

Spec: `../spec.md`

**What to build:** A site owner still gets a useful, honest report when the policy isn't in English or the language model fails.

**Blocked by:** 07 C2: first check using the language model

**Status:** done

- [x] A non-English policy makes language-model checks not assessed (`language`), while rule checks still run
- [x] If the model is unavailable or returns invalid output, its checks are not assessed (`unclear`) and the privacy agent is marked failed with a note
- [x] Rule results are still reported and the scan completes

**Tried in the app (23 December 2026):** python.org, with nothing answering at the Ollama address. The scan completed in 59 seconds. C1 and C6 passed by rule, C2 to C5 went to review, and the report said that the language model had stopped working.
