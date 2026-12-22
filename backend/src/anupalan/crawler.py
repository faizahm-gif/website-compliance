"""Visits a site's public pages in a real browser and returns what it saw."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from urllib.parse import urldefrag, urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import Page as BrowserPage
from playwright.async_api import Request as BrowserRequest
from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

from anupalan.notice import is_vendor, leads_to_policies, mentions_privacy, reads_as_notice, same_site
from anupalan.proxy import filtering_proxy
from anupalan.robots import BOT_NAME, Access, Robots
from anupalan.settings import Settings

USER_AGENT = f"Mozilla/5.0 (compatible; {BOT_NAME}/0.1)"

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
    disallowed: bool = False
    """robots.txt rules the page out, so it was not opened."""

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
class Cookie:
    """Recorded without its value, which could identify a visitor."""

    name: str
    domain: str


@dataclass(frozen=True)
class Request:
    url: str
    kind: str
    """What the browser wanted it for, such as "script" or "image"."""


@dataclass(frozen=True)
class Crawl:
    visits: list[Visit]
    unvisited: list[str]
    """Privacy and policy pages the page limit left out."""
    cookies: list[Cookie]
    requests: list[Request]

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


class _Queue:
    """Pages still to visit: privacy links first, then pages that lead to policies, then the footer."""

    def __init__(self, home: str):
        self._start = [home]
        self.notices, self.policies, self.footer = [], [], []
        self._seen = {home}
        self._opened_as_notice: set[str] = set()

    def add_from(self, visit: Visit, host: str) -> None:
        self._seen.add(visit.final_url)
        for link in visit.links:
            if not link.url or link.url in self._seen:
                continue
            link_host = urlsplit(link.url).netloc
            if link.is_notice:
                if not same_site(link_host, host) and not self._may_be_own_notice(visit, link, link_host, host):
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
        if self._start:
            return self._start.pop()
        if self.notices:
            address = self.notices.pop(0)
            self._opened_as_notice.add(address)
            return address
        queue = self.policies or self.footer
        return queue.pop(0) if queue else None

    def _may_be_own_notice(self, visit: Visit, link: Link, link_host: str, host: str) -> bool:
        """Whether to follow a privacy link to another host, where a site may keep its own notice.

        A notice links to its suppliers' policies, and an advert may have "privacy" only in its address.
        """
        return visit.url not in self._opened_as_notice and mentions_privacy(link.text, None) and not is_vendor(link_host, host)


class _Crawler:
    """One crawl's browser page, and what it has recorded."""

    def __init__(self, page: BrowserPage, robots: Robots, settings: Settings):
        self._page = page
        self._robots = robots
        self._settings = settings
        self._last_request: float | None = None
        self.host: str | None = None
        """The scanned site's host, decided by where the home page's redirects lead."""
        self.requests: list[Request] = []
        page.on("request", self._on_request)

    def _on_request(self, request: BrowserRequest) -> None:
        if request.url.startswith(("http://", "https://")):
            self.requests.append(Request(request.url, request.resource_type))

    async def visit(self, url: str) -> Visit:
        first = self.host is None
        host = self.host or urlsplit(url).netloc
        unopened = Visit(url, url, _label(url, host), None)
        if not self._robots.has_read(url):
            await self._pause(self._settings.delay_seconds)
            await self._robots.access(url)
            self._last_request = time.monotonic()
        access = await self._robots.access(url)
        if access != Access.allowed:
            return replace(unopened, disallowed=access == Access.disallowed)

        await self._pause(await self._robots.delay_seconds(url))
        try:
            visit = await self._open(url, host, first)
        except BrowserError:
            return unopened
        finally:
            self._last_request = time.monotonic()
        # A redirect may have led to a host with rules of its own.
        if visit.host != urlsplit(url).netloc and await self._robots.access(visit.final_url) == Access.disallowed:
            return replace(unopened, disallowed=True)
        self.host = self.host or visit.host
        return visit

    async def _pause(self, seconds: float) -> None:
        if self._last_request is not None:
            await asyncio.sleep(max(0, self._last_request + seconds - time.monotonic()))

    async def _open(self, url: str, host: str, first: bool) -> Visit:
        page = self._page
        response = await page.goto(url, wait_until="load", timeout=self._settings.page_timeout_seconds * 1000)
        try:
            await page.wait_for_load_state("networkidle", timeout=3000)
        except BrowserTimeout:
            pass  # Some pages never go quiet. Read what is there.
        text, links = await _read(page)
        if first and not any(link.is_notice for link in links):
            # Before believing that the home page has no notice, give a late or lazy footer time to appear.
            await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            await page.wait_for_timeout(self._settings.late_content_seconds * 1000)
            text, links = await _read(page)
        final = urldefrag(page.url).url
        label = _label(final, urlsplit(final).netloc if first else host)
        return Visit(url, final, label, response.status if response else None, text, links)


async def crawl(url: str, settings: Settings, on_visit: Callable[[Visit], Awaitable[None]]) -> Crawl:
    home = urldefrag(url).url
    if not urlsplit(home).path:
        home += "/"
    visits: list[Visit] = []
    queue = _Queue(home)
    async with filtering_proxy(settings) as proxy, async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            proxy={"server": proxy},
            # WebRTC could otherwise open connections that go around the proxy.
            args=["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
        )
        try:
            context = await browser.new_context(user_agent=USER_AGENT, service_workers="block")
            crawler = _Crawler(await context.new_page(), Robots(context.request, settings), settings)
            # Pages that robots.txt rules out are never requested, so they don't use up the limit.
            while sum(not v.disallowed for v in visits) < settings.max_pages and (address := queue.next()):
                visit = await crawler.visit(address)
                visits.append(visit)
                await on_visit(visit)
                # Links found on another site lead away from this one.
                if visit.opened and crawler.host and same_site(visit.host, crawler.host):
                    queue.add_from(visit, crawler.host)
            cookies = [Cookie(c["name"], c["domain"]) for c in await context.cookies()]
        finally:
            await browser.close()
    return Crawl(visits, queue.notices + queue.policies, cookies, crawler.requests)
