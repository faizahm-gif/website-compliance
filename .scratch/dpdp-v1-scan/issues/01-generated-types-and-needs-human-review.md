# 01: Generated types and "needs human review"

Spec: `../spec.md`

**What to build:** The frontend uses types generated from the backend contract, and a reader of a report sees undecided checks listed under "needs human review" with a reason. Scans are still simulated.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] One frontend command regenerates the types from the contract
- [x] The hand-written types are gone and the frontend typechecks and builds
- [x] The report lists not-assessed checks with a plain-language reason, separate from findings
- [x] The JSON export includes not-assessed checks
- [x] The sample report shows at least one not-assessed check
