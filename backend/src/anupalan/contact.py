"""Finds contact details for questions about personal data, by their wording."""

import re

from anupalan.contract import TextEvidence
from anupalan.crawler import Crawl, Purpose, Visit
from anupalan.notice import names_site, same_site
from anupalan.quotes import is_denied, one_line, text_evidence
from anupalan.wording import found, is_latin, pattern

_DATA_OFFICER = pattern(r"\b(data protection|(data )?privacy) officer\b", r"\bDPO\b")
# Other laws also ask for a grievance officer, so outside the privacy notice it may be someone for orders or content.
_GRIEVANCE_OFFICER = pattern(r"\bgrievance(s)?( redress(al)?)? officer\b")
_EMAIL = re.compile(r"\b[\w.+-]+@([\w-]+(?:\.[\w-]+)+)\b")
_DATA_MAILBOX = pattern(r"^(privacy|dpo|data[._-]?(protection|privacy))\b")
_PHONE = re.compile(r"(?<!\d)\+?\d(?:[\s()-]{0,2}\d){9,12}(?!\d)")
_FREE_MAIL = {"gmail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "outlook.com", "hotmail.com", "rediffmail.com"}
_NEAR = 150

_CONTACT_WORDS = pattern(r"\bcontact", r"\be-?mail", r"\b(tele)?phone", r"\bcall\b", r"\b(write|reach)\b", r"\baddress", "@", "grievance")
_DATA_WORDS = pattern("privacy", r"personal (data|information)", "data protection", "grievance", r"\bDPO\b")
_CONTACT_LINK = pattern(r"\bcontact", "grievance")


def _addresses(page: str, site_host: str) -> list[re.Match[str]]:
    """Email addresses that are likely the site's own, and not a supplier's."""
    return [m for m in _EMAIL.finditer(page) if m[1].lower() in _FREE_MAIL or names_site(m[1], site_host)]


def _own_pages(crawl: Crawl) -> list[Visit]:
    return [page for page in crawl.pages if same_site(page.host, crawl.home.host)]


def find_data_contact(crawl: Crawl, notices: list[Visit]) -> TextEvidence | None:
    """An officer for personal data beside an email address or phone number, or a mailbox named for privacy."""
    for page in notices + [page for page in _own_pages(crawl) if page not in notices]:
        text = one_line(page.text)
        addresses = _addresses(text, crawl.home.host)
        for address in addresses:
            if found(_DATA_MAILBOX, address[0]):
                return text_evidence(page, *address.span())
        details = addresses + list(_PHONE.finditer(text))
        officers = list(_DATA_OFFICER.finditer(text))
        if page in notices:
            officers += _GRIEVANCE_OFFICER.finditer(text)
        for officer in officers:
            if is_denied(text, officer.start()):
                continue
            for detail in details:
                if 0 <= detail.start() - officer.end() <= _NEAR:
                    return text_evidence(page, officer.start(), detail.end())
    return None


def mentions_contact(notices: list[Visit]) -> bool:
    """Whether the notice has anything that could be a contact, for the model to judge."""
    return any(found(_CONTACT_WORDS, notice.text) or _PHONE.search(notice.text) for notice in notices)


def may_have_contact_elsewhere(crawl: Crawl, notices: list[Visit]) -> bool:
    """Whether a page other than the notice may say whom to ask about personal data."""
    if any(v.purpose == Purpose.form and not v.opened and not v.is_missing_status for v in crawl.visits):
        return True
    for page in _own_pages(crawl):
        for link in page.links:
            is_visited = link.url and (crawl.visit_to(link.url) or any(link.url == v.final_url for v in crawl.visits))
            if found(_CONTACT_LINK, link.text) and not is_visited:
                return True
        if page in notices:
            continue
        if page.purpose == Purpose.form and not is_latin(page.text):
            return True
        text = one_line(page.text)
        for detail in list(_EMAIL.finditer(text)) + list(_PHONE.finditer(text)):
            if found(_DATA_WORDS, text[max(0, detail.start() - _NEAR) : detail.end() + _NEAR]):
                return True
    return False
