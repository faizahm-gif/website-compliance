# 06: C6: consent in forms

Spec: `../spec.md`

**What to build:** The report flags forms collecting personal data that use pre-ticked or bundled consent.

**Blocked by:** 03 First real scan: C1 through the API

**Status:** ready-for-agent

- [ ] Pre-ticked consent becomes a high-severity finding with element evidence and the confirmed clause
- [ ] Bundled consent becomes a finding
- [ ] Clean forms pass
- [ ] When no personal-data form is found, the check passes with a title that says so
- [ ] No form is ever submitted, as shown by the fixture site's request log
