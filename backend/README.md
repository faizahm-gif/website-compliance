# Anupalan backend

FastAPI, with the law texts in Postgres. From the repo root, start the database:

```bash
docker compose up -d --wait
```

Then, in `backend/`:

```bash
uv run playwright install chromium --only-shell                      # the crawler's browser
uv run python -m anupalan.laws                                       # load the DPDP Act and Rules
uv run uvicorn --factory anupalan.api:create_app --port 8000         # http://127.0.0.1:8000/api/laws
uv run pytest -n 4                                                   # uses its own databases
```

Set `ANUPALAN_DATABASE_URL` to use another Postgres server. The tests drop and recreate databases on it whose names start with `anupalan_test`.

To start a scan, `POST /api/scans` with `{"url": "https://example.com", "lawIds": ["dpdp-act-2023", "dpdp-rules-2025"]}`, then read `/api/scans/{id}`. The crawler does not honour robots.txt or pause between pages yet (ticket 05), so only scan sites you may.

The gazette PDFs in `src/anupalan/gazette/` come from meity.gov.in; each law's `source_url` in `laws.py` gives the address.
