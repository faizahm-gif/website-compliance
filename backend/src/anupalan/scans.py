"""Scans as stored in Postgres: one JSON document per scan, in the shape of the contract."""

import time
from dataclasses import asdict

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from anupalan.contract import AgentStatus, LogLine, Scan, ScanStatus
from anupalan.crawler import Crawl


def now_ms() -> int:
    return int(time.time() * 1000)


class ScanStore:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    def save(self, scan: Scan) -> None:
        document = scan.model_dump_json(by_alias=True, exclude_none=True)
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO scans (id, status, document) VALUES (%s, %s, %s) "
                "ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status, document = EXCLUDED.document",
                (scan.id, scan.status, document),
            )

    def get(self, scan_id: str) -> Scan | None:
        with self._pool.connection() as conn:
            row = conn.execute("SELECT document FROM scans WHERE id = %s", (scan_id,)).fetchone()
        return Scan.model_validate(row[0]) if row else None

    def save_evidence(self, scan_id: str, crawl: Crawl) -> None:
        with self._pool.connection() as conn:
            conn.execute("UPDATE scans SET evidence = %s WHERE id = %s", (Jsonb(_storable(asdict(crawl))), scan_id))

    def fail_interrupted(self) -> None:
        """Mark scans that were running when the server stopped as failed."""
        with self._pool.connection() as conn:
            rows = conn.execute("SELECT document FROM scans WHERE status = %s", (ScanStatus.running,)).fetchall()
        for (document,) in rows:
            scan = Scan.model_validate(document)
            mark_failed(scan, "The scan was interrupted because the server restarted")
            self.save(scan)


def _storable(value):
    """Postgres JSON can't hold the NUL character, which web pages may contain."""
    if isinstance(value, str):
        return value.replace("\0", "")
    if isinstance(value, dict):
        return {key: _storable(item) for key, item in value.items()}
    return [_storable(item) for item in value] if isinstance(value, list) else value


def mark_failed(scan: Scan, why: str) -> None:
    scan.status = ScanStatus.failed
    scan.finished_at = now_ms()
    for run in scan.agents:
        if run.status == AgentStatus.running:
            run.status = AgentStatus.failed
        elif run.status == AgentStatus.queued:
            run.status = AgentStatus.skipped
    scan.log.append(LogLine(at=scan.finished_at, agent="orchestrator", text=why))
