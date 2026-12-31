"""Profile chosen per output (4.25.2), shared by every card and every user.

The output panel shows "- Profile XYZ" on each group leader. The choice is kept
here (Store), not in the browser, so every tablet and phone sees the same one.

Each user only ever sees, or plays under, a profile they may use: the list sent
to a card (`output_profiles/subscribe`) keeps the outputs that user may use and
the profiles they may use; anything else is left out, and their card falls back
on its own default for that output. A user may only store a profile they may use,
on an output they may use (`output_profiles/set`).
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import voluptuous as vol
from homeassistant.components.websocket_api import (
    ActiveConnection,
    async_response,
    event_message,
    websocket_command,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .profiles import (
    PlayerNotAllowed,
    ProfileSwitchDenied,
    check_players,
    resolve_profile,
    usable_profiles,
)

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}_output_profiles"
STORE_VERSION = 1
MAX_OUTPUTS = 500

WS_OUTPUT_PROFILES_SUBSCRIBE = f"{DOMAIN}/output_profiles/subscribe"
WS_OUTPUT_PROFILES_SET = f"{DOMAIN}/output_profiles/set"

SIGNAL_CHANGED = f"{DOMAIN}_output_profiles_changed"

ERR_NOT_LOADED = "not_loaded"
ERR_NOT_ALLOWED = "not_allowed"
ERR_TOO_MANY = "too_many_outputs"


class OutputProfiles:
    """entity_id → profile (subentry id), stored for the whole Home Assistant instance."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.outputs: dict[str, str] = {}

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        outputs = stored.get("outputs", {})
        self.outputs = {
            eid: pid
            for eid, pid in (outputs.items() if isinstance(outputs, dict) else ())
            if isinstance(eid, str) and eid.startswith("media_player.") and isinstance(pid, str) and pid
        }

    @callback
    def _async_save(self) -> None:
        self._store.async_delay_save(lambda: {"outputs": self.outputs}, 1)

    @callback
    def async_set(self, entity_id: str, profile_id: str | None) -> None:
        """Store (or, with None, forget) the profile of an output and tell every card."""
        if profile_id:
            if self.outputs.get(entity_id) == profile_id:
                return
            if entity_id not in self.outputs and len(self.outputs) >= MAX_OUTPUTS:
                raise ValueError(ERR_TOO_MANY)
            self.outputs[entity_id] = profile_id
        elif self.outputs.pop(entity_id, None) is None:
            return
        self._async_save()
        async_dispatcher_send(self.hass, SIGNAL_CHANGED)

    def visible_to(self, user_id: str | None) -> dict[str, str]:
        """The choices `user_id` may see: their profiles, on their outputs."""
        usable = {p["id"] for p in usable_profiles(self.hass, user_id) or []}
        visible: dict[str, str] = {}
        for eid, pid in self.outputs.items():
            if pid not in usable:
                continue
            try:
                check_players(self.hass, user_id, [eid])
            except PlayerNotAllowed:
                continue
            visible[eid] = pid
        return visible

    async def async_remove_store(self) -> None:
        """The config entry is deleted: drop the Store file too."""
        self.outputs = {}
        await self._store.async_remove()


def get_output_profiles(hass: HomeAssistant) -> OutputProfiles | None:
    return hass.data.get(DOMAIN, {}).get("output_profiles")


@websocket_command({vol.Required("type"): WS_OUTPUT_PROFILES_SUBSCRIBE})
@callback
def ws_output_profiles_subscribe(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Stream `{outputs}` (entity_id → profile id, this user's view): now, then on every change."""
    user_id = connection.user.id if connection.user else None

    @callback
    def _forward() -> None:
        manager = get_output_profiles(hass)
        outputs = manager.visible_to(user_id) if manager else {}
        connection.send_message(event_message(msg["id"], {"outputs": outputs}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_CHANGED, _forward)
    connection.send_result(msg["id"])
    _forward()


@websocket_command(
    {
        vol.Required("type"): WS_OUTPUT_PROFILES_SET,
        vol.Required("entity_id"): vol.All(str, vol.Match(r"^media_player\.[a-z0-9_]+$")),
        vol.Required("profile_id"): vol.Any(None, vol.All(str, vol.Length(min=1, max=64))),
    }
)
@async_response
async def ws_output_profiles_set(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Store the profile of an output (None: forget it). Only a profile, and an output, this user may use."""
    if (manager := get_output_profiles(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "My Music Library is not loaded")
        return
    user_id = connection.user.id if connection.user else None
    entity_id = msg["entity_id"]
    profile_id = msg["profile_id"]
    try:
        check_players(hass, user_id, [entity_id])
        if profile_id is not None:
            resolve_profile(hass, user_id, profile_id)
        elif (current := manager.outputs.get(entity_id)) is not None:
            # forgetting someone else's choice would show them their fallback: only one's own profiles
            resolve_profile(hass, user_id, current)
    except (PlayerNotAllowed, ProfileSwitchDenied) as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    try:
        manager.async_set(entity_id, profile_id)
    except ValueError:
        connection.send_error(msg["id"], ERR_TOO_MANY, f"At most {MAX_OUTPUTS} outputs")
        return
    connection.send_result(msg["id"])


WS_COMMANDS: tuple[Callable[..., Any], ...] = (ws_output_profiles_subscribe, ws_output_profiles_set)
