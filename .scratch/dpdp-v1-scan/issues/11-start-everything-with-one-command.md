# 11: Start everything with one command

Spec: `../spec.md`

**What to build:** The developer can start the whole system on another machine with one Docker Compose command.

**Blocked by:** 04 Run and follow a scan in the browser; 07 C2: first check using the language model

**Status:** ready-for-agent

- [ ] Docker Compose starts Postgres with pgvector, Ollama, the API and the frontend
- [ ] Law ingestion and model download are handled or documented as a single step
- [ ] A scan started from the browser completes on the composed system
- [ ] The README explains setup and how to run the tests
