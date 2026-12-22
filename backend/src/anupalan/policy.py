"""Reads a site's privacy notice with the judge: which passages to show it, and whether to believe its answer."""

import asyncio
import logging
from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from anupalan.contract import Clause, TextEvidence
from anupalan.crawler import Visit
from anupalan.embeddings import embed_passages, embed_query
from anupalan.judge import Judge, ModelUnavailable, Verdict
from anupalan.wording import is_latin

logger = logging.getLogger(__name__)

PASSAGE_LENGTH = 1000
ROUNDS = (4, 10, 10)
"""How many passages the judge reads at a time. The first few usually hold the answer, and each takes seconds to read."""
MIN_QUOTE_WORDS = 3
CONTEXT_LENGTH = 160

# Models often straighten punctuation when they copy. Each character maps to one, so positions stay the same.
_PLAIN = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-"})


@dataclass(frozen=True)
class Answer:
    verdict: Verdict
    evidence: TextEvidence | None = None


def _one_line(text: str) -> str:
    return " ".join(text.split())


def split_passages(text: str) -> list[str]:
    """Pieces of about PASSAGE_LENGTH, cut between lines, or between words in a very long line."""
    pieces: list[str] = []
    current = ""
    for line in filter(None, (_one_line(line) for line in text.splitlines())):
        while len(line) > PASSAGE_LENGTH:
            cut = line.rfind(". ", 0, PASSAGE_LENGTH) + 1 or line.rfind(" ", 0, PASSAGE_LENGTH)
            cut = cut if cut > 0 else PASSAGE_LENGTH
            pieces += filter(None, (current, line[:cut].strip()))
            current, line = "", line[cut:].strip()
        if current and len(current) + len(line) > PASSAGE_LENGTH:
            pieces.append(current)
            current = ""
        current = f"{current}\n{line}" if current else line
    return pieces + [current] if current else pieces


class Policy:
    """The pages of a site that are its own privacy notice."""

    def __init__(self, scan_id: str, notices: list[Visit], judge: Judge, clauses: dict[str, Clause], pool: ConnectionPool):
        self._scan_id = scan_id
        self._notices = notices
        self._judge = judge
        self._clauses = clauses
        self._pool = pool
        # Pages of one site repeat their menus and footers.
        self._passages = list(dict.fromkeys(p for notice in notices for p in split_passages(notice.text)))
        self._embedded = False

    @property
    def is_found(self) -> bool:
        return bool(self._notices)

    @property
    def is_readable(self) -> bool:
        """Whether it is in English, as far as its script tells."""
        return all(is_latin(notice.text) for notice in self._notices)

    @property
    def label(self) -> str:
        return ", ".join(dict.fromkeys(notice.label for notice in self._notices))

    async def ask(self, question: str, topic: str, clause_ids: list[str]) -> Answer:
        """Whether the notice does one thing. `present` or `absent` when that is certain, otherwise `unclear`.

        `absent` leads to a finding, so it needs the whole notice to have been read.
        """
        passages = await self._ranked(topic)
        rounds = [passages[sum(ROUNDS[:i]) : sum(ROUNDS[: i + 1])] for i in range(len(ROUNDS))]
        clauses = [self._clauses[clause_id] for clause_id in clause_ids]
        is_absent = len(passages) <= sum(ROUNDS)
        for shown in filter(None, rounds):
            judgement = await self._judge.judge(question, clauses, shown)
            logger.info("Scan %s: %s, %r (%s)", self._scan_id, judgement.verdict, judgement.quote, judgement.reason)
            if judgement.verdict == Verdict.present and (evidence := self._find(judgement.quote)):
                return Answer(Verdict.present, evidence)
            is_absent = is_absent and judgement.verdict == Verdict.absent
        return Answer(Verdict.absent if is_absent else Verdict.unclear)

    async def _ranked(self, topic: str) -> list[str]:
        """The passages, those closest to the topic first. A short notice is read whole, in its own order."""
        if len(self._passages) <= ROUNDS[0]:
            return self._passages
        try:
            return await asyncio.to_thread(self._rank, topic)
        except Exception as error:  # The libraries raise many kinds when the model is missing or damaged.
            raise ModelUnavailable(f"{type(error).__name__}: {error}") from error

    def _rank(self, topic: str) -> list[str]:
        with self._pool.connection() as conn:
            if not self._embedded:
                rows = zip(self._passages, embed_passages(self._passages), strict=True)
                with conn.cursor() as cursor:
                    cursor.executemany(
                        "INSERT INTO policy_passages (scan_id, position, text, embedding) VALUES (%s, %s, %s, %s::vector)",
                        [(self._scan_id, i, text, str(vector)) for i, (text, vector) in enumerate(rows)],
                    )
                self._embedded = True
            ranked = conn.execute(
                "SELECT text FROM policy_passages WHERE scan_id = %s ORDER BY embedding <=> %s::vector",
                (self._scan_id, str(embed_query(topic))),
            )
            return [text for (text,) in ranked]

    def _find(self, quote: str) -> TextEvidence | None:
        """The quote in its place on the page, or None when the page doesn't say it."""
        wanted = _one_line(quote).strip("\"'“”‘’ ").translate(_PLAIN)
        if len(wanted.split()) < MIN_QUOTE_WORDS:
            return None
        for notice in self._notices:
            page = _one_line(notice.text)
            at = page.translate(_PLAIN).find(wanted)
            if at < 0:
                continue
            end = at + len(wanted)
            start, stop = max(0, at - CONTEXT_LENGTH), min(len(page), end + CONTEXT_LENGTH)
            # Start and stop at whole words.
            start = page.find(" ", start, at) + 1 if start else 0
            stop = page.rfind(" ", end, stop) if stop < len(page) and page.rfind(" ", end, stop) > 0 else stop
            excerpt = f"{'…' if start else ''}{page[start:stop]}{'…' if stop < len(page) else ''}"
            return TextEvidence(kind="text", url=notice.label, excerpt=excerpt, marks=[page[at:end]])
        return None
