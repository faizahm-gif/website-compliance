# 09: Honest results when the model can't judge

Spec: `../spec.md`

**What to build:** A site owner still gets a useful, honest report when the policy isn't in English or the language model fails.

**Blocked by:** 07 C2: first check using the language model

**Status:** ready-for-agent

- [ ] A non-English policy makes language-model checks not assessed (`language`), while rule checks still run
- [ ] If the model is unavailable or returns invalid output, its checks are not assessed (`unclear`) and the privacy agent is marked failed with a note
- [ ] Rule results are still reported and the scan completes
