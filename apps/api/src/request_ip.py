"""The address a request came from, for rate limits and logs.

Behind nginx on the same machine, the peer is 127.0.0.1 and the caller's
address is in the headers nginx sets. Only the parts nginx wrote are used:
X-Real-IP, or the LAST X-Forwarded-For entry (nginx appends the address it
saw). The first entry is whatever the client sent, so trusting it let
anyone pick a fresh address per request and skip every limit.
"""
from __future__ import annotations

import ipaddress


def client_ip(request) -> str:
    """The caller's address. Behind a proxy on this machine (nginx), the
    address nginx saw: X-Real-IP, or the last X-Forwarded-For entry, which
    nginx appends. The first entry is whatever the client sent, so it is
    never trusted."""
    peer = request.client.host if getattr(request, "client", None) else ""
    try:
        behind_proxy = ipaddress.ip_address(peer).is_loopback
    except ValueError:
        behind_proxy = False
    if behind_proxy:
        real = (request.headers.get("x-real-ip") or "").strip()
        if real:
            return real
        forwarded = [p.strip() for p in (request.headers.get("x-forwarded-for") or "").split(",") if p.strip()]
        if forwarded:
            return forwarded[-1]
    return peer or "unknown"
