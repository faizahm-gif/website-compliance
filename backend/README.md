# Anupalan backend

FastAPI, with the law texts in Postgres. From the repo root, start the database:

```bash
docker compose up -d --wait
```

Then, in `backend/`:

```bash
uv run python -m anupalan.laws                                       # load the DPDP Act and Rules
uv run uvicorn --factory anupalan.api:create_app --port 8000         # http://127.0.0.1:8000/api/laws
uv run pytest                                                        # uses its own database, anupalan_test
```

Set `ANUPALAN_DATABASE_URL` to use another Postgres server. The tests drop and recreate `anupalan_test` on it.

The gazette PDFs in `src/anupalan/gazette/` come from meity.gov.in; each law's `source_url` in `laws.py` gives the address.
