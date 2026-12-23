# Anupalan frontend

React + TypeScript + Tailwind CSS v4 (Vite). Scans and law texts come from the backend, so start that first (see `backend/README.md`).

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
| `/` | New scan: enter a URL |
| `/scans/:id` | Live progress of the crawler and checker agents |
| `/scans/:id/report` | Findings with evidence, clause citations and fixes; JSON export, print |
| `/scans/sample/report` | Sample report for a fictional shop |
| `/scans` | Scans started in this browser |
| `/laws`, `/laws/:lawId` | Stored law texts with version dates |

## Themes

The button in the bottom right corner switches between light and dark. The site follows the device setting until someone uses it, then remembers the choice in the browser. Both palettes are in `src/index.css`. Printed reports always use the light one.

## Data

`src/lib/api.ts` calls the backend through `/api`, which `vite.config.ts` proxies to port 8000 in development, and `nginx.conf` to the backend's container in Docker. Progress arrives as Server-Sent Events carrying the whole scan. The browser stores only the IDs of scans started in it. The sample report is the one scan that doesn't come from the backend (`src/lib/sample.ts`).

Types in `src/lib/types.ts` are generated from the backend's Pydantic contract, so never edit them by hand.
