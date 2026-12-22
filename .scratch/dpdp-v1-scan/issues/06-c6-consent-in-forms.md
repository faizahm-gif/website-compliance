# 06: C6: consent in forms

Spec: `../spec.md`

**What to build:** The report flags forms collecting personal data that use pre-ticked or bundled consent.

**Blocked by:** 03 First real scan: C1 through the API

**Status:** done

- [x] Pre-ticked consent becomes a high-severity finding with element evidence and the confirmed clause
- [x] Bundled consent becomes a finding
- [x] Clean forms pass
- [x] When no personal-data form is found, the check passes with a title that says so
- [x] No form is ever submitted, as shown by the fixture site's request log
