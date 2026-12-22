# 03: First real scan: C1 through the API

Spec: `../spec.md`

**What to build:** Starting a scan through the API crawls a site, checks whether a privacy notice can be reached from the home page and returns a stored, cited report.

**Blocked by:** 02 Real law text in the library

**Status:** ready-for-agent

- [ ] `POST /api/scans` validates its input, returns an ID at once and runs the scan in the background; unsupported laws are rejected
- [ ] `GET /api/scans/{id}` returns the scan, or 404
- [ ] Empty optional fields are left out of responses (`exclude_none`), as the generated types expect
- [ ] Pages are rendered with JavaScript before they are read, and pages are found through footer links
- [ ] C1 passes on a compliant fixture site and becomes a high-severity finding, with absence evidence and a stored clause, on a site without a notice
- [ ] A scan running when the server restarts is marked failed
- [ ] Tests run through the HTTP API against locally served fixture sites and real Postgres
- [ ] Local addresses are reachable only through an explicit test setting
