"""Shared help for rules that read text."""

import re
import unicodedata


def pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile(unicodedata.normalize("NFC", "|".join(alternatives)), re.IGNORECASE)


def found(expression: re.Pattern[str], text: str) -> bool:
    return bool(expression.search(unicodedata.normalize("NFC", text)))


# Common in English prose, and rare in other languages written in Latin letters, Hindi included.
_ENGLISH = frozenset("the of and or your you we our us for with that are any by from this when".split())
_PROSE_WORDS = 5


def english_share(text: str) -> float:
    """How much of a page's running text is in English, from 0 to 1. Menus, headings and other short lines don't count."""
    lines = [words for line in text.splitlines() if len(words := line.lower().split()) >= _PROSE_WORDS]
    lines = lines or [text.lower().split()]
    english = [words for words in lines if sum(word in _ENGLISH for word in words) >= 0.1 * len(words)]
    return sum(map(len, english)) / (sum(map(len, lines)) or 1)


def is_latin(text: str) -> bool:
    """Whether the English wording rules can be tried on a text. False when much of it is in another script."""
    letters = [c for c in text if c.isalpha()]
    return sum(not c.isascii() for c in letters) <= 0.3 * len(letters)
