"""Visits a site's public pages in a real browser and returns what it saw."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from enum import StrEnum
from urllib.parse import urldefrag, urlsplit

from playwright.async_api import BrowserContext, CDPSession
from playwright.async_api import Error as BrowserError
from playwright.async_api import Page as BrowserPage
from playwright.async_api import Request as BrowserRequest
from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

from anupalan.forms import COLLECT_FORMS, HAS_EMBEDDED_FORM, PREVENT_SUBMITTING, Form, leads_to_form
from anupalan.notice import is_vendor, leads_to_policies, mentions_personal_data, mentions_privacy, reads_as_notice, same_site
from anupalan.proxy import filtering_proxy
from anupalan.robots import BOT_NAME, Access, Robots
from anupalan.settings import Settings

logger = logging.getLogger(__name__)

MAX_FORM_PAGES = 3
"""Leaves room for the other pages, one of which may link to the privacy notice."""

USER_AGENT = f"Mozilla/5.0 (compatible; {BOT_NAME}/0.1)"

# Links and buttons, including those inside open shadow roots.
COLLECT_LINKS = """
() => {
  const found = [];
  const collect = (root, inFooter) => {
    for (const el of root.querySelectorAll("*")) {
      // A form with a field named "matches" or "closest" hides those functions. It is not a link.
      if (el instanceof HTMLFormElement) continue;
      const footer = inFooter || !!el.closest("footer, [role=contentinfo], [class*=footer i], [id*=footer i]");
      if (el.shadowRoot) collect(el.shadowRoot, footer);
      if (!el.matches("a, button, [role=button], [role=link]")) continue;
      const images = [...el.querySelectorAll("img[alt]")].map((img) => img.alt);
      const label = [el.innerText, el.getAttribute("aria-label"), el.title, ...images];
      const text = label.filter((part) => typeof part === "string").join(" ").trim();
      // In an SVG, href is an object.
      found.push({ text, url: typeof el.href === "string" ? el.href : "", inFooter: footer });
    }
  };
  collect(document, false);
  return found;
}
"""


COLLECT_HEADINGS = """
() => {
  const shown = [...document.querySelectorAll("h1, h2")].filter((h) => h.checkVisibility({ visibilityProperty: true }));
  return [document.title, ...shown.map((h) => h.innerText)];
}
"""


# The text of collapsed sections, which `innerText` leaves out. Menus and pop-ups aren't part of a page's own text.
COLLECT_HIDDEN_TEXT = """
() => {
  const skipped = "script, style, noscript, template, nav, header, footer, dialog, [role=dialog], [role=navigation]";
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const hidden = [];
  while (walker.nextNode()) {
    const el = walker.currentNode.parentElement;
    if (!el.closest(skipped) && !el.checkVisibility({ visibilityProperty: true })) hidden.push(walker.currentNode.data);
  }
  return hidden.join(" ");
}
"""


class Purpose(StrEnum):
    """Why a page is visited, in the order that pages are visited."""

    home = "home"
    notice = "notice"
    policies = "policies"
    """A page likely to link to the notice, such as "Legal" or "Terms"."""
    form = "form"
    """A page likely to ask for personal data, such as "Sign up" or "Contact"."""
    footer = "footer"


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
class Content:
    headings: list[str] = field(default_factory=list)
    """The title and main headings."""
    text: str = ""
    links: list[Link] = field(default_factory=list)
    forms: list[Form] = field(default_factory=list)
    has_embedded_form: bool = False
    """A form from another service, which can't be read."""
    hides_personal_data_text: bool = False
    """A collapsed section says something about personal data, which `text` leaves out."""


@dataclass(frozen=True)
class Visit:
    """One attempt to open a page."""

    url: str
    """The address asked for."""
    final_url: str
    """Where redirects led."""
    label: str
    """How reports name the page: its path on the scanned site, or its full address elsewhere."""
    purpose: Purpose
    status: int | None
    """HTTP status, or None when no page was received."""
    content: Content = Content()
    disallowed: bool = False
    """robots.txt rules the page out, so it was not opened."""

    @property
    def host(self) -> str:
        return urlsplit(self.final_url).netloc

    @property
    def text(self) -> str:
        return self.content.text

    @property
    def links(self) -> list[Link]:
        return self.content.links

    @property
    def reads_as_notice(self) -> bool:
        return reads_as_notice(self.content.headings, self.content.text)

    @property
    def opened(self) -> bool:
        # Some single-page sites send status 404 with the right page, so a notice counts whatever its status.
        return self.status is not None and (self.status < 400 or self.is_missing_status and self.reads_as_notice)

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
    unvisited_policies: list[str]
    """Privacy and policy pages that weren't opened: over the page limit, or on another host."""
    cookies: list[Cookie]
    requests: list[Request]

    @property
    def home(self) -> Visit:
        return self.visits[0]

    @property
    def pages(self) -> list[Visit]:
        return [v for v in self.visits if v.opened]

    @property
    def own_pages(self) -> list[Visit]:
        return [page for page in self.pages if same_site(page.host, self.home.host)]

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
    return Link(_clean(raw["text"]), url, raw["inFooter"])


def _clean(text: str) -> str:
    """Drop what Postgres can't store: NUL characters and halves of characters."""
    return text.replace("\0", "").encode("utf-8", "ignore").decode()


def _clean_all(value):
    """`_clean` every text in lists and dictionaries from the browser."""
    if isinstance(value, str):
        return _clean(value)
    if isinstance(value, list):
        return [_clean_all(item) for item in value]
    if isinstance(value, dict):
        return {key: _clean_all(item) for key, item in value.items()}
    return value


async def _read(page: BrowserPage) -> Content:
    """What the page shows, once scripts have stopped changing the text."""
    previous = None
    for _ in range(10):
        text = await page.inner_text("body")
        if text and text == previous:
            break
        previous = text
        await page.wait_for_timeout(250)
    return Content(
        headings=[_clean(heading) for heading in await page.evaluate(COLLECT_HEADINGS)],
        text=_clean(text),
        links=[_link(raw) for raw in await page.evaluate(COLLECT_LINKS)],
        forms=[Form.read(raw) for raw in _clean_all(await page.evaluate(COLLECT_FORMS))],
        has_embedded_form=await page.evaluate(HAS_EMBEDDED_FORM),
        hides_personal_data_text=mentions_personal_data(await page.evaluate(COLLECT_HIDDEN_TEXT)),
    )


class _Queue:
    """Pages still to visit: privacy links first, then pages that lead to policies, then forms, then the footer."""

    def __init__(self, home: str):
        self._waiting: dict[Purpose, list[str]] = {purpose: [] for purpose in Purpose}
        self._waiting[Purpose.home].append(home)
        self._seen = {home}
        self._policies_elsewhere: list[str] = []
        self._form_pages = 0

    def add_from(self, visit: Visit, host: str) -> None:
        self._seen.add(visit.final_url)
        for link in visit.links:
            if not link.url or link.url in self._seen:
                continue
            purpose = self._purpose(link, visit, host)
            if purpose:
                self._waiting[purpose].append(link.url)
                self._seen.add(link.url)

    def _purpose(self, link: Link, visit: Visit, host: str) -> Purpose | None:
        link_host = urlsplit(link.url).netloc
        if same_site(link_host, host):
            if link.is_notice:
                return Purpose.notice
            if leads_to_policies(link.text, link.url):
                return Purpose.policies
            if self._form_pages < MAX_FORM_PAGES and leads_to_form(link.text, link.url):
                self._form_pages += 1
                return Purpose.form
            return Purpose.footer if link.in_footer else None
        # A site may keep its policies on another host. But a notice links to its suppliers' policies,
        # and an advert may have "privacy" only in its address.
        if visit.purpose == Purpose.notice or is_vendor(link_host, host):
            return None
        if mentions_privacy(link.text, None):
            return Purpose.notice
        if leads_to_policies(link.text, None):
            self._policies_elsewhere.append(link.url)
        return None

    def next(self) -> tuple[Purpose, str] | None:
        for purpose, addresses in self._waiting.items():
            if addresses:
                return purpose, addresses.pop(0)
        return None

    def unvisited_policies(self) -> list[str]:
        return self._waiting[Purpose.notice] + self._waiting[Purpose.policies] + self._policies_elsewhere


class _Crawler:
    """One crawl's browser, and what it has recorded."""

    def __init__(self, context: BrowserContext, settings: Settings):
        self._context = context
        self._robots = Robots(context.request, settings)
        self._settings = settings
        self._page: BrowserPage | None = None
        self._last_request: float | None = None
        self._refused: Access | None = None
        """Why the current visit was stopped at a redirect, if it was."""
        self.host: str | None = None
        """The scanned site's host, decided by where the home page's redirects lead."""
        self.pages_requested = 0
        self.requests: list[Request] = []
        context.on("request", self._on_request)

    def _on_request(self, request: BrowserRequest) -> None:
        if request.url.startswith(("http://", "https://")):
            self.requests.append(Request(request.url, request.resource_type))

    async def visit(self, purpose: Purpose, url: str) -> Visit:
        host = self.host or urlsplit(url).netloc
        unopened = Visit(url, url, _label(url, host), purpose, None)
        access = await self._access(url)
        if access != Access.allowed:
            return replace(unopened, disallowed=access == Access.disallowed)

        await self._pause(self._robots.delay_seconds(url))
        self.pages_requested += 1
        self._last_request = time.monotonic()
        self._refused = None
        visit = None
        try:
            async with asyncio.timeout(self._settings.visit_timeout_seconds):
                visit = await self._open(purpose, url, host)
        except BrowserError as error:
            # Usually the site's doing, but a mistake in the scripts above would look the same.
            logger.warning("Could not read %s: %s", url, error.message.splitlines()[0])
        except TimeoutError:
            self._page = None  # It may never answer again. The browser closes it at the end of the crawl.
        finally:
            self._last_request = time.monotonic()
        if self._refused:
            return replace(unopened, disallowed=self._refused == Access.disallowed)
        if not visit:
            return unopened
        # Scripts can change a page's address without a request.
        access = await self._access(visit.final_url)
        if access != Access.allowed:
            return replace(unopened, disallowed=access == Access.disallowed)
        self.host = self.host or visit.host
        return visit

    async def _access(self, url: str) -> Access:
        if not self._robots.has_loaded(url):
            await self._pause(self._settings.delay_seconds)
            await self._robots.load(url)
            self._last_request = time.monotonic()
        return self._robots.access(url)

    async def _pause(self, seconds: float) -> None:
        if self._last_request is not None:
            await asyncio.sleep(max(0, self._last_request + seconds - time.monotonic()))

    async def _new_page(self) -> BrowserPage:
        """A page that asks robots.txt before every step of a redirect. Playwright's own routing skips those."""
        page = await self._context.new_page()
        devtools = await self._context.new_cdp_session(page)
        main_frame = (await devtools.send("Page.getFrameTree"))["frameTree"]["frame"]["id"]

        async def on_document(event: dict) -> None:
            request = {"requestId": event["requestId"]}
            if event["request"]["method"] != "GET":
                # The page is submitting a form by itself. Stay on the page.
                await self._stop(devtools, request, "Aborted")
                return
            access = Access.allowed
            if event["frameId"] == main_frame:
                access = await self._access(urldefrag(event["request"]["url"]).url)
            if access != Access.allowed:
                self._refused = access
                await self._stop(devtools, request, "BlockedByClient")
                return
            try:
                await devtools.send("Fetch.continueRequest", request)
            except BrowserError:
                pass  # The page has moved on or closed.

        devtools.on("Fetch.requestPaused", on_document)
        await devtools.send("Fetch.enable", {"patterns": [{"resourceType": "Document", "requestStage": "Request"}]})
        return page

    @staticmethod
    async def _stop(devtools: CDPSession, request: dict, reason: str) -> None:
        try:
            await devtools.send("Fetch.failRequest", request | {"errorReason": reason})
        except BrowserError:
            pass  # The page has moved on or closed.

    async def _open(self, purpose: Purpose, url: str, host: str) -> Visit:
        page = self._page = self._page or await self._new_page()
        response = await page.goto(url, wait_until="load", timeout=self._settings.page_timeout_seconds * 1000)
        try:
            await page.wait_for_load_state("networkidle", timeout=3000)
        except BrowserTimeout:
            pass  # Some pages never go quiet. Read what is there.
        content = await _read(page)
        if purpose == Purpose.home and not any(link.is_notice for link in content.links):
            # Before believing that the home page has no notice, give a late or lazy footer time to appear.
            await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            await page.wait_for_timeout(self._settings.late_content_seconds * 1000)
            content = await _read(page)
        final = urldefrag(page.url).url
        label = _label(final, urlsplit(final).netloc if purpose == Purpose.home else host)
        return Visit(url, final, label, purpose, response.status if response else None, content)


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
            await context.add_init_script(PREVENT_SUBMITTING)
            crawler = _Crawler(context, settings)
            while crawler.pages_requested < settings.max_pages and (following := queue.next()):
                visit = await crawler.visit(*following)
                visits.append(visit)
                await on_visit(visit)
                # Links found on another site lead away from this one.
                if visit.opened and crawler.host and same_site(visit.host, crawler.host):
                    queue.add_from(visit, crawler.host)
            cookies = [Cookie(_clean(c["name"]), c["domain"]) for c in await context.cookies()]
        finally:
            await browser.close()
    return Crawl(visits, queue.unvisited_policies(), cookies, crawler.requests)
