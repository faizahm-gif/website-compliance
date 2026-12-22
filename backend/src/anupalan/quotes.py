"""Finds words on a page and cuts out the text around them, as evidence for a report."""

import re

from anupalan.contract import TextEvidence
from anupalan.crawler import Visit

CONTEXT_LENGTH = 160

# Models often straighten punctuation when they copy. Each character maps to one, so positions stay the same.
PLAIN = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-"})

_NEGATION = re.compile(r"\b(not|never|no|cannot|without)\b|n't\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?:;]\s")


def one_line(text: str) -> str:
    return " ".join(text.split())


def has_negation(text: str) -> bool:
    return bool(_NEGATION.search(text.translate(PLAIN)))


def is_denied(page: str, at: int) -> bool:
    """Whether the sentence says no before this position, as in "We do not | collect your name"."""
    return has_negation(_SENTENCE_END.split(page[:at])[-1])


def text_evidence(visit: Visit, at: int, end: int) -> TextEvidence:
    """The words between two positions of the page's text on one line, with some of the text around them."""
    page = one_line(visit.text)
    start, stop = max(0, at - CONTEXT_LENGTH), min(len(page), end + CONTEXT_LENGTH)
    # Start and stop at whole words.
    start = page.find(" ", start, at) + 1 if start else 0
    stop = page.rfind(" ", end, stop) if stop < len(page) and page.rfind(" ", end, stop) > 0 else stop
    excerpt = f"{'…' if start else ''}{page[start:stop]}{'…' if stop < len(page) else ''}"
    return TextEvidence(kind="text", url=visit.label, excerpt=excerpt, marks=[page[at:end]])
