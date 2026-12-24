"""Measures the checks on real sites that a person has labelled. Not part of the tests.

`python -m anupalan.evaluation save` crawls the sites in `evaluation/sites.txt` and keeps what the crawler saw.
`python -m anupalan.evaluation sheet` turns those snapshots into `evaluation/label.html`, where a person answers
the questions below. The page leaves out what the scanner decided, so that it can't sway the answers.
`python -m anupalan.evaluation run` runs the checks on the snapshots with the real language model, which takes hours.
Results are kept per model, and finished sites are skipped.
`python -m anupalan.evaluation score [labels file]` compares those results with the labels.
"""

import asyncio
import json
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlsplit

from psycopg_pool import ConnectionPool
from pydantic import TypeAdapter

from anupalan.checks import CHECKS, ContactSearch, NoticePart, NoticeReading, own_notices
from anupalan.contract import AbsenceEvidence, Clause, Finding, LawId, NotAssessedReason, PassedCheck, TextEvidence
from anupalan.crawler import Crawl, Purpose, Visit, crawl
from anupalan.db import create_schema, database_url
from anupalan.judge import Judge, Judgement, ModelUnavailable, OllamaJudge
from anupalan.laws import stored_laws
from anupalan.pipeline import new_scan
from anupalan.policy import Policy
from anupalan.quotes import PLAIN, one_line
from anupalan.scans import ScanStore, now_ms
from anupalan.settings import Settings

FOLDER = Path(__file__).parents[3] / "evaluation"
SNAPSHOTS = FOLDER / "snapshots"
CRAWLS_AT_ONCE = 3


@dataclass(frozen=True)
class Snapshot:
    url: str
    kind: str
    saved_at: int
    """Unix time in milliseconds."""
    crawl: Crawl


SNAPSHOT = TypeAdapter(Snapshot)

# "Yes" always means that the site does what the law asks. C2 and C3 have two parts, as the judge is asked them.
QUESTIONS = [
    {"id": "c1", "text": "Can a visitor reach a privacy notice from the home page?", "quote": False},
    {"id": "c2-data", "text": "Does the notice name at least one specific kind of personal data it collects?", "quote": True},
    {"id": "c2-use", "text": "Does the notice name at least one specific use of that data?", "quote": True},
    {"id": "c3-withdraw", "text": "Does the notice say how to withdraw consent?", "quote": True},
    {"id": "c3-rights", "text": "Does the notice say how to ask to see, correct or erase personal data?", "quote": True},
    {"id": "c4", "text": "Does the notice tell people they can complain to the Data Protection Board of India?", "quote": True},
    {"id": "c5", "text": "Is there a contact for questions about personal data, in the notice or on another page?", "quote": True},
    {
        "id": "c6",
        "text": "Are the forms free of consent that is ticked in advance, and of one agreement that covers both the "
        "terms and marketing? Answer yes if no form asks for personal data.",
        "quote": False,
    },
]  # fmt: skip


def listed_sites() -> list[tuple[str, str]]:
    lines = (FOLDER / "sites.txt").read_text(encoding="utf-8").splitlines()
    return [tuple(line.split(maxsplit=1)) for line in lines if line.strip() and not line.startswith("#")]


def snapshot_path(url: str) -> Path:
    return SNAPSHOTS / f"{urlsplit(url).netloc.removeprefix('www.')}.json"


async def _save(url: str, kind: str, slots: asyncio.Semaphore) -> None:
    async def ignore(_: Visit) -> None:
        pass

    async with slots:
        try:
            site = await crawl(url, Settings(), ignore)
        except Exception as error:  # One site must not stop the others.
            print(f"{url}: failed, {error!r}", flush=True)
            return
    snapshot_path(url).write_bytes(SNAPSHOT.dump_json(Snapshot(url, kind, now_ms(), site)))
    notices = sum(v.purpose == Purpose.notice for v in site.pages)
    print(f"{url}: {len(site.pages)} of {len(site.visits)} pages opened, {notices} linked as notices", flush=True)


async def save() -> None:
    """Save every listed site that has no snapshot yet. Delete a snapshot to have it taken again."""
    SNAPSHOTS.mkdir(exist_ok=True)
    slots = asyncio.Semaphore(CRAWLS_AT_ONCE)
    missing = [(url, kind) for url, kind in listed_sites() if not snapshot_path(url).exists()]
    await asyncio.gather(*(_save(url, kind, slots) for url, kind in missing))


def _shown(visit: Visit) -> dict:
    content = visit.content
    return {
        "label": visit.label,
        "url": visit.final_url,
        "purpose": visit.purpose,
        "state": "opened" if visit.opened else "not allowed by robots.txt" if visit.disallowed else f"not opened ({visit.status})",
        "text": content.text,
        "collapsed": content.hides_personal_data_text,
        "embeddedForm": content.has_embedded_form,
        "privacyLinks": [f"{link.text} → {link.url}" for link in content.links if link.is_notice],
        "forms": [
            {
                "text": form.text,
                "fields": [f"{f.label.strip() or f.name.strip()} ({f.type})" for f in form.fields if f.shown],
                "choices": [
                    {"text": c.text, "group": c.group, "ticked": c.ticked, "shown": c.shown, "kind": c.kind} for c in form.choices
                ],
            }
            for form in content.forms
        ],
    }


def sheet() -> None:
    order = [Purpose.home, Purpose.notice, Purpose.policies, Purpose.form, Purpose.footer]
    sites = []
    for url, kind in listed_sites():
        if not snapshot_path(url).exists():
            continue
        snapshot = SNAPSHOT.validate_json(snapshot_path(url).read_bytes())
        visits = sorted(snapshot.crawl.visits, key=lambda v: order.index(v.purpose))
        sites.append({"url": url, "kind": kind, "savedAt": snapshot.saved_at, "pages": [_shown(v) for v in visits],
                      "unvisited": snapshot.crawl.unvisited_policies})  # fmt: skip
    # The sites' own text must not be able to end the script element.
    data = json.dumps({"questions": QUESTIONS, "sites": sites}, ensure_ascii=False).replace("<", "\\u003c")
    page = files("anupalan").joinpath("label.html").read_text(encoding="utf-8")
    (FOLDER / "label.html").write_text(page.replace("/*DATA*/null", data), encoding="utf-8")
    print(f"{len(sites)} sites in {FOLDER / 'label.html'}")



@dataclass(frozen=True)
class Asked:
    """One question to the judge, with the passages it was shown."""

    question: str
    passages: list[str]
    judgement: Judgement


@dataclass(frozen=True)
class Result:
    check: str
    outcome: str
    """"finding", "passed" or "review"."""
    seconds: float
    reason: NotAssessedReason | None = None
    missing: list[str] = field(default_factory=list)
    """The question IDs of what a finding says the notice lacks."""
    quotes: list[str] = field(default_factory=list)
    asked: list[Asked] = field(default_factory=list)


RESULTS = TypeAdapter(list[Result])


def _parts() -> dict[str, NoticePart]:
    """What the judge is asked, by the ID of the question a person answers about the same thing."""
    ids = {"c2": ["c2-data", "c2-use"], "c3": ["c3-withdraw", "c3-rights"], "c4": ["c4"], "c5": ["c5"]}
    parts = {}
    for check in CHECKS:
        reading = check.run.reading if isinstance(check.run, ContactSearch) else check.run
        if isinstance(reading, NoticeReading):
            parts |= zip(ids[check.id], reading.parts, strict=True)
    return parts


PARTS = _parts()


class _RecordingJudge:
    def __init__(self, judge: Judge):
        self._judge = judge
        self.asked: list[Asked] = []

    async def judge(self, question: str, clauses: list[Clause], passages: list[str]) -> Judgement:
        judgement = await self._judge.judge(question, clauses, passages)
        self.asked.append(Asked(question, passages, judgement))
        return judgement


def results_folder(model: str) -> Path:
    return FOLDER / f"results-{model.replace(':', '-').replace('/', '-')}"


async def _check_site(site: Crawl, policy: Policy, judge: _RecordingJudge) -> list[Result]:
    results = []
    for check in CHECKS:
        judge.asked, started = [], time.monotonic()
        try:
            outcome = await check.run(check, site, policy)
        except ModelUnavailable:
            outcome = check.not_assessed(NotAssessedReason.model)
        seconds = round(time.monotonic() - started, 1)
        if isinstance(outcome, Finding | PassedCheck):
            evidence = [item.root for item in outcome.evidence]
            searched = {e.searched for e in evidence if isinstance(e, AbsenceEvidence)}
            missing = [id for id, part in PARTS.items() if part.searched in searched]
            quotes = [mark for e in evidence if isinstance(e, TextEvidence) for mark in e.marks]
            kind = "finding" if isinstance(outcome, Finding) else "passed"
            results.append(Result(check.id, kind, seconds, None, missing, quotes, judge.asked))
        else:
            results.append(Result(check.id, "review", seconds, outcome.reason, asked=judge.asked))
    return results


async def run() -> None:
    settings = Settings()
    folder = results_folder(settings.judge_model)
    folder.mkdir(exist_ok=True)
    with ConnectionPool(database_url()) as pool:
        with pool.connection() as conn:
            create_schema(conn)
            clauses = {clause.id: clause for law in stored_laws(conn) for clause in law.clauses}
        for url, _ in listed_sites():
            path = folder / snapshot_path(url).name
            if path.exists():
                continue
            site = SNAPSHOT.validate_json(snapshot_path(url).read_bytes()).crawl
            judge = _RecordingJudge(OllamaJudge(settings))
            # The passages are stored under a scan, which goes again afterwards.
            scan = new_scan(url, [LawId.dpdp_act_2023, LawId.dpdp_rules_2025])
            ScanStore(pool).save(scan)
            try:
                results = await _check_site(site, Policy(scan.id, own_notices(site), judge, clauses, pool), judge)
            finally:
                with pool.connection() as conn:
                    conn.execute("DELETE FROM scans WHERE id = %s", (scan.id,))
            path.write_bytes(RESULTS.dump_json(results))
            print(f"{url}: done in {sum(r.seconds for r in results):.0f} s", flush=True)


def _was_shown(quote: str, asked: list[Asked]) -> bool:
    """Whether the judge saw the words. Their start is enough, because a long quote may run into the next passage."""
    wanted = one_line(quote).translate(PLAIN)[:60]
    return any(wanted in one_line(passage).translate(PLAIN) for item in asked for passage in item.passages)


def tally(results: list[Result], labels: dict[str, dict[str, str]]) -> dict[str, Counter]:
    """Counts for one site, by check. `labels` has an `answer` and perhaps a `quote` for each question ID."""
    answers = {id: label.get("answer") for id, label in labels.items()}
    counts: dict[str, Counter] = {}
    for result in results:
        count = counts[result.check] = Counter()
        questions = [q["id"] for q in QUESTIONS if q["id"].split("-")[0] == result.check]
        truths = [answers.get(id) for id in questions]
        if result.check in ("c2", "c3", "c4", "c5") and answers.get("c1") == "no":
            continue  # A missing notice is one gap, counted under C1.
        if None in truths:
            continue
        is_gap = "no" in truths
        if not is_gap and "unsure" in truths:
            count["can't tell"] += 1
            count["findings on can't tell"] += result.outcome == "finding"
            continue
        count["sites"] += 1
        count["gaps"] += is_gap
        count[result.outcome] += 1
        if result.outcome == "finding":
            # A finding that names something the notice does say is wrong, even if the notice lacks something else.
            named = [answers[id] for id in result.missing] or truths
            count["right findings"] += all(answer == "no" for answer in named)
        count["gaps passed"] += is_gap and result.outcome == "passed"
        for id in questions:
            quote = labels.get(id, {}).get("quote", "").strip()
            if id not in PARTS or answers[id] != "yes" or not quote or result.outcome == "passed":
                continue
            asked = [item for item in result.asked if item.question == PARTS[id].question.text]
            if any(item.judgement.verdict == "present" for item in asked) and id not in result.missing:
                continue  # This part was found, or its quote wasn't believed. The other part held up the check.
            count["misread" if _was_shown(quote, asked) else "not shown"] += 1
    return counts


def _ratio(part: int, whole: int) -> str:
    return f"{part}/{whole} = {part / whole:.2f}" if whole else "-"


def score(labels_file: str = "labels.json") -> None:
    labels = json.loads((FOLDER / labels_file).read_text(encoding="utf-8"))
    for folder in sorted(FOLDER.glob("results-*")):
        checks = {check.id: Counter() for check in CHECKS}
        reasons: Counter = Counter()
        times = []
        for url, _ in listed_sites():
            path = folder / snapshot_path(url).name
            if not path.exists() or url not in labels:
                continue
            results = RESULTS.validate_json(path.read_bytes())
            times.append(sum(result.seconds for result in results))
            reasons.update(f"{r.reason}" for r in results if r.reason)
            for check, count in tally(results, labels[url]).items():
                checks[check] += count
        if not times:
            continue
        print(f"\n{folder.name}, {len(times)} sites, labels from {labels_file}")
        print(f"{'':8}{'precision':>14}{'recall':>14}{'to review':>14}{'gaps passed':>13}{'not shown':>11}{'misread':>9}{'unsure':>8}")
        for name, c in [*sorted(checks.items()), ("overall", sum(checks.values(), Counter()))]:
            print(
                f"{name:8}{_ratio(c['right findings'], c['finding']):>14}{_ratio(c['right findings'], c['gaps']):>14}"
                f"{_ratio(c['review'], c['sites']):>14}{c['gaps passed']:>13}{c['not shown']:>11}{c['misread']:>9}{c["can't tell"]:>8}"
            )
        print("Reasons for review:", ", ".join(f"{reason} {n}" for reason, n in reasons.most_common()))
        print(f"Checking time per site: median {sorted(times)[len(times) // 2]:.0f} s, longest {max(times):.0f} s")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["save"]:
            asyncio.run(save())
        case ["sheet"]:
            sheet()
        case ["run"]:
            asyncio.run(run())
        case ["score", *file] if len(file) <= 1:
            score(*file)
        case _:
            sys.exit(__doc__)
