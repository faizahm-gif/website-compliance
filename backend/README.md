# Anupalan backend

FastAPI, with the law texts in Postgres. To run the whole system in Docker instead, see the README in the repo root. For development, start only the database, from the repo root:

```bash
docker compose up -d --wait db
```

Then, in `backend/`:

```bash
uv run playwright install chromium --only-shell                      # the crawler's browser
uv run python -m anupalan.embeddings                                 # download the search model (0.5 GB)
ollama pull qwen3:4b                                                 # the language model (2.5 GB)
uv run python -m anupalan.laws                                       # load the DPDP Act and Rules
uv run uvicorn --factory anupalan.api:create_app --port 8000 --timeout-graceful-shutdown 3
uv run pytest -n 4                                                   # uses its own databases; set ANUPALAN_TEST_RUN=a, b… for runs at the same time
```

Set `ANUPALAN_DATABASE_URL` to use another Postgres server. The tests drop and recreate databases on it whose names start with `anupalan_test`. Set `ANUPALAN_OLLAMA_URL` to use another Ollama server, and `ANUPALAN_JUDGE_MODEL` for another model.

To start a scan, `POST /api/scans` with `{"url": "https://example.com", "lawIds": ["dpdp-act-2023", "dpdp-rules-2025"]}`, then read `/api/scans/{id}`, or follow `/api/scans/{id}/events` for Server-Sent Events with the whole scan after each change.

The crawler calls itself `AnupalanBot/0.1`, follows robots.txt, waits at least a second between pages and opens at most 10. All its traffic goes through a small proxy inside the backend that refuses private networks (`proxy.py`). At most two scans run at once; others wait.

The gazette PDFs in `src/anupalan/gazette/` come from meity.gov.in; each law's `source_url` in `laws.py` gives the address.

## Evaluation

To measure the checks on real sites, a person labels saved copies of them:

```bash
uv run python -m anupalan.evaluation save   # crawl the sites in evaluation/sites.txt that have no snapshot yet
uv run python -m anupalan.evaluation sheet  # write evaluation/label.html, to open in a browser
```

Snapshots and labels stay out of git, because they hold other sites' text and judgements about them. So another computer needs its own, and live sites change.
