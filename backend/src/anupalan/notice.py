"""Recognises privacy notices, and links to them, by their wording."""

import re
import unicodedata
from urllib.parse import unquote, urlsplit


def _pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile(unicodedata.normalize("NFC", "|".join(alternatives)), re.IGNORECASE)


# "Privacy", in English and in the scripts Indian sites use.
_PRIVACY = _pattern(
    "privacy",
    r"data[\s_-]?protection",
    "गोपनीय|निजता|प्राइवेसी",  # Hindi, Marathi
    "গোপনীয়তা|প্রাইভেসি",  # Bengali, Assamese
    "ગોપનીયતા",  # Gujarati
    "ਗੋਪਨੀਯਤਾ|ਪਰਦੇਦਾਰੀ|ਪ੍ਰਾਈਵੇਸੀ",  # Punjabi
    "ଗୋପନୀୟତା",  # Odia
    "தனியுரிமை",  # Tamil
    "గోప్యత",  # Telugu
    "ಗೌಪ್ಯತೆ",  # Kannada
    "സ്വകാര്യത",  # Malayalam
    "رازداری",  # Urdu
)
_ABOUT_PERSONAL_DATA = _pattern(
    r"personal (data|information|details)",
    r"information (that )?we (may )?collect",
    r"\b(your|you) (personal |own )?(data|information|details)\b",
    r"\b(collect|process|use|share|store)s? your (full )?(name|email|e-mail|phone|mobile|address|contact|location)\b",
)
_CONSENT_BANNER = _pattern(r"\byour privacy\b", r"privacy (preference|setting|choice|option)")
_LEADS_TO_POLICIES = _pattern("legal", "polic(y|ies)", "terms", "conditions", "disclaimer")
_LEADS_TO_FORM = _pattern(
    r"\b(sign[ -]?up|sign[ -]?in|log[ -]?in|register|create (an )?account|contact|enquir(y|e)|inquir(y|e)|checkout|subscribe|get in touch)\b"
)
_NOT_THE_REAL_PAGE = _pattern(
    "just a moment",
    "checking your browser",
    "verify (that )?you are (a )?human",
    "are you a robot",
    "access denied",
    "enable javascript",
    "under (maintenance|construction)",
)

# Services whose policy links appear on other people's sites, for example beside a captcha.
_VENDORS = ("google.com", "hcaptcha.com", "cloudflare.com", "facebook.com", "wordpress.org", "wordpress.com", "wix.com")


def _found(pattern: re.Pattern[str], text: str) -> bool:
    return bool(pattern.search(unicodedata.normalize("NFC", text)))


def mentions_privacy(link_text: str, url: str | None) -> bool:
    return _found(_PRIVACY, link_text) or _found(_PRIVACY, unquote(urlsplit(url or "").path))


def leads_to_policies(link_text: str, url: str | None) -> bool:
    return _found(_LEADS_TO_POLICIES, link_text) or _found(_LEADS_TO_POLICIES, urlsplit(url or "").path)


def leads_to_form(link_text: str) -> bool:
    return _found(_LEADS_TO_FORM, link_text)


def reads_as_notice(headings: list[str], text: str) -> bool:
    """Whether a page linked as a privacy notice looks like one, and not like an error page or a product.

    Its title or a heading has to say so, because a cookie banner can mention personal data on any page.
    """
    is_named = any(_found(_PRIVACY, heading) and not _found(_CONSENT_BANNER, heading) for heading in headings)
    return is_named and may_mention_personal_data(text)


def may_mention_personal_data(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if sum(not c.isascii() for c in letters) > 0.3 * len(letters):
        return True  # The wording below is English only.
    return _found(_ABOUT_PERSONAL_DATA, text)


def is_placeholder(text: str) -> bool:
    """Whether a page is a bot check or maintenance message in place of the site."""
    return len(text) < 1000 and _found(_NOT_THE_REAL_PAGE, text)


def _bare(host: str) -> str:
    return host.removeprefix("www.")


def same_site(host: str, other: str) -> bool:
    a, b = _bare(host), _bare(other)
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def is_vendor(host: str, site_host: str) -> bool:
    return not same_site(host, site_host) and any(same_site(host, vendor) for vendor in _VENDORS)


def names_site(text: str, site_host: str) -> bool:
    """Whether a policy hosted elsewhere mentions the site, so it isn't somebody else's."""
    labels = _bare(site_host).split(":")[0].split(".")
    name = max(labels[:-1] or labels, key=len)
    return re.sub(r"\W", "", name.lower()) in re.sub(r"\W", "", text.lower())
