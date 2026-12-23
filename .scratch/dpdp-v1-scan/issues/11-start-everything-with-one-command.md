# 11: Start everything with one command

Spec: `../spec.md`

**What to build:** The developer can start the whole system on another machine with one Docker Compose command.

**Blocked by:** 04 Run and follow a scan in the browser; 07 C2: first check using the language model

**Status:** done

- [x] Docker Compose starts Postgres with pgvector, Ollama, the API and the frontend
- [x] Law ingestion and model download are handled or documented as a single step
- [x] A scan started from the browser completes on the composed system
- [x] The README explains setup and how to run the tests

**Tried on 23 December 2026 (Windows, Docker Desktop, no graphics card):**

- First start: 13 minutes with the images already there, most of it for the language model. A restart: 23 seconds, without downloads.
- python.org, started and followed in a browser: complete after 454 seconds. C1, C2, C5 and C6 passed, C3 and C4 went to review. Ollama used about 8 GB of memory.
- The page noticed when the API stopped during a scan, and recovered when it was back.
- An empty database got both laws. The crawler was refused access to the other containers and to the computer itself.
- After the review fixes: with a model name that doesn't exist, everything still started, and a scan of example.com was decided by rule.
- Not tried: another computer, Linux, macOS, or a graphics card.
