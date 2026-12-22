"""Decides which addresses a scan may visit."""

import ipaddress
import re
import socket
from urllib.parse import urlsplit

from anupalan.settings import Settings


def invalid_reason(url: str) -> str | None:
    """Why `url` is not a web address that can be scanned, or None if it is."""
    try:
        parts = urlsplit(url)
        parts.port  # Raises ValueError when out of range.
    except ValueError:
        return "Enter a valid web address."
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "Enter a full web address starting with http:// or https://."
    if ":" not in parts.hostname and not _is_host_name(parts.hostname):  # A colon means an IPv6 address.
        return "Enter a valid web address."
    if parts.username or parts.password:
        return "Leave the user name and password out of the address."
    return None


def _is_host_name(host: str) -> bool:
    try:
        ascii_host = host.encode("idna").decode()
    except UnicodeError:
        return False
    return all(re.fullmatch(r"[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?", label) for label in ascii_host.rstrip(".").split("."))


def is_allowed(url: str, settings: Settings) -> bool:
    """False for addresses on private, loopback or link-local networks. Blocks on DNS."""
    if settings.allow_local_sites:
        return True
    try:
        found = socket.getaddrinfo(urlsplit(url).hostname, None, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        return True  # It doesn't resolve, so there is nothing to protect. The scan reports it as unreachable.
    return all(ipaddress.ip_address(address[4][0]).is_global for address in found)
