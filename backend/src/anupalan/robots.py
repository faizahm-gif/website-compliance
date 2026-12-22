"""Reads robots.txt and decides which pages may be opened."""

from enum import Enum, auto
from urllib.parse import urlsplit

from playwright.async_api import APIRequestContext
from playwright.async_api import Error as BrowserError
from protego import Protego

from anupalan.settings import Settings

BOT_NAME = "AnupalanBot"
MAX_CRAWL_DELAY_SECONDS = 10


class Access(Enum):
    allowed = auto()
    disallowed = auto()
    unknown = auto()
    """robots.txt couldn't be fetched, so by RFC 9309 nothing on the host may be opened."""


class Robots:
    def __init__(self, request: APIRequestContext, settings: Settings):
        self._request = request
        self._settings = settings
        self._rules: dict[str, Protego | None] = {}

    def has_loaded(self, url: str) -> bool:
        return self._origin(url) in self._rules

    async def load(self, url: str) -> None:
        """Fetch the robots.txt of the host of `url`. Needed once per host before asking about its pages."""
        origin = self._origin(url)
        self._rules[origin] = await self._fetch(origin + "/robots.txt")

    def access(self, url: str) -> Access:
        rules = self._rules[self._origin(url)]
        if rules is None:
            return Access.unknown
        return Access.allowed if rules.can_fetch(url, BOT_NAME) else Access.disallowed

    def delay_seconds(self, url: str) -> float:
        rules = self._rules[self._origin(url)]
        asked = (rules.crawl_delay(BOT_NAME) if rules else None) or 0
        return max(self._settings.delay_seconds, min(asked, MAX_CRAWL_DELAY_SECONDS))

    async def _fetch(self, url: str) -> Protego | None:
        try:
            response = await self._request.get(url, timeout=self._settings.page_timeout_seconds * 1000)
            if response.status >= 500:
                return None
            # Any 4xx status means that there are no rules.
            return Protego.parse((await response.body()).decode("utf-8-sig", "replace") if response.ok else "")
        except BrowserError:
            return None

    @staticmethod
    def _origin(url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.scheme}://{parts.netloc}"
