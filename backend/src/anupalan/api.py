"""The HTTP API. Run it with `uvicorn --factory anupalan.api:create_app`."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from psycopg_pool import ConnectionPool

from anupalan.addresses import invalid_reason, is_private
from anupalan.checks import CHECKS
from anupalan.contract import Law, LawId, Scan, ScanCreated, ScanRequest, ScanStatus
from anupalan.db import create_schema, database_url
from anupalan.judge import Judge, OllamaJudge
from anupalan.laws import stored_laws
from anupalan.pipeline import ScanRun, new_scan
from anupalan.scans import ScanStore
from anupalan.settings import Settings

PROGRESS_INTERVAL_SECONDS = 0.3

V1_LAWS = {LawId.dpdp_act_2023, LawId.dpdp_rules_2025}


def create_app(url: str | None = None, settings: Settings = Settings(), judge: Judge | None = None) -> FastAPI:
    judge = judge or OllamaJudge(settings)
    pool = ConnectionPool(url or database_url(), open=False)
    store = ScanStore(pool)
    running: set[asyncio.Task[None]] = set()
    slots = asyncio.Semaphore(settings.max_running_scans)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        with pool:
            pool.wait(timeout=10)
            with pool.connection() as conn:
                create_schema(conn)
            store.fail_interrupted()
            yield
            for task in running:
                task.cancel()
            await asyncio.gather(*running, return_exceptions=True)

    app = FastAPI(title="Anupalan", lifespan=lifespan)

    def laws() -> list[Law]:
        with pool.connection() as conn:
            return stored_laws(conn)

    @app.get("/api/laws", response_model_exclude_none=True)
    def get_laws() -> list[Law]:
        return laws()

    @app.post("/api/scans", status_code=202)
    async def start_scan(request: ScanRequest) -> ScanCreated:
        if set(request.law_ids) != V1_LAWS:
            raise HTTPException(422, "This version checks the DPDP Act 2023 together with the DPDP Rules 2025.")
        if reason := invalid_reason(request.url):
            raise HTTPException(422, reason)
        if await asyncio.to_thread(is_private, request.url, settings):
            raise HTTPException(422, "Only sites on the public internet can be scanned.")
        clauses = {clause.id: clause for law in await asyncio.to_thread(laws) for clause in law.clauses}
        if not clauses.keys() >= {clause_id for check in CHECKS for clause_id in check.clause_ids}:
            raise HTTPException(503, "The law texts are not loaded. Run `python -m anupalan.laws`.")

        scan = new_scan(request.url, request.law_ids)
        await asyncio.to_thread(store.save, scan)
        task = asyncio.create_task(ScanRun(scan, store, settings, judge, clauses).run(slots))
        running.add(task)
        task.add_done_callback(running.discard)
        return ScanCreated(id=scan.id)

    @app.get("/api/scans/{scan_id}", response_model_exclude_none=True)
    def get_scan(scan_id: str) -> Scan:
        if scan := store.get(scan_id):
            return scan
        raise HTTPException(404, "There is no scan with this ID.")

    @app.get("/api/scans/{scan_id}/events")
    async def follow_scan(scan_id: str) -> StreamingResponse:
        """Server-Sent Events: the whole scan now and after each change, until it ends."""
        scan = await asyncio.to_thread(get_scan, scan_id)

        async def events() -> AsyncIterator[str]:
            sent, current = None, scan
            while True:
                document = current.model_dump_json(by_alias=True, exclude_none=True)
                if document != sent:
                    yield f"data: {document}\n\n"
                    sent = document
                if current.status != ScanStatus.running:
                    return
                await asyncio.sleep(PROGRESS_INTERVAL_SECONDS)
                current = await asyncio.to_thread(get_scan, scan_id)

        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    return app
