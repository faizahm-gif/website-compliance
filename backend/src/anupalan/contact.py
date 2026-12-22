"""Finds contact details for questions about personal data, by their wording."""

import re

from anupalan.contract import TextEvidence
from anupalan.crawler import Crawl, Purpose, Visit
from anupalan.quotes import has_negation, is_denied, one_line, text_evidence
from anupalan.wording import found, is_latin, pattern

_DATA_OFFICER = pattern(r"\b(data protection|(data )?privacy) officer\b", r"\bDPO\b")
# Other laws also ask for a grievance officer, so outside the privacy notice it may be someone for orders or content.
_GRIEVANCE_OFFICER = pattern(r"\bgrievance(s)?( redress(al)?)? officer\b")
_EMAIL = re.compile(r"\b[\w.+-]+@([\w-]+(?:\.[\w-]+)+)\b")
_DATA_MAILBOX = pattern(r"^(privacy|dpo|data[._-]?(protection|privacy))\b(?!.*no-?reply)")
_PHONE = re.compile(r"(?<!\d)\+?\d(?:[\s()-]{0,2}\d){9,12}(?!\d)")
_FREE_MAIL = {"gmail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "outlook.com", "hotmail.com", "rediffmail.com"}
_NEAR = 150

_SOMEONE_ELSES = pattern(r"^\s*(of|at|for)\b(?! (the|our) (company|website|site)\b)")
_JOB_ADVERT = pattern(r"\b(hiring|vacanc(y|ies)|careers?|cv|resume|apply)\b")
_DATA_WORDS = pattern("privacy", r"personal (data|information)", "data protection", "grievance", r"\bDPO\b")
_CONTACT_LINK = pattern(r"\bcontact", "grievance", r"\bsupport\b", r"\bhelp\b", r"customer (care|service)", "संपर्क|सहायता|शिकायत")


def _name(host: str) -> str:
    """The part of a host name that is most likely the company's: "rugs" in www.rugs.co.in."""
    return max(host.lower().split(":")[0].removeprefix("www.").split(".")[:-1] or [host], key=len)


def _own_addresses(page: str, site_host: str) -> list[re.Match[str]]:
    return [m for m in _EMAIL.finditer(page) if m[1].lower() in _FREE_MAIL or _name(m[1]) == _name(site_host)]


def find_data_contact(crawl: Crawl, notices: list[Visit]) -> TextEvidence | None:
    """An officer for personal data followed by an email address or phone number, or a mailbox named for privacy."""
    for page in notices + [page for page in crawl.own_pages if page not in notices]:
        text = one_line(page.text)
        addresses = _own_addresses(text, crawl.home.host)
        for address in addresses:
            if found(_DATA_MAILBOX, address[0]) and not is_denied(text, address.start()):
                return text_evidence(page, *address.span())
        officers = list(_DATA_OFFICER.finditer(text))
        if page in notices:
            officers += _GRIEVANCE_OFFICER.finditer(text)
        for officer in officers:
            for detail in addresses + list(_PHONE.finditer(text)):
                between = text[officer.end() : detail.start()]
                around = text[max(0, officer.start() - _NEAR) : detail.end()]
                if (
                    0 <= detail.start() - officer.end() <= _NEAR
                    and not is_denied(text, officer.start())
                    and not has_negation(between)
                    and not found(_SOMEONE_ELSES, between)
                    and not found(_JOB_ADVERT, around)
                ):
                    return text_evidence(page, officer.start(), detail.end())
    return None


def may_have_contact_elsewhere(crawl: Crawl, notices: list[Visit]) -> bool:
    """Whether a page other than the notice may say whom to ask about personal data."""
    if any(v.purpose == Purpose.form and not v.opened and not v.is_missing_status for v in crawl.visits):
        return True
    read = {address for v in crawl.visits if v.opened or v.is_missing_status for address in (v.url, v.final_url)}
    for page in crawl.own_pages:
        if any(found(_CONTACT_LINK, link.text) and link.url not in read for link in page.links):
            return True
        if page in notices:
            continue
        text = one_line(page.text)
        if page.purpose == Purpose.form and not is_latin(text):
            return True
        if found(_DATA_OFFICER, text) or found(_GRIEVANCE_OFFICER, text):
            return True
        for detail in list(_EMAIL.finditer(text)) + list(_PHONE.finditer(text)):
            if found(_DATA_WORDS, text[max(0, detail.start() - _NEAR) : detail.end() + _NEAR]):
                return True
    return False
