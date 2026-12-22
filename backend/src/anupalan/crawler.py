"""Visits a site's public pages in a real browser and returns what it saw."""

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import Page as BrowserPage
from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

from anupalan.addresses import is_allowed
from anupalan.settings import Settings

# "Privacy" in English and the major Indian languages, matched in link text and addresses.
NOTICE_LINK = re.compile(
    r"privacy|data[\s_-]?protection|गोपनीयता|গোপনীয়তা|ગોપનીયતા|தனியுரிமை|గోప్యత|ಗೌಪ್ಯತೆ|സ്വകാര്യത",
    re.IGNORECASE,
)

COLLECT_LINKS = """
() => [...document.querySelectorAll("a")].map((a) => ({
  text: (a.innerText || a.getAttribute("aria-label") || "").trim(),
  url: a.href,
  inFooter: !!a.closest("footer, [role=contentinfo], [class*=footer i], [id*=footer i]"),
}))
"""


@dataclass(frozen=True)
class Link:
    text: str
    url: str
    """Absolute and without its fragment. Empty when the link has no web address, such as a script button."""
    in_footer: bool

    @property
    def is_notice(self) -> bool:
        return bool(NOTICE_LINK.search(self.text) or NOTICE_LINK.search(urlsplit(self.url).path))


@dataclass(frozen=True)
class Visit:
    """One attempt to open a page."""

    url: str
    """The address asked for. A redirect may have led somewhere else."""
    label: str
    """How reports name the page: its path on the scanned site, or its full address elsewhere."""
    status: int | None
    """HTTP status, or None when no page was received."""
    text: str = ""
    links: list[Link] = field(default_factory=list)
    host: str = ""
    """The host the page came from, after redirects."""

    @property
    def opened(self) -> bool:
        return self.status is not None and self.status < 400


@dataclass(frozen=True)
class Evidence:
    """Everything one crawl collected."""

    visits: list[Visit]

    @property
    def home(self) -> Visit:
        return self.visits[0]

    @property
    def pages(self) -> list[Visit]:
        return [v for v in self.visits if v.opened]

    def visit_to(self, url: str) -> Visit | None:
        return next((v for v in self.visits if v.url == url), None)


def _label(url: str, host: str) -> str:
    parts = urlsplit(url)
    if parts.netloc != host:
        return url
    return (parts.path or "/") + (f"?{parts.query}" if parts.query else "")


def _link(raw: dict) -> Link:
    url = urldefrag(raw["url"] or "").url
    return Link(raw["text"], url if url.startswith(("http://", "https://")) else "", raw["inFooter"])


async def _visit(page: BrowserPage, url: str, host: str | None, settings: Settings) -> Visit:
    """Open `url`. `host` is the scanned site's, or None for the first page, which decides it."""
    unopened = Visit(url, _label(url, host or urlsplit(url).netloc), None)
    if not await asyncio.to_thread(is_allowed, url, settings):
        return unopened
    try:
        response = await page.goto(url, wait_until="load", timeout=settings.page_timeout_seconds * 1000)
        try:
            await page.wait_for_load_state("networkidle", timeout=3000)
        except BrowserTimeout:
            pass  # Some pages never go quiet. Read what is there.
        await _wait_for_stable_text(page)
        links = [_link(raw) for raw in await page.evaluate(COLLECT_LINKS)]
        final = urldefrag(page.url).url
        return Visit(
            url=url,
            label=_label(final, host or urlsplit(final).netloc),
            status=response.status if response else None,
            text=await page.inner_text("body"),
            links=links,
            host=urlsplit(final).netloc,
        )
    except BrowserError:
        return unopened


async def _wait_for_stable_text(page: BrowserPage) -> None:
    """Wait until the text stops changing, for pages that scripts fill in after loading."""
    previous = None
    for _ in range(10):
        text = await page.inner_text("body")
        if text and text == previous:
            return
        previous = text
        await page.wait_for_timeout(250)


async def crawl(url: str, settings: Settings, on_visit: Callable[[Visit], Awaitable[None]]) -> Evidence:
    """Visit `url`, then its privacy links, then footer links on the same site, up to the page limit."""
    home = urldefrag(url).url
    if not urlsplit(home).path:
        home += "/"
    host = None
    visits: list[Visit] = []
    notices, others = [home], []
    seen = {home}
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            while (notices or others) and len(visits) < settings.max_pages:
                visit = await _visit(page, (notices or others).pop(0), host, settings)
                visits.append(visit)
                await on_visit(visit)
                host = host or visit.host
                # A policy hosted elsewhere still counts, but links found there lead away from the site.
                if not visit.opened or visit.host != host:
                    continue
                for link in visit.links:
                    if not link.url or link.url in seen:
                        continue
                    if link.is_notice:
                        notices.append(link.url)
                    elif link.in_footer and urlsplit(link.url).netloc == host:
                        others.append(link.url)
                    else:
                        continue
                    seen.add(link.url)
        finally:
            await browser.close()
    return Evidence(visits)
