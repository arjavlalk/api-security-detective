"""Target scope enforcement and SSRF / DNS-rebinding protection."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

from asd.exceptions import ScopeViolationError
from asd.models import HttpMethod

_DEFAULT_ALLOWED_METHODS = {HttpMethod.GET, HttpMethod.HEAD}
_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")
_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("fd00:ec2::254"),
}


class TargetScope(BaseModel):
    """Explicit authorization scope for controlled live testing."""

    model_config = ConfigDict(extra="forbid")

    allowed_hosts: list[str] = Field(min_length=1)
    allowed_path_prefixes: list[str] = Field(default_factory=lambda: ["/"])
    allowed_methods: set[HttpMethod] = Field(default_factory=lambda: set(_DEFAULT_ALLOWED_METHODS))
    allow_private_ips: bool = False


def is_blocked_ip(ip_str: str) -> bool:
    """Return True if an IP address is private, loopback, link-local, metadata, or reserved."""
    ip = ipaddress.ip_address(ip_str)
    if ip in _METADATA_IPS:
        return True
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NETWORK:
        return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def default_dns_resolver(hostname: str) -> list[str]:
    """Resolve a hostname to a deduplicated list of IP strings."""
    try:
        infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ScopeViolationError(f"DNS resolution failed for host {hostname!r}: {exc}") from exc

    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and isinstance(sockaddr[0], str) and sockaddr[0] not in ips:
            ips.append(sockaddr[0])
    if not ips:
        raise ScopeViolationError(f"No IP addresses resolved for host {hostname!r}.")
    return ips


def validate_target_url(
    url: str,
    scope: TargetScope,
    *,
    method: HttpMethod = HttpMethod.GET,
    dns_resolver: Callable[[str], list[str]] | None = None,
) -> tuple[str, list[str]]:
    """Validate URL scheme, host allowlist, path prefix, method, and resolved IPs."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ScopeViolationError(f"Unsupported URL scheme: {parsed.scheme!r}.")
    if parsed.username or parsed.password:
        raise ScopeViolationError("URLs containing embedded credentials are not permitted.")
    if not parsed.hostname:
        raise ScopeViolationError("Target URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    allowed_hosts = {h.lower() for h in scope.allowed_hosts}
    if hostname not in allowed_hosts:
        raise ScopeViolationError(f"Host {hostname!r} is outside the authorized target scope.")

    path = parsed.path or "/"
    if not any(path.startswith(prefix) for prefix in scope.allowed_path_prefixes):
        raise ScopeViolationError(f"Path {path!r} is outside the authorized path prefixes.")

    if method not in scope.allowed_methods:
        raise ScopeViolationError(
            f"HTTP method {method.value} is not permitted by the current target scope."
        )

    resolver = dns_resolver or default_dns_resolver
    resolved_ips = _resolve_and_check_ips(hostname, scope=scope, resolver=resolver)
    return url, resolved_ips


def validate_redirect_url(
    redirect_url: str,
    scope: TargetScope,
    *,
    dns_resolver: Callable[[str], list[str]] | None = None,
) -> tuple[str, list[str]]:
    """Validate an HTTP redirect destination against scope and SSRF protections."""
    return validate_target_url(
        redirect_url,
        scope,
        method=HttpMethod.GET,
        dns_resolver=dns_resolver,
    )


def _resolve_and_check_ips(
    hostname: str,
    *,
    scope: TargetScope,
    resolver: Callable[[str], list[str]],
) -> list[str]:
    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        ips = [hostname]
    except ValueError:
        ips = resolver(hostname)

    if not scope.allow_private_ips:
        for ip_str in ips:
            if is_blocked_ip(ip_str):
                raise ScopeViolationError(
                    f"Destination {hostname!r} resolved to blocked IP {ip_str!r}."
                )
    return ips
