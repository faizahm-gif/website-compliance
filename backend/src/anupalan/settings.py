from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    max_pages: int = 10
    max_running_scans: int = 2
    delay_seconds: float = 1
    """Pause between requests for pages. A longer Crawl-delay in robots.txt wins."""
    page_timeout_seconds: float = 15
    visit_timeout_seconds: float = 45
    """Limit for one page in total. A page's own scripts can hang the browser after it has loaded."""
    late_content_seconds: float = 3
    allowed_local_hosts: frozenset[str] = frozenset()
    """Hosts a scan may reach although they are on a private network. Only for tests against fixture sites."""
