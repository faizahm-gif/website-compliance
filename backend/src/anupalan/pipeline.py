"""Runs one scan: crawl, check, report. Saves the scan after every step."""

import asyncio
import logging
import secrets
from collections.abc import Sized
from itertools import chain, repeat

from anupalan.checks import CHECKS, own_notices
from anupalan.contract import (
    AgentId,
    AgentRun,
    AgentStatus,
    Clause,
    Finding,
    LawId,
    LogLine,
    NotAssessedReason,
    PassedCheck,
    Scan,
    ScanStatus,
)
from anupalan.crawler import Visit, crawl
from anupalan.judge import Judge, ModelUnavailable
from anupalan.policy import Policy
from anupalan.scans import ScanStore, mark_failed, now_ms
from anupalan.settings import Settings

logger = logging.getLogger(__name__)

NOT_IN_V1 = {AgentId.cookies, AgentId.accessibility, AgentId.ecommerce}


def new_scan(url: str, law_ids: list[LawId]) -> Scan:
    return Scan(
        id=secrets.token_urlsafe(12),
        url=url,
        law_ids=law_ids,
        started_at=now_ms(),
        status=ScanStatus.running,
        agents=[
            AgentRun(agent=agent, status=AgentStatus.skipped, note="Not checked in this version")
            if agent in NOT_IN_V1
            else AgentRun(agent=agent, status=AgentStatus.queued)
            for agent in AgentId
        ],
        log=[],
        pages_visited=[],
        findings=[],
        passed=[],
        not_assessed=[],
    )


def _count(items: Sized, noun: str) -> str:
    return f"{len(items)} {noun}{'' if len(items) == 1 else 's'}"


class ScanRun:
    def __init__(self, scan: Scan, store: ScanStore, settings: Settings, judge: Judge, clauses: dict[str, Clause]):
        self.scan = scan
        self._store = store
        self._settings = settings
        self._judge = judge
        self._clauses = clauses

    async def run(self, slots: asyncio.Semaphore) -> None:
        try:
            if slots.locked():
                await self._agent(AgentId.crawler, AgentStatus.queued, "Waiting for another scan to finish")
            async with slots:
                await self._run()
        except Exception:
            logger.exception("Scan %s failed", self.scan.id)
            mark_failed(self.scan, "The scan stopped because of an error in the checker")
            await self._save_failure()

    async def _save_failure(self) -> None:
        """The database may be what failed, so keep trying. Otherwise the scan would look unfinished until a restart."""
        for delay in chain((1, 5), repeat(30)):
            try:
                return await self._save()
            except Exception:
                logger.warning("Could not save the failure of scan %s", self.scan.id)
                await asyncio.sleep(delay)

    async def _run(self) -> None:
        await self._agent(AgentId.crawler, AgentStatus.running)
        site = await crawl(self.scan.url, self._settings, self._on_visit)
        await asyncio.to_thread(self._store.save_evidence, self.scan.id, site)
        counts = (_count(site.pages, "page"), _count(site.cookies, "cookie"), _count(site.requests, "request"))
        await self._agent(AgentId.crawler, AgentStatus.done, ", ".join(counts))

        await self._agent(AgentId.privacy, AgentStatus.running)
        policy = Policy(self.scan.id, own_notices(site), self._judge, self._clauses, self._store.pool)
        if policy.is_found and policy.is_readable:
            await self._agent(AgentId.privacy, AgentStatus.running, "Reading the privacy notice. This can take a few minutes")
        model_failed = False
        for check in CHECKS:
            try:
                outcome = await check.run(check, site, policy)
            except ModelUnavailable as error:
                logger.warning("Scan %s, check %s: %s", self.scan.id, check.id, error)
                model_failed = True
                outcome = check.not_assessed(NotAssessedReason.unclear)
            title = check.title
            if isinstance(outcome, Finding):
                self.scan.findings.append(outcome)
                result = "potential issue"
            elif isinstance(outcome, PassedCheck):
                self.scan.passed.append(outcome)
                title = outcome.title  # It may say that there was nothing to check.
                result = "passed"
            else:
                self.scan.not_assessed.append(outcome)
                result = "needs human review"
            await self._log(AgentId.privacy, f"{title}: {result}")
        note = _count(self.scan.findings, "potential issue")
        if self.scan.not_assessed:
            note += f", {len(self.scan.not_assessed)} to review"
        if model_failed:
            await self._agent(AgentId.privacy, AgentStatus.failed, f"The language model could not be used for every check. {note}")
        else:
            await self._agent(AgentId.privacy, AgentStatus.done, note)

        self.scan.status = ScanStatus.complete
        self.scan.finished_at = now_ms()
        await self._agent(AgentId.report, AgentStatus.done, "Report ready")

    async def _on_visit(self, visit: Visit) -> None:
        if visit.opened:
            self.scan.pages_visited.append(visit.label)
            await self._log(AgentId.crawler, f"Visited {visit.label}")
        elif visit.disallowed:
            await self._log(AgentId.crawler, f"Skipped {visit.label}, which robots.txt does not allow")
        else:
            error = f" (error {visit.status})" if visit.status else ""
            await self._log(AgentId.crawler, f"Could not open {visit.label}{error}")

    async def _agent(self, agent: AgentId, status: AgentStatus, note: str | None = None) -> None:
        run = next(r for r in self.scan.agents if r.agent == agent)
        run.status, run.note = status, note
        await self._save()

    async def _log(self, agent: AgentId, text: str) -> None:
        self.scan.log.append(LogLine(at=now_ms(), agent=agent, text=text))
        await self._save()

    async def _save(self) -> None:
        await asyncio.to_thread(self._store.save, self.scan)
