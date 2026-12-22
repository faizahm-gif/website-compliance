"""Forms as visitors find them, and whether their wording asks for consent fairly. Nothing here fills in or submits one."""

import re
from dataclasses import dataclass
from enum import StrEnum

# Fields and choices, grouped by form. Those outside any form count as one form per page or shadow root.
COLLECT_FORMS = """
() => {
  const forms = new Map();
  const shown = (el) => !!el && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const labelOf = (el) => {
    const ids = (el.getAttribute("aria-labelledby") || "").split(/\\s+/).filter(Boolean);
    const elements = [...(el.labels || []), ...ids.map((id) => el.getRootNode().getElementById?.(id)).filter(Boolean)];
    if (!elements.length && !el.matches("input, select, textarea")) elements.push(el);
    const near = el.parentElement;
    if (!elements.length && near && !near.matches("form, body") && near.querySelectorAll("input").length === 1) elements.push(near);
    const text = [el.getAttribute("aria-label"), ...elements.map((e) => e.innerText)].filter(Boolean).join(" ").trim();
    return { text, elements };
  };
  const selectorOf = (el) => {
    const tag = el.tagName.toLowerCase();
    if (el.getAttribute("name")) return `${tag}[name="${el.getAttribute("name")}"]`;
    if (el.id) return `${tag}#${el.id}`;
    return el.getAttribute("role") ? `${tag}[role="${el.getAttribute("role")}"]` : el.type ? `${tag}[type="${el.type}"]` : tag;
  };
  const collect = (root) => {
    for (const el of root.querySelectorAll("*")) {
      if (el.shadowRoot) collect(el.shadowRoot);
      const isChoice = el.matches("input[type=checkbox], input[type=radio], [role=checkbox], [role=switch], [role=radio]");
      if (!isChoice && !el.matches("input, textarea")) continue;
      const owner = el.closest("form") || root;
      if (!forms.has(owner)) {
        const isForm = owner instanceof HTMLFormElement;
        forms.set(owner, { selector: isForm ? selectorOf(owner) : "body", text: isForm ? owner.innerText : "", fields: [], choices: [] });
      }
      const form = forms.get(owner);
      const label = labelOf(el);
      if (isChoice) {
        const native = el.matches("input");
        form.choices.push({
          selector: selectorOf(el),
          html: el.cloneNode(false).outerHTML,
          text: label.text,
          ticked: native ? el.checked : el.getAttribute("aria-checked") === "true",
          // Styled boxes often hide the real one and show only its label.
          shown: shown(el) || label.elements.some(shown),
        });
      } else {
        form.fields.push({
          type: el.type,
          autocomplete: el.getAttribute("autocomplete") || "",
          name: `${el.getAttribute("name") || ""} ${el.id}`,
          label: `${label.text} ${el.placeholder || ""}`,
          shown: shown(el),
        });
      }
    }
  };
  collect(document);
  return [...forms.values()];
}
"""


def _pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile("|".join(alternatives), re.IGNORECASE)


_PERSONAL_FIELD = _pattern(
    r"\be-?mail\b",
    r"\b(phone|mobile|whatsapp|aadhaa?r|dob)\b",
    r"\bpan (number|card|no)\b",
    r"\bdate of birth\b",
    r"\bcontact (number|no)\b",
    r"\b(first|last|full|your|middle|family|customer|contact|applicant|enter) ?name\b",
    r"\b(surname|fname|lname)\b",
    r"\b(postal|street|delivery|shipping|billing|home) address\b",
    r"^\W*name\W*$",
)
_PERSONAL_AUTOCOMPLETE = _pattern(
    r"\b(name|given-name|family-name|additional-name|email|tel|tel-national|bday|street-address|address-line1|postal-code)\b"
)
_SEARCH = _pattern(r"\b(search|find|track)\b")

_MARKETING = _pattern(
    r"\b(offers|promotions|newsletters?)\b",
    r"\b(marketing|promotional) (e-?mails?|messages?|communications?|content|materials?|updates|information|calls|sms)\b",
)
_ASKS = _pattern(
    r"\b(send|receive|subscribe|sign (me )?up|keep me|e-?mail me|want|like to|get|notify|inform|yes|opt[- ]?in|agree|consent|allow)\b"
)
_AGREES = _pattern(r"\b(agree|accept|consent|authori[sz]e)\b")
_DATA_USE = _pattern(r"\bprivacy\b", r"\b(personal|my|your) (data|information|details)\b", r"\bpersonal data\b")
_TERMS = _pattern(r"\bterms\b", r"\bconditions\b", r"\bt ?& ?c", r"\buser agreement\b")
_AGREES_TO_TERMS = _pattern(
    r"\b(agree|accept|consent)( to| with)?( the| our| all| your| these| website| site)* (terms|t ?& ?c|user agreement|conditions)"
    # Not the terms of a single offer or contest.
    r"(?!( (and|&) conditions)? of( the| this| our| any)? (promotions?|offers?|newsletter|competition|contest))",
    r"\band( to)?( the| our)? (terms|t ?& ?c|user agreement)\b(?!( and| &) conditions apply| apply)",
)
_MAY_BE_CONSENT = _pattern(
    _MARKETING.pattern, _AGREES.pattern, _DATA_USE.pattern, _TERMS.pattern, r"\b(marketing|updates|sms|whatsapp|contact me|call me|subscribe|third part(y|ies)|partners|promotional|news)\b"
)
_NEGATED = _pattern(r"\b(do not|don['’]t|not (want|wish|like)|never|won['’]t|will not|opt[- ]?out)\b")
_OPT_OUT = _pattern(r"^\W*(please )?(do not|don['’]t|never|opt[- ]?out)\b(?!.*\b(sign me|miss)\b)", r"^\W*(i|no,? i) (do not|don['’]t) (want|wish|agree|consent)\b(?!.*\bmiss\b)")
_COOKIES = _pattern(r"\bcookies?\b")
_AGREEING_BY_ACTING = _pattern(r"\bby [^.\n]{0,60}\b(you|i) (hereby )?(agree|consent|accept|authori[sz]e)\b[^.\n]*")


class Problem(StrEnum):
    pre_ticked = "pre-ticked"
    bundled = "bundled"


class Doubt(StrEnum):
    unclear = "unclear"
    language = "language"


@dataclass(frozen=True)
class Field:
    type: str
    autocomplete: str
    name: str
    label: str
    shown: bool

    @property
    def is_personal(self) -> bool:
        if self.type in ("hidden", "search", "submit", "button", "image", "file") or _SEARCH.search(self.label):
            return False
        if self.type in ("email", "tel") or _PERSONAL_AUTOCOMPLETE.search(self.autocomplete):
            return True
        # "firstName" and "first_name" read as "first Name" and "first name".
        name = re.sub(r"[_\W]+", " ", re.sub(r"([a-z])([A-Z])|([A-Z])([A-Z][a-z])", r"\1\3 \2\4", self.name))
        return bool(_PERSONAL_FIELD.search(self.label) or _PERSONAL_FIELD.search(name))


@dataclass(frozen=True)
class Choice:
    """A checkbox, radio button or switch, or a sentence that takes sending the form as agreement."""

    selector: str
    html: str
    text: str
    ticked: bool
    shown: bool

    @property
    def snippet(self) -> str:
        text = " ".join(self.text.split())
        return f"{self.html[:300]} {text[:300]}".strip()

    def judge(self) -> Problem | Doubt | None:
        """What is wrong with asking for consent this way, or why that can't be told."""
        text = " ".join(self.text.split())
        letters = [c for c in text if c.isalpha()]
        if not letters:
            return Doubt.unclear if self.ticked else None
        if sum(not c.isascii() for c in letters) > 0.3 * len(letters):
            return Doubt.language  # The wording below is English only.
        if _COOKIES.search(text):
            return None
        negated = bool(_NEGATED.search(text))
        markets = bool(_MARKETING.search(text) and _ASKS.search(text))
        if self.ticked and not _OPT_OUT.search(text):
            if not negated and (markets or _AGREES.search(text) and _DATA_USE.search(text) and not _TERMS.search(text)):
                return Problem.pre_ticked
            if _MAY_BE_CONSENT.search(text):
                return Doubt.unclear
        if _TERMS.search(text) and (markets or _DATA_USE.search(text)):
            if markets and _AGREES_TO_TERMS.search(text) and not negated:
                return Problem.bundled
            return Doubt.unclear
        return None


@dataclass(frozen=True)
class Form:
    selector: str
    fields: list[Field]
    choices: list[Choice]

    @classmethod
    def read(cls, raw: dict) -> "Form":
        choices = [Choice(**choice) for choice in raw["choices"]]
        for match in _AGREEING_BY_ACTING.finditer(raw["text"]):
            sentence = match.group().strip()
            if not any(sentence in choice.text for choice in choices):
                choices.append(Choice(raw["selector"], "", sentence, ticked=False, shown=True))
        return cls(raw["selector"], [Field(**f) for f in raw["fields"]], choices)

    @property
    def collects_personal_data(self) -> bool:
        return any(f.is_personal for f in self.fields)

    @property
    def is_shown(self) -> bool:
        return any(f.is_personal and f.shown for f in self.fields)

    def judge(self) -> list[tuple[Choice, Problem | Doubt]]:
        judged = []
        for choice in self.choices:
            if result := choice.judge():
                # Visitors may never meet a hidden form or box, so it can't be a certain problem.
                certain = self.is_shown and choice.shown
                judged.append((choice, result if certain or isinstance(result, Doubt) else Doubt.unclear))
        return judged
