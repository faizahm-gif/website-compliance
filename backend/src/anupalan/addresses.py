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


def resolve_allowed(host: str, settings: Settings) -> list[str]:
    """The IP addresses to use for `host`, IPv4 first. Blocks on DNS.

    Raises PermissionError if any is on a private, loopback or link-local
    network, and OSError if the host doesn't resolve.
    """
    found = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    addresses = [ipaddress.ip_address(info[4][0]) for info in found]
    if host not in settings.allowed_local_hosts and not all(_is_public(address) for address in addresses):
        raise PermissionError(f"{host} is on a private network")
    return [str(address) for address in sorted(addresses, key=lambda address: address.version)]


def _is_public(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(address, ipaddress.IPv6Address):
        if address.is_site_local or int(address) < 2**32:  # The second is an outdated form that holds an IPv4 address.
            return False
        # These forms carry an IPv4 address, which is the one that gets reached.
        inner = address.ipv4_mapped or address.sixtofour
        if any(address in ipaddress.ip_network(prefix) for prefix in ("64:ff9b::/96", "::ffff:0:0:0/96")):
            inner = ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
        if inner:
            return _is_public(inner)
    return address.is_global and not address.is_multicast


def is_private(url: str, settings: Settings) -> bool:
    """Whether `url` leads to a private network. An address that doesn't resolve leads nowhere, so it isn't."""
    try:
        resolve_allowed(urlsplit(url).hostname or "", settings)
    except PermissionError:
        return True
    except (OSError, UnicodeError):
        pass
    return False
