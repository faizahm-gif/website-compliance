"""Measures the checks on real sites that a person has labelled. Not part of the tests.

`python -m anupalan.evaluation save` crawls the sites in `evaluation/sites.txt` and keeps what the crawler saw.
`python -m anupalan.evaluation sheet` turns those snapshots into `evaluation/label.html`, where a person answers
the questions below. The page leaves out what the scanner decided, so that it can't sway the answers.
"""

import asyncio
import json
import sys
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import TypeAdapter

from anupalan.crawler import Crawl, Purpose, Visit, crawl
from anupalan.scans import now_ms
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


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["save"]:
            asyncio.run(save())
        case ["sheet"]:
            sheet()
        case _:
            sys.exit(__doc__)
