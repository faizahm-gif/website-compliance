from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    max_pages: int = 10
    page_timeout_seconds: float = 15
    late_content_seconds: float = 3
    allow_local_sites: bool = False
    """Lets a scan reach private and loopback addresses. Only for tests against fixture sites."""
