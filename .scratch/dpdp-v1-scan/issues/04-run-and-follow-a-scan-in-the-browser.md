# 04: Run and follow a scan in the browser

Spec: `../spec.md`

**What to build:** A site owner starts a real scan from the home page, watches it live and reads the resulting report. The simulation is gone.

**Blocked by:** 01 Generated types and "needs human review"; 03 First real scan: C1 through the API; 05 Safe, polite crawling

**Status:** done

- [x] `GET /api/scans/{id}/events` sends the full scan on connect and after each change, and closes when it ends
- [x] Reloading the progress page keeps the scan
- [x] Loading, missing-scan and failed states are shown
- [x] DPDP is one choice; other laws show "coming soon" and can't be selected
- [x] Areas not checked in v1 show as skipped, and the page limit reads 10
- [x] The scan list keeps IDs in the browser, and removing one affects only that list
- [x] The simulation code is deleted
