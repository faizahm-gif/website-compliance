# 12: Evaluation and model choice

Spec: `../spec.md`

**What to build:** The developer has honest precision and recall figures from real sites and chooses the model from them. A person must label the sites.

**Blocked by:** 05 Safe, polite crawling; 06 C6: consent in forms; 08 C3, C4 and C5; 09 Honest results when the model can't judge

**Status:** ready-for-human

- [ ] About 20 real Indian sites are saved as snapshots and labelled by hand for C1-C6
- [ ] One command scores the snapshots and reports precision and recall per check and overall
- [ ] Retrieval misses are reported separately from judge mistakes
- [ ] `qwen3:4b` and `qwen3:8b` are compared, and the choice is recorded in the decisions document
- [ ] Precision on reported findings is at least 0.9, or the shortfall is documented

**To measure, from tickets 07 and 08:** passes whose quote is real but doesn't support them (python.org's C2 quoted "No personal information is collected"), how often clear notices go to review, and the time for a long policy.

**Adverts as notices:** on python.org the crawler followed two adverts, probably because their text mentions privacy, and robots.txt refused both. An unopened "notice" keeps checks from reporting anything, so count how often this happens.
