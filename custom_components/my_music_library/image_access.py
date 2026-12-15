"""Who may load our images, and where they may be fetched from.

Image key
---------
The two image views (thumb, image_proxy) are loaded by <img> tags, which cannot
send the Bearer token: they stay requires_auth = False, but answer only with an
image key. The key is a JWT signed with the key of the user's own Home Assistant
session (refresh token), the way Home Assistant signs a path (auth/sign_path):

- one per session: nobody shares it, and it ends with the session (logout,
  revoked token, deleted or disabled user);
- valid IMAGE_KEY_TTL, renewed by the card on its own (WS `image_key`);
- the same for a whole IMAGE_KEY_WINDOW, so the browser cache keeps working.

It replaces the single key of 4.22 (shared by every user, never renewed), whose
Store file is deleted at setup.

Public addresses only
---------------------
An image URL that is not Music Assistant's is fetched through a session of its
own whose DNS resolver drops every address that is not public (loopback,
private, link-local, CGNAT, multicast, reserved), at connection time, redirects
included: the proxy cannot reach the local network (cameras, routers…), whatever
the URL or the DNS answers.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import ipaddress
import socket
import time
from typing import Any

import aiohttp
from aiohttp.abc import AbstractResolver, ResolveResult
from aiohttp.resolver import ThreadedResolver
import jwt
from yarl import URL

from homeassistant.const import EVENT_HOMEASSISTANT_CLOSE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util.ssl import client_context

from .const import DOMAIN

IMAGE_KEY_PARAM = "k"
IMAGE_KEY_TTL = 24 * 3600  # seconds
IMAGE_KEY_WINDOW = 3600  # the key changes at most once an hour (browser cache)
_AUDIENCE = f"{DOMAIN}:images"

MAX_REDIRECTS = 5
FETCH_TIMEOUT = 10  # seconds

# 4.22's single key: deleted at setup
_LEGACY_KEY_STORE_KEY = f"{DOMAIN}_image_key"
_LEGACY_KEY_STORE_VERSION = 1

_SESSION_KEY = f"{DOMAIN}_public_image_session"

# Image key of the request being served (set by profiles.user_scoped), for the
# thumbnail URLs written into our API answers.
_request_key: ContextVar[str | None] = ContextVar("my_music_library_image_key", default=None)


# ── Image key ────────────────────────────────────────────────────────────────


def image_key_for(hass: HomeAssistant, refresh_token_id: str | None) -> tuple[str, int] | None:
    """Image key of a Home Assistant session, and when it ends (epoch seconds); None without a session."""
    if not refresh_token_id or (token := hass.auth.async_get_refresh_token(refresh_token_id)) is None:
        return None
    issued = int(time.time()) // IMAGE_KEY_WINDOW * IMAGE_KEY_WINDOW
    expires = issued + IMAGE_KEY_TTL + IMAGE_KEY_WINDOW
    key = jwt.encode(
        {"iss": token.id, "aud": _AUDIENCE, "iat": issued, "exp": expires},
        token.jwt_key,
        algorithm="HS256",
    )
    return key, expires


def image_key_valid(hass: HomeAssistant, key: str) -> bool:
    """True for an unexpired image key of a session that still exists, of an active user."""
    if not key:
        return False
    try:
        issuer = jwt.decode(key, options={"verify_signature": False}).get("iss")
        token = hass.auth.async_get_refresh_token(issuer) if isinstance(issuer, str) else None
        if token is None or not token.user.is_active:
            return False
        jwt.decode(
            key,
            token.jwt_key,
            algorithms=["HS256"],
            audience=_AUDIENCE,
            options={"require": ["exp", "iss", "aud"]},
        )
    except jwt.InvalidTokenError:
        return False
    return True


def current_image_key() -> str | None:
    """Image key of the request being served (None outside an authenticated view)."""
    return _request_key.get()


@contextmanager
def request_image_key(hass: HomeAssistant, refresh_token_id: str | None) -> Iterator[None]:
    """Run a view with the requesting session's image key (see current_image_key)."""
    found = image_key_for(hass, refresh_token_id)
    reset = _request_key.set(found[0] if found else None)
    try:
        yield
    finally:
        _request_key.reset(reset)


async def async_remove_legacy_key(hass: HomeAssistant) -> None:
    """Delete 4.22's single image key: every URL holding it stops working."""
    await Store(hass, _LEGACY_KEY_STORE_VERSION, _LEGACY_KEY_STORE_KEY, private=True).async_remove()


# ── Public addresses only ────────────────────────────────────────────────────


def is_public_address(value: str) -> bool:
    """True for a public IP address (not loopback, private, link-local, CGNAT, multicast, reserved)."""
    try:
        address = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address):
        # ::ffff:127.0.0.1, 64:ff9b::7f00:1… : judged by the IPv4 address inside
        if address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        elif address in ipaddress.ip_network("64:ff9b::/96"):
            address = ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
    return address.is_global and not address.is_multicast


class PublicResolver(AbstractResolver):
    """DNS resolver that only ever answers with public addresses."""

    def __init__(self, inner: AbstractResolver | None = None) -> None:
        self._inner = inner or ThreadedResolver()

    async def resolve(
        self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET
    ) -> list[ResolveResult]:
        hosts = [h for h in await self._inner.resolve(host, port, family) if is_public_address(h["host"])]
        if not hosts:
            raise OSError(f"{host}: no public address")
        return hosts

    async def close(self) -> None:
        await self._inner.close()


def public_session(hass: HomeAssistant) -> aiohttp.ClientSession:
    """Session for image URLs that are not Music Assistant's: public addresses only.

    The one exception to "homeassistant.helpers.aiohttp_client only": its sessions take no resolver of
    our own, and filtering the addresses before the request would leave the DNS answer of the connection
    itself unchecked (rebinding). Same TLS context as Home Assistant's sessions.
    """
    if (session := hass.data.get(_SESSION_KEY)) is not None and not session.closed:
        return session
    session = aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(resolver=PublicResolver(), ssl=client_context()),
        headers={"User-Agent": f"HomeAssistant/{DOMAIN}"},
    )
    hass.data[_SESSION_KEY] = session

    @callback
    def _close(_event: Event) -> None:
        hass.async_create_background_task(session.close(), f"{DOMAIN} close image session")

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, _close)
    return session


def _literal_address_allowed(url: URL) -> bool:
    """http(s) with a host; an IP address written in the URL must be public (no resolver for it)."""
    if url.scheme not in ("http", "https") or not url.host:
        return False
    try:
        ipaddress.ip_address(url.host.split("%", 1)[0])
    except ValueError:
        return True  # a name: the resolver of public_session judges its addresses
    return is_public_address(url.host)


async def fetch_public_image(
    hass: HomeAssistant,
    url: str,
    read: Callable[[aiohttp.ClientResponse], Awaitable[bytes | None]],
) -> tuple[bytes, str] | None:
    """Body and content type of an image at a public address; None on any failure.

    Redirects are followed here, each hop checked like the first URL.
    """
    session = public_session(hass)
    target = URL(url)
    for _ in range(MAX_REDIRECTS + 1):
        if not _literal_address_allowed(target):
            return None
        try:
            async with session.get(
                target,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=FETCH_TIMEOUT),
            ) as resp:
                if resp.status in (301, 302, 303, 307, 308):
                    if not (location := resp.headers.get("Location")):
                        return None
                    target = target.join(URL(location))
                    continue
                if resp.status != 200 or (body := await read(resp)) is None:
                    return None
                return body, resp.content_type
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError):
            return None
    return None


def same_origin(url: str, other: str | None) -> bool:
    """True when url is on the origin (scheme, host, port) of other."""
    if not other:
        return False
    try:
        first, second = URL(url), URL(other)
    except ValueError:
        return False
    return bool(first.host) and (first.scheme, first.host, first.port) == (second.scheme, second.host, second.port)


def keyed(url: str, key: Any) -> str:
    """URL with the image key parameter."""
    return f"{url}&{IMAGE_KEY_PARAM}={key}" if key else url
