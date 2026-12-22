# 02: Real law text in the library

Spec: `../spec.md`

**What to build:** A reader can browse the official DPDP Act and Rules text, with its version and in-force date. Clauses are ingested from the gazette, stored in Postgres and served by the API.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] Ingestion splits the gazette text by section and stores each clause with law, reference and version; running it twice gives the same result
- [x] `GET /api/laws` returns the stored laws and clauses
- [x] The library page reads from the API and shows version and commencement information
- [x] Clause citations for C1-C6 are confirmed against the gazette, and any corrections are recorded in the decisions document
- [x] The scope of s. 5(1)(ii) for C3 (ss. 11-12 or only s. 13) is settled and recorded
- [x] The commencement date is confirmed against the gazette notification
