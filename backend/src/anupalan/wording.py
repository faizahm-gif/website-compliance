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


# Common in Hindi written in Latin letters, and not English words.
_ROMAN_HINDI = frozenset("hai hain aap aapka aapke aapki aapko hum hamara hamare hamari humein karte karna karein liye aur nahi".split())
_MENU_OF_LANGUAGES = 25


def has_other_language(text: str) -> bool:
    """Whether a page has a sentence in an Indian language, or many words in another script. A menu of languages is neither."""
    total = 0
    for line in text.splitlines():
        words = line.lower().split()
        foreign = sum(any(c.isalpha() and ord(c) > 0x36F for c in word) for word in words)
        if foreign >= _PROSE_WORDS and foreign >= 0.5 * len(words) and not _is_menu(words):
            return True
        if sum(word.strip(".,;:") in _ROMAN_HINDI for word in words) >= 2:
            return True
        total += foreign
    return total > _MENU_OF_LANGUAGES


def _is_menu(words: list[str]) -> bool:
    """Whether a line names several languages, each in its own script."""
    scripts = {unicodedata.name(c, "").split()[0] for word in words for c in word if c.isalpha() and ord(c) > 0x36F}
    return len(scripts) >= 3


def is_latin(text: str) -> bool:
    """Whether the English wording rules can be tried on a text. False when much of it is in another script."""
    letters = [c for c in text if c.isalpha()]
    return sum(not c.isascii() for c in letters) <= 0.3 * len(letters)
