# Anupalan frontend

React + TypeScript + Tailwind CSS v4 (Vite). Scans are still simulated in the browser by `src/lib/api.ts`. The laws pages read from the backend, so start that first (see `backend/README.md`).

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # typecheck + production build
npm run gen:types  # regenerate src/lib/types.ts from the backend contract (needs uv)
npm run check:types  # fail if src/lib/types.ts is out of date
```

## Pages

| Route | Page |
|---|---|
| `/` | New scan: enter a URL, choose laws |
| `/scans/:id` | Live progress of the crawler and checker agents |
| `/scans/:id/report` | Findings with evidence, clause citations and fixes; JSON export, print |
| `/scans/sample/report` | Sample report for a fictional shop |
| `/scans` | Scans saved in this browser |
| `/laws`, `/laws/:lawId` | Stored law texts with version dates |

## Connecting the backend

`fetchLaws` in `src/lib/api.ts` already uses the backend. For scans, keep its other exports (`startScan`, `getScan`, `listScans`, `deleteScan`, `subscribe`) and replace the simulation with calls to `/api` (proxied to `localhost:8000` in `vite.config.ts`), for example a POST to start a scan and Server-Sent Events for progress. Types in `src/lib/types.ts` are generated from the backend's Pydantic contract, so never edit them by hand.

Clause texts in `src/lib/laws.ts` are short sample excerpts, used only by the simulated scans and the sample report. The laws pages show the stored gazette text from `GET /api/laws`.
