# Anupalan

Scans a public website for potential gaps against India's Digital Personal Data Protection Act 2023 and Rules 2025, and cites the clause for each one. Everything runs on your own computer, including the language model. Reports are not legal advice.

## Start it

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, about 20 GB of free disk space and at least 10 GB of memory for Docker. Scans and models are stored on this computer, and only this computer can open the address below.

```bash
docker compose up -d --wait
```

Then open http://localhost:8080. The first start downloads about 7 GB, so it can take a long time. Follow the language model's download with `docker compose logs -f language-model-download`. Later starts take about half a minute and need no downloads.

| To | Run |
|---|---|
| try again after a failed or interrupted start | `docker compose up -d --wait` |
| stop | `docker compose down` (scans and models are kept) |
| get a newer version of the code running | `docker compose up -d --wait --build` |
| delete everything, scans included | `docker compose down --volumes --rmi all` |

If port 8080 or 5432 is already in use, or to try another [Ollama model](https://ollama.com/library), put the settings to change in a file named `.env` in this folder, then start again:

```
ANUPALAN_PORT=8081
ANUPALAN_DB_PORT=5433
ANUPALAN_JUDGE_MODEL=qwen3:4b
```

If the language model can't be downloaded, the site still starts. Its reports then say which checks the model failed on.

A scan takes several minutes without a graphics card, because the language model reads the site's privacy notice. Keep the computer awake until it ends.

On Windows, Docker can hold on to memory after large downloads. Restarting Docker Desktop gives it back.

## Develop

Run the backend and frontend outside Docker, with only the database inside: see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

To run the tests, first follow the setup in both, then:

```bash
docker compose up -d --wait db

cd backend
uv run pytest -n 4

cd ../frontend
npm run build
npm run check:types
```

If you changed `ANUPALAN_DB_PORT`, the backend and its tests also need `ANUPALAN_DATABASE_URL`, for example `postgresql://anupalan:anupalan@127.0.0.1:5433/anupalan`.

The tests use a scripted stand-in for the language model, so they need no Ollama. They do need the browser and the search model from the backend setup.

## Read more

- [info.md](info.md): what the project is for
- [docs/decisions.md](docs/decisions.md): the checks, their legal basis and the design decisions
