"""Splits the gazette PDFs of the DPDP Act and Rules into numbered provisions.

Both PDFs print each section or rule number in bold at the start of a line. The
Act prints section headings as margin notes in smaller type, so they have to be
separated from the body by font size. The Rules PDF starts with the Hindi text.
Schedules are not included.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

PDF_DIR = Path(__file__).parent


@dataclass(frozen=True)
class Provision:
    """One sub-section or sub-rule, or a whole section or rule that has none."""

    number: int
    sub: int | None
    heading: str
    text: str


@dataclass(frozen=True)
class _Line:
    page: int
    top: float
    text: str
    bold: bool


@dataclass
class _Block:
    """The body lines of one section or rule, without its number."""

    number: int
    start: _Line
    lines: list[str] = field(default_factory=list)


def _lines(page, size: float, below: float) -> Iterator[_Line]:
    chars = page.filter(lambda o: o["object_type"] == "char" and abs(o["size"] - size) < 0.6 and o["top"] > below)
    for line in chars.extract_text_lines(return_chars=True):
        bold = "Bold" in line["chars"][0]["fontname"]
        yield _Line(page.page_number, line["top"], line["text"].strip(), bold)


def _blocks(lines: Iterator[_Line]) -> list[_Block]:
    blocks: list[_Block] = []
    in_chapter_title = False
    for line in lines:
        if re.fullmatch(r"(THE|FIRST) SCHEDULE", line.text):
            break
        start = re.match(rf"{len(blocks) + 1}\.\s*", line.text) if line.bold else None
        if start:
            blocks.append(_Block(len(blocks) + 1, line, [line.text[start.end() :]]))
            in_chapter_title = False
        elif line.text.startswith("CHAPTER "):
            in_chapter_title = True
        elif blocks and not in_chapter_title:
            blocks[-1].lines.append(line.text)
    return blocks


def _join(lines: list[str]) -> str:
    """Undo line wrapping, but keep each list item and illustration on its own line."""
    text = ""
    for line in lines:
        item = re.match(r"“?\(\w{1,5}\)|Illustration|Explanation|Case \d", line)
        if not text:
            text = line
        elif item and re.search(r"([;:.,”—–-]|\b(and|or))$", text):
            text += "\n" + line
        elif re.search(r"\w-$", text):
            text += line
        else:
            text += " " + line
    return text


def _provisions(number: int, heading: str, text: str) -> Iterator[Provision]:
    """Split at (1), (2), ... taken in order, so cross-references in the text don't count."""
    if not text.startswith("(1)"):
        yield Provision(number, None, heading, text)
        return
    sub, rest = 1, text[3:]
    while True:
        following = re.search(rf"\n\({sub + 1}\)", rest)
        yield Provision(number, sub, heading, (rest[: following.start()] if following else rest).strip())
        if not following:
            return
        sub, rest = sub + 1, rest[following.end() :]


def _margin_note(page, top: float) -> str:
    """The Act's section heading: small type beside the section's first line, and the lines just below it.

    The margins also cite other Acts, as in "24 of 1997.", and those are left out.
    """
    note, last = [], top
    for line in _lines(page, size=8, below=top - 6):
        if line.top - last > 14:
            break
        note.append(line.text)
        last = line.top
    return re.sub(r"\s*\b\d+ of \d{4}\.\s*", " ", " ".join(note)).strip()


def act_provisions() -> list[Provision]:
    with pdfplumber.open(PDF_DIR / "dpdp-act-2023.pdf") as pdf:
        blocks = _blocks(line for page in pdf.pages for line in _lines(page, size=10, below=80))
        return [
            provision
            for block in blocks
            for provision in _provisions(
                block.number,
                _margin_note(pdf.pages[block.start.page - 1], block.start.top),
                _join(block.lines),
            )
        ]


def rules_provisions() -> list[Provision]:
    with pdfplumber.open(PDF_DIR / "dpdp-rules-2025.pdf") as pdf:
        # The English text starts on page 24.
        blocks = _blocks(line for page in pdf.pages[23:] for line in _lines(page, size=11, below=50))
    provisions = []
    for block in blocks:
        heading, text = re.split(r"\.\s*[—–-]+\s*", _join(block.lines), maxsplit=1)
        provisions.extend(_provisions(block.number, heading, text))
    return provisions
