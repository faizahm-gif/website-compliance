"""Visits a site's public pages in a real browser and returns what it saw."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import Page as BrowserPage
from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

from anupalan.addresses import is_allowed
from anupalan.notice import is_vendor, leads_to_policies, mentions_privacy, reads_as_notice, same_site
from anupalan.settings import Settings

# Links and buttons, including those inside open shadow roots.
COLLECT_LINKS = """
() => {
  const found = [];
  const collect = (root, inFooter) => {
    for (const el of root.querySelectorAll("*")) {
      const footer = inFooter || !!el.closest("footer, [role=contentinfo], [class*=footer i], [id*=footer i]");
      if (el.shadowRoot) collect(el.shadowRoot, footer);
      if (!el.matches("a, button, [role=button], [role=link]")) continue;
      const images = [...el.querySelectorAll("img[alt]")].map((img) => img.alt);
      const label = [el.innerText, el.getAttribute("aria-label"), el.title, ...images];
      found.push({ text: label.filter(Boolean).join(" ").trim(), url: el.href || "", inFooter: footer });
    }
  };
  collect(document, false);
  return found;
}
"""


@dataclass(frozen=True)
class Link:
    text: str
    url: str | None
    """Absolute and without its fragment. None for a button or a link with no web address."""
    in_footer: bool

    @property
    def is_notice(self) -> bool:
        return mentions_privacy(self.text, self.url)


@dataclass(frozen=True)
class Visit:
    """One attempt to open a page."""

    url: str
    """The address asked for."""
    final_url: str
    """Where redirects led."""
    label: str
    """How reports name the page: its path on the scanned site, or its full address elsewhere."""
    status: int | None
    """HTTP status, or None when no page was received."""
    text: str = ""
    links: list[Link] = field(default_factory=list)

    @property
    def host(self) -> str:
        return urlsplit(self.final_url).netloc

    @property
    def opened(self) -> bool:
        # Some single-page sites send status 404 with the right page, so a notice counts whatever its status.
        return self.status is not None and (self.status < 400 or self.is_missing_status and reads_as_notice(self.text))

    @property
    def is_missing_status(self) -> bool:
        return self.status in (404, 410)


@dataclass(frozen=True)
class Crawl:
    visits: list[Visit]
    unvisited: list[str]
    """Privacy and policy pages the page limit left out."""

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
    url = None
    try:
        if urlsplit(raw["url"]).scheme in ("http", "https"):
            url = urldefrag(raw["url"]).url
    except ValueError:
        pass  # Malformed, as in http://[your-domain]/, so there is nowhere to go.
    return Link(raw["text"], url, raw["inFooter"])


async def _read(page: BrowserPage) -> tuple[str, list[Link]]:
    """The page's text and links, once scripts have stopped changing the text."""
    previous = None
    for _ in range(10):
        text = await page.inner_text("body")
        if text and text == previous:
            break
        previous = text
        await page.wait_for_timeout(250)
    return text, [_link(raw) for raw in await page.evaluate(COLLECT_LINKS)]


async def _visit(page: BrowserPage, url: str, host: str | None, settings: Settings) -> Visit:
    """Open `url`. `host` is the scanned site's, or None for the home page, which decides it."""
    unopened = Visit(url, url, _label(url, host or urlsplit(url).netloc), None)
    if not await asyncio.to_thread(is_allowed, url, settings):
        return unopened
    try:
        response = await page.goto(url, wait_until="load", timeout=settings.page_timeout_seconds * 1000)
        try:
            await page.wait_for_load_state("networkidle", timeout=3000)
        except BrowserTimeout:
            pass  # Some pages never go quiet. Read what is there.
        text, links = await _read(page)
        if host is None and not any(link.is_notice for link in links):
            # Before believing that the home page has no notice, give a late or lazy footer time to appear.
            await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            await page.wait_for_timeout(settings.late_content_seconds * 1000)
            text, links = await _read(page)
        final = urldefrag(page.url).url
        label = _label(final, host or urlsplit(final).netloc)
        return Visit(url, final, label, response.status if response else None, text, links)
    except BrowserError:
        return unopened


class _Queue:
    """Pages still to visit: privacy links first, then pages that lead to policies, then the footer."""

    def __init__(self, home: str):
        self.notices, self.policies, self.footer = [home], [], []
        self._seen = {home}

    def add_from(self, visit: Visit, host: str) -> None:
        self._seen.add(visit.final_url)
        for link in visit.links:
            if not link.url or link.url in self._seen:
                continue
            link_host = urlsplit(link.url).netloc
            if link.is_notice:
                # A notice hosted elsewhere can still be the site's own.
                if is_vendor(link_host, host):
                    continue
                self.notices.append(link.url)
            elif not same_site(link_host, host):
                continue
            elif leads_to_policies(link.text, link.url):
                self.policies.append(link.url)
            elif link.in_footer:
                self.footer.append(link.url)
            else:
                continue
            self._seen.add(link.url)

    def next(self) -> str | None:
        queue = self.notices or self.policies or self.footer
        return queue.pop(0) if queue else None


async def crawl(url: str, settings: Settings, on_visit: Callable[[Visit], Awaitable[None]]) -> Crawl:
    home = urldefrag(url).url
    if not urlsplit(home).path:
        home += "/"
    host = None
    visits: list[Visit] = []
    queue = _Queue(home)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            while len(visits) < settings.max_pages and (address := queue.next()):
                visit = await _visit(page, address, host, settings)
                visits.append(visit)
                await on_visit(visit)
                host = host or visit.host
                # Links found on another site lead away from this one.
                if visit.opened and same_site(visit.host, host):
                    queue.add_from(visit, host)
        finally:
            await browser.close()
    return Crawl(visits, unvisited=queue.notices + queue.policies)
