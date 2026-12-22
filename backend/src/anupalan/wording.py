"""Shared help for rules that read text."""

import re
import unicodedata


def pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile(unicodedata.normalize("NFC", "|".join(alternatives)), re.IGNORECASE)


def found(expression: re.Pattern[str], text: str) -> bool:
    return bool(expression.search(unicodedata.normalize("NFC", text)))


def is_latin(text: str) -> bool:
    """Whether the English wording rules can be tried on a text. False when much of it is in another script."""
    letters = [c for c in text if c.isalpha()]
    return sum(not c.isascii() for c in letters) <= 0.3 * len(letters)
