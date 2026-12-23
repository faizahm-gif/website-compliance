"""Reads a site's privacy notice with the judge: which passages to show it, and whether to believe its answer."""

import asyncio
import logging
import re
from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from anupalan.contract import Clause, TextEvidence
from anupalan.crawler import Visit
from anupalan.embeddings import embed_passages, embed_query
from anupalan.judge import Judge, Judgement, ModelTimedOut, ModelUnavailable, Verdict
from anupalan.quotes import PLAIN, is_denied, one_line, text_evidence
from anupalan.wording import english_share, found, has_other_language

logger = logging.getLogger(__name__)

PASSAGE_LENGTH = 1000
ROUNDS = (4, 10, 10)
"""How many passages the judge reads at a time. The first few usually hold the answer, and each takes seconds to read."""
MIN_QUOTE_WORDS = 3
MAX_TIMEOUTS = 2
"""One may only mean that the computer went to sleep."""
MAX_REPEATED_LINE = 200


@dataclass(frozen=True)
class Answer:
    verdict: Verdict
    evidence: TextEvidence | None = None
    by_rule: bool = False


@dataclass(frozen=True)
class Question:
    text: str
    topic: str
    """Ranks the passages of a long notice."""
    words: re.Pattern[str] | None = None
    """What an answer nearly always mentions. A long notice is read only where it does, and a notice that does is
    never said to be silent."""
    must_name: re.Pattern[str] | None = None
    """What a quote has to name. A notice with neither this nor `words` can't answer the question."""


def split_passages(text: str) -> list[str]:
    """Pieces of about PASSAGE_LENGTH, cut between lines, or between words in a very long line.

    A piece starts with the last line of the one before when that is short, so that "We collect:" stays with its list.
    """
    pieces: list[str] = []
    current = ""
    for line in filter(None, (one_line(line) for line in text.splitlines())):
        while len(line) > PASSAGE_LENGTH:
            cut = line.rfind(". ", 0, PASSAGE_LENGTH) + 1 or line.rfind(" ", 0, PASSAGE_LENGTH)
            cut = cut if cut > 0 else PASSAGE_LENGTH
            pieces += filter(None, (current, line[:cut].strip()))
            current, line = "", line[cut:].strip()
        if current and len(current) + len(line) > PASSAGE_LENGTH:
            pieces.append(current)
            before = current.rpartition("\n")[2]
            current = before if len(before) <= MAX_REPEATED_LINE and before != current else ""
        current = f"{current}\n{line}" if current else line
    return pieces + [current] if current else pieces


class Policy:
    """The pages of a site that are its own privacy notice."""

    def __init__(self, scan_id: str, notices: list[Visit], judge: Judge, clauses: dict[str, Clause], pool: ConnectionPool):
        self._scan_id = scan_id
        self._notices = [notice for notice in notices if english_share(notice.text) >= 0.5]
        self.is_found = bool(notices)
        self.has_other_language = any(english_share(n.text) < 0.5 or has_other_language(n.text) for n in notices)
        # Between the two lie texts with many names and addresses, which are hard to tell from another language.
        self.is_all_english = not self.has_other_language and all(english_share(n.text) >= 0.8 for n in notices)
        self._judge = judge
        self._clauses = clauses
        self._pool = pool
        # Pages of one site repeat their menus and footers.
        self._passages = list(dict.fromkeys(p for notice in self._notices for p in split_passages(notice.text)))
        self._embedded = False
        self._timeouts = 0

    @property
    def is_readable(self) -> bool:
        """Whether any of it is in English."""
        return bool(self._notices)

    @property
    def label(self) -> str:
        return ", ".join(dict.fromkeys(notice.label for notice in self._notices))

    async def ask(self, question: Question, clause_ids: list[str]) -> Answer:
        """Whether the notice does one thing. `present` or `absent` when that is certain, otherwise `unclear`.

        `absent` leads to a finding, so it needs every passage to have been read, and no quote.
        """
        subjects = [subject for subject in (question.words, question.must_name) if subject]
        mentions = [p for p in self._passages if any(found(subject, p) for subject in subjects)]
        if question.must_name and not mentions:
            return Answer(Verdict.absent, by_rule=True)
        passages = await self._ranked(question.topic, mentions or self._passages)
        rounds = [passages[sum(ROUNDS[:i]) : sum(ROUNDS[: i + 1])] for i in range(len(ROUNDS))]
        clauses = [self._clauses[clause_id] for clause_id in clause_ids]
        is_absent = not mentions and len(passages) <= sum(ROUNDS)
        for shown in filter(None, rounds):
            judgement = await self._ask_judge(question.text, clauses, shown)
            logger.info("Scan %s: %s, %r (%s)", self._scan_id, judgement.verdict, judgement.quote, judgement.reason)
            evidence = self._find(judgement.quote)
            if evidence and question.must_name and not found(question.must_name, evidence.marks[0]):
                evidence = None
            if judgement.verdict == Verdict.present and evidence:
                return Answer(Verdict.present, evidence)
            # An answer of "nothing says so" that quotes something, real or invented, contradicts itself.
            is_absent = is_absent and judgement.verdict == Verdict.absent and not judgement.quote.strip()
        return Answer(Verdict.absent if is_absent else Verdict.unclear)

    async def _ask_judge(self, question: str, clauses: list[Clause], passages: list[str]) -> Judgement:
        """Gives up on a judge that hangs, or every question would wait minutes."""
        if self._timeouts >= MAX_TIMEOUTS:
            raise ModelUnavailable(f"It timed out {self._timeouts} times earlier in this scan")
        try:
            return await self._judge.judge(question, clauses, passages)
        except ModelTimedOut:
            self._timeouts += 1
            raise

    async def _ranked(self, topic: str, wanted: list[str]) -> list[str]:
        """The wanted passages, those closest to the topic first.

        A short notice is read whole and in its own order, so that the model can reuse its work for every question.
        """
        if len(self._passages) <= ROUNDS[0]:
            return self._passages
        if len(wanted) <= ROUNDS[0]:
            return wanted
        try:
            vectors = [] if self._embedded else await asyncio.to_thread(embed_passages, self._passages)
            direction = await asyncio.to_thread(embed_query, topic)
        except Exception as error:  # The libraries raise many kinds when the model is missing or damaged.
            raise ModelUnavailable(f"{type(error).__name__}: {error}") from error
        ranked = await asyncio.to_thread(self._rank, vectors, direction)
        return [passage for passage in ranked if passage in wanted]

    def _rank(self, vectors: list[list[float]], direction: list[float]) -> list[str]:
        with self._pool.connection() as conn:
            if not self._embedded:
                rows = zip(self._passages, vectors, strict=True)
                with conn.cursor() as cursor:
                    cursor.executemany(
                        "INSERT INTO policy_passages (scan_id, position, text, embedding) VALUES (%s, %s, %s, %s::vector)",
                        [(self._scan_id, i, text, str(vector)) for i, (text, vector) in enumerate(rows)],
                    )
                self._embedded = True
            ranked = conn.execute(
                "SELECT text FROM policy_passages WHERE scan_id = %s ORDER BY embedding <=> %s::vector",
                (self._scan_id, str(direction)),
            )
            return [text for (text,) in ranked]

    def _find(self, quote: str) -> TextEvidence | None:
        """The quote in its place on the page, or None when the page doesn't say it or says the opposite."""
        wanted = one_line(quote).strip("\"'“”‘’ ").translate(PLAIN)
        if len(wanted.split()) < MIN_QUOTE_WORDS:
            return None
        for notice in self._notices:
            page = one_line(notice.text)
            at = page.translate(PLAIN).find(wanted)
            if at < 0:
                continue
            # "collect your name" can be cut from "We do not collect your name".
            if is_denied(page, at):
                continue
            return text_evidence(notice, at, at + len(wanted))
        return None
