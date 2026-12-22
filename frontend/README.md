# Anupalan frontend

React + TypeScript + Tailwind CSS v4 (Vite). This is the UI only. Scans are simulated in the browser by `src/lib/api.ts` until the FastAPI backend exists.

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

`src/lib/api.ts` is the only file that needs to change. Keep its exports (`startScan`, `getScan`, `listScans`, `deleteScan`, `subscribe`) and replace the simulation with calls to `/api` (proxied to `localhost:8000` in `vite.config.ts`), for example a POST to start a scan and Server-Sent Events for progress. Types in `src/lib/types.ts` are generated from the backend's Pydantic contract, so never edit them by hand.

Clause texts in `src/lib/laws.ts` are short sample excerpts for the demo. The real texts should come from the RAG store.
