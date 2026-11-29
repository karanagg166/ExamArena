"""Derive the real client IP without trusting spoofable headers by default.

``X-Forwarded-For`` is a list that every proxy *appends* to, so only the
entries added by proxies we control are trustworthy; anything to their left
was supplied by the client and can be forged. Two configurable modes:

* ``TRUSTED_PROXY_HOPS = N`` (default 0): exactly N trusted proxies sit in
  front of the app, so the client is the N-th entry from the right. With 0 the
  header is ignored and the TCP peer is used. Render runs one load balancer in
  front of a web service, so production sets ``TRUSTED_PROXY_HOPS=1``.
* ``TRUSTED_PROXY_CIDRS``: optional allow-list. The forwarded chain is only
  honoured when the TCP peer is inside it, and trusted addresses are skipped
  while walking the chain right-to-left.

Every candidate must parse as an IP address; garbage falls back to the peer.
"""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Iterable
from functools import lru_cache

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


@lru_cache(maxsize=16)
def parse_cidrs(raw: str) -> tuple[IPNetwork, ...]:
    networks: list[IPNetwork] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            networks.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            # A typo must not 500 every request; it just trusts nothing extra.
            logging.getLogger("exam_arena.client_ip").warning(
                "ignoring invalid TRUSTED_PROXY_CIDRS entry %r", part
            )
    return tuple(networks)


def _valid_ip(value: str) -> str | None:
    candidate = value.strip()
    # Strip a port from "1.2.3.4:5678" (IPv6 with ports uses brackets).
    if candidate.startswith("[") and "]" in candidate:
        candidate = candidate[1 : candidate.index("]")]
    elif candidate.count(":") == 1:
        candidate = candidate.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _in_networks(ip: str, networks: Iterable[IPNetwork]) -> bool:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(address in network for network in networks)


def resolve_client_ip(
    peer: str | None,
    forwarded_for: str | None,
    *,
    trusted_hops: int,
    trusted_cidrs: str = "",
) -> str:
    """Return the best-known client IP for rate limiting and audit logs."""
    peer_ip = _valid_ip(peer) if peer else None
    fallback = peer_ip or "unknown"
    if not forwarded_for or (trusted_hops <= 0 and not trusted_cidrs):
        return fallback

    networks = parse_cidrs(trusted_cidrs) if trusted_cidrs else ()
    if networks and (peer_ip is None or not _in_networks(peer_ip, networks)):
        # The request did not come through a proxy we trust.
        return fallback

    chain = [entry for entry in forwarded_for.split(",") if entry.strip()]
    if networks:
        for entry in reversed(chain):
            ip = _valid_ip(entry)
            if ip is None:
                return fallback
            if not _in_networks(ip, networks):
                return ip
        return fallback

    if len(chain) < trusted_hops:
        # Fewer entries than proxies: the header was not built by our chain.
        return fallback
    return _valid_ip(chain[-trusted_hops]) or fallback


def default_trusted_hops() -> int:
    """Explicit setting wins; Vercel's edge rewrites XFF to the client IP."""
    import os

    from app.core.config import settings

    if settings.TRUSTED_PROXY_HOPS is not None:
        return max(0, settings.TRUSTED_PROXY_HOPS)
    return 1 if os.getenv("VERCEL") else 0


def client_ip_from_scope(peer: str | None, headers) -> str:
    from app.core.config import settings

    return resolve_client_ip(
        peer,
        headers.get("x-forwarded-for"),
        trusted_hops=default_trusted_hops(),
        trusted_cidrs=settings.TRUSTED_PROXY_CIDRS,
    )
