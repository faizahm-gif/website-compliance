"""Forms as visitors find them, and whether they ask for consent fairly. Nothing here fills in or submits one."""

import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit

from anupalan.wording import found, is_latin, pattern

# Fields and choices, grouped by form. Those outside any form count as one form per page or shadow root.
COLLECT_FORMS = """
() => {
  const NEARBY = 1500;
  const forms = new Map();
  const shown = (el) => !!el && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const textOf = (el) => (typeof el?.innerText === "string" ? el.innerText : "");
  const byIds = (el, attribute) => (el.getAttribute(attribute) || "").split(/\\s+/).filter(Boolean)
    .map((id) => el.getRootNode().getElementById?.(id)).filter(Boolean);
  const labelOf = (el) => {
    const elements = [...(el.labels || []), ...byIds(el, "aria-labelledby")];
    if (!elements.length && !el.matches("input, select, textarea")) elements.push(el);
    const near = el.parentElement;
    if (!elements.length && near && !near.matches("form, body") && near.querySelectorAll("input").length === 1) elements.push(near);
    const text = [el.getAttribute("aria-label"), ...elements.map(textOf)].filter(Boolean).join(" ").trim();
    return { text, elements };
  };
  const groupOf = (el) => {
    const group = el.closest("fieldset, [role=group], [role=radiogroup]");
    if (!group) return "";
    return [textOf(group.querySelector("legend")), group.getAttribute("aria-label"), ...byIds(group, "aria-labelledby").map(textOf)].filter(Boolean).join(" ");
  };
  const selectorOf = (el) => {
    const tag = el.tagName.toLowerCase();
    const name = el.getAttribute("name"), role = el.getAttribute("role"), value = el.getAttribute("value");
    const chosen = el.type === "radio" && value ? `[value="${value}"]` : "";
    if (name) return `${tag}[name="${name}"]${chosen}`;
    if (typeof el.id === "string" && el.id) return `${tag}#${CSS.escape(el.id)}`;
    return role ? `${tag}[role="${role}"]` : typeof el.type === "string" ? `${tag}[type="${el.type}"]` : tag;
  };
  const countOf = (root, selector) => {
    try { return root.querySelectorAll(selector).length || 1; } catch { return 1; }
  };
  // The text around an element, as long as it is short enough to belong to it.
  const nearby = (el, levels) => {
    let text = textOf(el);
    for (let up = el.parentElement; up && levels-- && up !== document.body; up = up.parentElement) {
      if (textOf(up).length > NEARBY) break;
      text = textOf(up);
    }
    // A sentence about agreeing often stands just before or after the form.
    const beside = [el.previousElementSibling, el.nextElementSibling].map(textOf).filter((t) => t.length <= NEARBY / 3);
    return [text, ...beside.filter((t) => !text.includes(t))].join("\\n");
  };
  const read = (el, root) => {
    const kind = el.matches("select") ? "select"
      : el.matches("input[type=radio], [role=radio]") ? "radio"
      : el.matches("input[type=checkbox], [role=checkbox], [role=switch]") ? "checkbox" : null;
    if (!kind && !el.matches("input, textarea")) return;
    const owner = el.form || el.closest("form") || root;
    if (!forms.has(owner)) {
      const isForm = owner instanceof HTMLFormElement;
      forms.set(owner, { selector: "form", text: isForm ? nearby(owner, 2) : "", fields: [], choices: [] });
      if (!isForm) forms.get(owner).selector = "body";
    }
    const form = forms.get(owner);
    const label = labelOf(el);
    if (!kind) {
      if (owner === root && ["email", "tel", "text"].includes(el.type)) form.text = form.text || nearby(el, 6);
      form.fields.push({
        type: el.type,
        autocomplete: el.getAttribute("autocomplete") || "",
        name: `${el.getAttribute("name") || ""} ${el.id}`,
        label: `${el.placeholder || ""} ${label.text}`,
        shown: shown(el),
      });
      return;
    }
    const selector = selectorOf(el);
    const option = kind === "select" ? el.selectedOptions[0] : null;
    form.choices.push({
      kind,
      selector,
      count: countOf(root, selector),
      html: el.cloneNode(false).outerHTML,
      text: option ? option.text : kind === "select" ? "" : label.text,
      group: kind === "select" ? label.text : groupOf(el),
      ticked: kind === "select" ? !!option : el.matches("input") ? el.checked : el.getAttribute("aria-checked") === "true",
      // Styled boxes often hide the real one and show only its label.
      shown: shown(el) || label.elements.some(shown),
    });
  };
  const collect = (root) => {
    for (const el of root.querySelectorAll("*")) {
      try {
        if (el.shadowRoot instanceof ShadowRoot) collect(el.shadowRoot);
        read(el, root);
      } catch {
        // A form whose fields are named after browser functions, such as "matches", hides those functions.
      }
    }
  };
  collect(document);
  return [...forms.values()];
}
"""

# A page's own script could submit a form while it is being read.
PREVENT_SUBMITTING = """
HTMLFormElement.prototype.submit = HTMLFormElement.prototype.requestSubmit = () => {};
"""

# Forms embedded from another service can't be read.
HAS_EMBEDDED_FORM = r"""
() => [...document.querySelectorAll("iframe")].some((frame) =>
  /docs\.google\.com\/forms|forms\.gle|forms\.office\.com|typeform\.com|jotform\.com|hsforms\.|zohopublic\.|forms\.zoho/i.test(frame.src))
"""

_LEADS_TO_FORM = pattern(
    r"^\W*(sign[ -]?up|sign[ -]?in|log[ -]?in|register|create (an )?account|contact|contact us|enquir(y|e)( now)?|inquir(y|e)( now)?|"
    r"checkout|subscribe|get in touch|apply now|book now|book (an )?appointment)\W*$"
)
_CHANGES_SOMETHING = pattern(r"\b(add|remove|delete|send|submit|log-?out|sign-?out|unsubscribe|confirm)\b")

_PERSONAL_FIELD = pattern(
    r"\be-?mail\b",
    r"\b(phone|mobile|whatsapp|aadhaa?r|dob)\b",
    r"\b(mob|contact)\.? ?(number|no)\b",
    r"\bpan (number|card|no)\b",
    r"\bdate of birth\b",
    r"\b(first|last|full|your|middle|family|customer|contact|applicant|enter|student|patient|father|mother|parent|guardian|spouse"
    r"|child|nominee|candidate)(['’]?s)? ?name\b",
    r"\bname of (the )?(student|patient|father|mother|parent|guardian|child|applicant|candidate|nominee|customer)\b",
    r"\b(surname|fname|lname)\b",
    r"\b(postal|street|delivery|shipping|billing|home) address\b",
    r"^\W*name\W*$",
)
_PERSONAL_AUTOCOMPLETE = pattern(
    r"\b(name|given-name|family-name|additional-name|email|tel|tel-national|bday|street-address|address-line1|postal-code)\b"
)
_SEARCH = pattern(r"^\W*(search|find|track)\b")

# Words that suggest a subject. They are enough to ask for a review, never for a finding.
_MARKETING = pattern(r"\b(offers|promotions|promotional|newsletters?|marketing)\b")
_TERMS = pattern(r"\bterms\b", r"\bconditions\b", r"\bt ?& ?c", r"\buser agreement\b")
_DATA_USE = pattern(r"\bprivacy\b", r"\b(personal|my|your) (data|information|details)\b")
_CONTACT = pattern(r"\b(sms|whatsapp|call|calls|contact me|third part(y|ies)|partners|updates|news|subscribe|mailing list|hear (about|from))\b")
_AGREES = pattern(r"\b(agree|accept|consent|authori[sz]e)\b")
_COOKIES = pattern(r"\bcookies?\b")
_SAYS_YES = pattern(r"^\W*(yes|e-?mail|sms|whatsapp|phone|text|post|i agree|agree)\b")

# Requests clear enough for a finding. Only the listed words may stand between the request and its subject.
_BETWEEN = (
    r"([ ,/&]+(about|our|the|your|all|any|exclusive|special|latest|best|great|new|news|updates?|and|or|to|receive|regular|weekly"
    r"|monthly|daily|occasional|e-?mails?|sms|whatsapp|messages?|information|discounts?|deals|products?|other|more|of|on|by|via"
    r"|personali[sz]ed)){0,8}[ ,/&]+"
)
_ASKS_FOR_MARKETING = pattern(
    r"\b(send me|e-?mail me|text me|receive|receiving|to get|subscribe( me)? to|sign me up (for|to)|sign up (for|to)"
    r"|keep me (updated|informed|posted)|notify me|inform me|(agree|consent|opt[- ]?in) to)"
    + _BETWEEN
    + r"(offers|promotions|newsletters?|(marketing|promotional) (e-?mails?|messages?|communications?|content|materials?|updates|information|calls|sms))\b"
)
_AGREES_TO_DATA_USE = pattern(
    r"\b(agree|accept|consent)( to| with)?( the| our| your| this)* privacy (policy|notice|statement)\b",
    r"\b(agree|consent|authori[sz]e)\b[^.]{0,40}\b(use|using|process|processing|collect|collection|collecting|share|sharing|store|storage)\b"
    r"[^.]{0,40}\b(personal|my)( personal)? (data|information|details)\b",
)
_AGREES_TO_TERMS = pattern(
    r"\b(agree|accept|consent)( to| with)?( the| our| all| your| these| website| site)* (terms|t ?& ?c|user agreement|conditions)"
    # Not the terms of a single offer or contest.
    r"(?!( (and|&) conditions)? (of|for)( the| this| our| any)? (promotions?|offers?|newsletter|competition|contest))",
    r"\band( to)?( accept| agree to)?( the| our)? (terms|t ?& ?c|user agreement)\b(?!( and| &) conditions apply| apply)",
)

_NEGATED = pattern(r"\b(no|not|don['’]t|never|won['’]t|unsubscribe|opt[- ]?out|without)\b")
_HEDGED = pattern(r"\b(can|could|may|might|later|settings|unless|if)\b")
_REFUSES = pattern(
    r"^\W*(please )?(do not|don['’]t|never|opt[- ]?out|unsubscribe)\b(?!.*\b(sign me|miss)\b)",
    r"^\W*(no,? )?i (do not|don['’]t|would prefer not|prefer not|no longer) (want|wish|agree|consent|to)\b(?!.*\bmiss\b)",
    r"^\W*no\W*(,|$|thanks\b|thank you\b)",
)
_ASKS_TO_REFUSE = pattern(r"\bif you (do not|don['’]t|would (rather|prefer) not|no longer)\b")

_SENTENCE = r"([^.\n]|\.(?=\w))"
_AGREEING_BY_ACTING = pattern(
    rf"\b(by|signing|registering|clicking|continuing|submitting|creating|proceeding)\b{_SENTENCE}{{0,100}}?"
    rf"\b(you|i) (hereby )?(agree|consent|accept|authori[sz]e)\b{_SENTENCE}*"
)


def leads_to_form(link_text: str, url: str) -> bool:
    """Whether a link probably opens a page with a form, and opening it changes nothing."""
    parts = urlsplit(url)
    return found(_LEADS_TO_FORM, link_text) and not parts.query and not found(_CHANGES_SOMETHING, parts.path)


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
        if self.type in ("hidden", "search", "submit", "button", "image", "file", "reset"):
            return False
        if self.type in ("email", "tel") or found(_PERSONAL_AUTOCOMPLETE, self.autocomplete):
            return True
        if found(_SEARCH, self.label):
            return False
        # "firstName" and "first_name" read as "first Name" and "first name".
        name = re.sub(r"[_\W]+", " ", re.sub(r"([a-z])([A-Z])|([A-Z])([A-Z][a-z])", r"\1\3 \2\4", self.name))
        return found(_PERSONAL_FIELD, self.label) or found(_PERSONAL_FIELD, name)


@dataclass(frozen=True)
class Choice:
    """A checkbox, switch, radio button or list, or a sentence that takes sending the form as agreement."""

    kind: str
    """"checkbox", "radio", "select" or "sentence"."""
    selector: str
    count: int
    """How many elements the selector matches."""
    html: str
    text: str
    """The label. For a list, the option that is selected at first."""
    group: str
    """The question above a group of choices, or a list's label."""
    ticked: bool
    shown: bool

    @property
    def wording(self) -> str:
        return " ".join(self.text.split())

    @property
    def snippet(self) -> str:
        return f"{self.html[:300]} {self.wording[:300]}".strip()

    def assess(self) -> Problem | Doubt | None:
        """What is wrong with asking for consent this way, or why that can't be told."""
        text = self.wording
        if self.kind == "select":
            offers = found(_MARKETING, text) or found(_MARKETING, self.group) and found(_SAYS_YES, text)
            return Doubt.unclear if offers and not found(_REFUSES, text) else None
        if not any(c.isalpha() for c in text):
            return Doubt.unclear if self.ticked else None
        if not is_latin(text):
            return Doubt.language
        about_consent = any(found(subject, text) for subject in (_MARKETING, _TERMS, _DATA_USE))
        if found(_COOKIES, text) and not about_consent:
            return None  # Cookie settings are not part of the form.
        if self.ticked and not found(_REFUSES, text):
            if self._clearly_consents(text):
                return Problem.pre_ticked
            if about_consent or found(_AGREES, text) or found(_CONTACT, text):
                return Doubt.unclear
            if found(_MARKETING, self.group) and found(_SAYS_YES, text):
                return Doubt.unclear
        # Leaving such a box alone would count as consent.
        if self.kind == "checkbox" and not self.ticked and found(_MARKETING, text):
            if found(_REFUSES, text) or found(_ASKS_TO_REFUSE, text):
                return Doubt.unclear
        if found(_TERMS, text) and any(found(subject, text) for subject in (_MARKETING, _DATA_USE, _CONTACT)):
            return Problem.bundled if self._clearly_bundles(text) else Doubt.unclear
        return None

    @staticmethod
    def _clearly_consents(text: str) -> bool:
        if found(_NEGATED, text):
            return False
        return found(_ASKS_FOR_MARKETING, text) or found(_AGREES_TO_DATA_USE, text) and not found(_TERMS, text)

    @staticmethod
    def _clearly_bundles(text: str) -> bool:
        if found(_NEGATED, text) or found(_HEDGED, text) or not found(_AGREES_TO_TERMS, text):
            return False
        # What comes before "agree" says how consent is given, as in "By subscribing to our newsletter, you agree".
        # Another sentence may be about something else.
        agreement = re.split(r"[.;!?]\s", text[_AGREES.search(text).start() :])[0]
        return found(_ASKS_FOR_MARKETING, agreement)


@dataclass(frozen=True)
class Form:
    text: str
    fields: list[Field]
    choices: list[Choice]

    @classmethod
    def read(cls, raw: dict) -> "Form":
        choices = [Choice(**choice) for choice in raw["choices"]]
        labels = [choice.wording for choice in choices]
        for match in _AGREEING_BY_ACTING.finditer(raw["text"]):
            sentence = " ".join(match.group().split())
            if not any(sentence in label for label in labels):
                choices.append(Choice("sentence", raw["selector"], 1, "", sentence, "", ticked=False, shown=True))
        return cls(raw["text"], [Field(**f) for f in raw["fields"]], choices)

    @property
    def collects_personal_data(self) -> bool:
        return any(f.is_personal for f in self.fields)

    @property
    def may_ask_unfairly(self) -> bool:
        return any(isinstance(choice.assess(), Problem) for choice in self.choices)

    def assess(self) -> list[tuple[Choice, Problem | Doubt]]:
        shows_personal_field = any(f.is_personal and f.shown for f in self.fields)
        results = []
        for choice in self.choices:
            if result := choice.assess():
                # Visitors may never meet a hidden form or box, so it can't be a certain problem.
                certain = shows_personal_field and choice.shown
                results.append((choice, result if certain or isinstance(result, Doubt) else Doubt.unclear))
        return results
