# Anupalan

Scans a public website for potential gaps against India's Digital Personal Data Protection Act 2023 and Rules 2025, and cites the clause for each one. Everything runs on your own computer, including the language model. Reports are not legal advice.

## Start it

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, about 20 GB of free disk space and at least 10 GB of memory for Docker. The website, its data and the models stay on this computer, and only this computer can open the address below.

```bash
docker compose up -d --wait
```

Then open http://localhost:8080. The first start downloads about 7 GB, so it can take a long time. Follow the language model's download with `docker compose logs -f language-model`. Later starts take about half a minute and need no downloads.

| To | Run |
|---|---|
| stop | `docker compose down` (scans and models are kept) |
| get a newer version of the code running | `docker compose up -d --wait --build` |
| delete everything, scans included | `docker compose down --volumes` |

Settings, as environment variables: `ANUPALAN_PORT` for another address than 8080, `ANUPALAN_DB_PORT` if something else uses port 5432, and `ANUPALAN_JUDGE_MODEL` for another [Ollama model](https://ollama.com/library).

A scan takes several minutes without a graphics card, because the language model reads the site's privacy notice. Keep the computer awake until it ends.

On Windows, Docker can hold on to memory after large downloads. Restarting Docker Desktop gives it back.

## Develop

Run the backend and frontend outside Docker, with only the database inside: see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

To run the tests, with the backend set up as described there:

```bash
docker compose up -d --wait db
cd backend && uv run pytest -n 4
cd ../frontend && npm run build && npm run check:types
```

The tests use a scripted stand-in for the language model, so they need no Ollama. They do need the browser and the search model from the backend setup.

## Read more

- [info.md](info.md): what the project is for
- [docs/decisions.md](docs/decisions.md): the checks, their legal basis and the design decisions
