"""MediaPlayer platform — one entity per Music Assistant player.

Replaces the media_player entities previously provided by the official
`mass` integration. Feature set is trimmed to exactly what the
my-music-library-card frontend drives (verified by grep across the JS):
play/pause/stop/next/prev/seek, volume set/mute/step, shuffle/repeat,
turn on/off, play_media, join/unjoin, plus announcements (4.10.0: media sources
such as TTS resolved to a URL, `announce` routed to Music Assistant's own
announcement). Browse-media and enqueue-via-generic-service are out of scope
(see docs/migration-v4 — deferred functional improvements).
"""
from __future__ import annotations

import functools
import time
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components import media_source
from homeassistant.components.media_player import (
    ATTR_MEDIA_ANNOUNCE,
    ATTR_MEDIA_EXTRA,
    MediaPlayerDeviceClass,
    MediaPlayerEnqueue,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.components.media_player import MediaType as HAMediaType
from homeassistant.components.media_player import RepeatMode
from homeassistant.components.media_player.browse_media import async_process_play_media_url
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback, async_get_current_platform
from homeassistant.helpers.event import async_call_later
from homeassistant.util.dt import utc_from_timestamp
from music_assistant_models.enums import EventType, MediaType, PlayerFeature, QueueOption
from music_assistant_models.enums import RepeatMode as MassRepeatMode
from music_assistant_models.errors import MusicAssistantError
from music_assistant_models.event import MassEvent
from music_assistant_models.media_items import Track

from . import outputs, profiles
from .const import (
    ATTR_ENQUEUE,
    ATTR_MASS_PLAYER_ID,
    ATTR_MEDIA_ID,
    ATTR_PROFILE,
    ATTR_QUEUE_DYNAMIC,
    ATTR_RADIO_MODE,
    ATTR_SHUFFLE,
    ATTR_START_ITEM,
    ATTR_TARGETS,
    DOMAIN,
    SERVICE_PLAY_MEDIA,
    SERVICE_TRANSFER_QUEUE,
)
from .entity import UNIQUE_ID_PREFIX, MusicAssistantBaseEntity
from .missing_players import async_remove_player

if TYPE_CHECKING:
    from music_assistant_client import MusicAssistantClient
    from music_assistant_models.player import Player
    from music_assistant_models.player_queue import PlayerQueue

    from .mass_connection import MyMusicLibraryConfigEntry

# On next/previous, Music Assistant (2.10.4) shows the new track at once, then goes back to the
# previous one for a second or two while the player still reports the old stream, then settles.
# A return to the previous track within this window is held back, and only shown if it lasts.
BOUNCE_WINDOW = 3.0

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.SEEK
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.SHUFFLE_SET
    | MediaPlayerEntityFeature.REPEAT_SET
    | MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.MEDIA_ANNOUNCE
    | MediaPlayerEntityFeature.CLEAR_PLAYLIST
)


def catch_musicassistant_error[_R, **P](
    func: Callable[..., Awaitable[_R]],
) -> Callable[..., Coroutine[Any, Any, _R | None]]:
    """Convert Music Assistant errors into HomeAssistantError.

    Also locks the entity's actions to the users whose profile may use this
    output (profiles.check_players; automations and system calls are free).
    """

    @functools.wraps(func)
    async def wrapper(self: MusicAssistantPlayer, *args: P.args, **kwargs: P.kwargs) -> _R | None:
        profiles.check_players(self.hass, self._caller_user_id(), [self.entity_id])
        try:
            return await func(self, *args, **kwargs)
        except MusicAssistantError as err:
            raise HomeAssistantError(str(err) or err.__class__.__name__) from err

    return wrapper


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyMusicLibraryConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up MediaPlayer entities from the config entry's Music Assistant client."""
    mass = entry.runtime_data.mass
    added_ids: set[str] = set()

    async def handle_player_added(event: MassEvent) -> None:
        if event.object_id is None or event.object_id in added_ids:
            return
        added_ids.add(event.object_id)
        async_add_entities([MusicAssistantPlayer(mass, event.object_id)])

    entry.async_on_unload(mass.subscribe(handle_player_added, EventType.PLAYER_ADDED))

    def handle_player_removed(event: MassEvent) -> None:
        if event.object_id is None:
            return
        added_ids.discard(event.object_id)
        async_remove_player(hass, entry, event.object_id)

    entry.async_on_unload(mass.subscribe(handle_player_removed, EventType.PLAYER_REMOVED))

    players = []
    for player in mass.players:
        added_ids.add(player.player_id)
        players.append(MusicAssistantPlayer(mass, player.player_id))
    async_add_entities(players)

    platform = async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_PLAY_MEDIA,
        {
            vol.Required(ATTR_MEDIA_ID): str,
            vol.Optional(ATTR_ENQUEUE): str,
            vol.Optional(ATTR_RADIO_MODE): bool,
            vol.Optional(ATTR_PROFILE): str,
            vol.Optional(ATTR_START_ITEM): str,
            vol.Optional(ATTR_SHUFFLE): bool,
        },
        "_async_handle_play_media",
    )
    platform.async_register_entity_service(
        SERVICE_TRANSFER_QUEUE,
        {vol.Required(ATTR_TARGETS): cv.entity_ids},
        "_async_handle_transfer_queue",
    )


class MusicAssistantPlayer(MusicAssistantBaseEntity, MediaPlayerEntity):
    """Representation of a MediaPlayerEntity backed by a Music Assistant Player."""

    _attr_name = None
    _attr_media_image_remotely_accessible = True
    _attr_media_content_type = HAMediaType.MUSIC

    def __init__(self, mass: MusicAssistantClient, player_id: str) -> None:
        """Initialize the MediaPlayer entity."""
        super().__init__(mass, player_id)
        self._attr_icon = self.player.icon.replace("mdi-", "mdi:")
        self._attr_supported_features = SUPPORTED_FEATURES
        if PlayerFeature.SET_MEMBERS in self.player.supported_features:
            self._attr_supported_features |= MediaPlayerEntityFeature.GROUPING
        self._attr_device_class = MediaPlayerDeviceClass.SPEAKER
        self._prev_time: float = 0
        self._shown_item_id: str | None = None
        self._prev_item_id: str | None = None
        self._item_changed_at: float = 0
        self._cancel_bounce_check: Callable[[], None] | None = None
        self._queue_dynamic = False

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        await super().async_added_to_hass()

        async def queue_time_updated(event: MassEvent) -> None:
            if event.object_id != self.player.active_source:
                return
            if abs((self._prev_time or 0) - event.data) > 5:
                await self.async_on_update()
                self.async_write_ha_state()
            self._prev_time = event.data

        self.async_on_remove(
            self.mass.subscribe(queue_time_updated, EventType.QUEUE_TIME_UPDATED)
        )
        self.async_on_remove(self._cancel_pending_bounce_check)

    @property
    def active_queue(self) -> PlayerQueue | None:
        """Return the active queue for this player, if any."""
        if not self.player.active_source:
            return None
        return self.mass.player_queues.get(self.player.active_source)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Expose the MA player_id (the card recognizes our entities by it) and whether the
        active queue is dynamic (the card greys shuffle / repeat out then)."""
        return {ATTR_MASS_PLAYER_ID: self.player_id, ATTR_QUEUE_DYNAMIC: self._queue_dynamic}

    async def async_on_update(self) -> None:
        """Handle player updates."""
        if not self.available:
            return
        player = self.player
        active_queue = self.active_queue

        if player.powered and active_queue is not None:
            self._attr_state = MediaPlayerState(active_queue.state.value)
        elif player.powered and player.playback_state is not None:
            self._attr_state = MediaPlayerState(player.playback_state.value)
        else:
            self._attr_state = MediaPlayerState(STATE_OFF)

        group_members_entity_ids: list[str] = []
        if player.group_members:
            entity_registry = er.async_get(self.hass)
            group_members_entity_ids = [
                entity_id
                for child_id in player.group_members
                if (
                    entity_id := entity_registry.async_get_entity_id(
                        self.platform.domain, DOMAIN, f"{UNIQUE_ID_PREFIX}{child_id}"
                    )
                )
            ]
        self._attr_group_members = group_members_entity_ids
        self._attr_volume_level = (
            player.volume_level / 100 if player.volume_level is not None else None
        )
        self._attr_is_volume_muted = player.volume_muted
        self._update_queue_dynamic(active_queue)
        cur_item = active_queue.current_item if active_queue else None
        if self._is_bounce_back(cur_item.queue_item_id if cur_item else None):
            return
        self._update_media_attributes(player, active_queue)
        self._update_media_image_url(player, active_queue)

    def _update_queue_dynamic(self, queue: PlayerQueue | None) -> None:
        """Track whether the active queue plays a dynamic source (radio, dynamic playlist).

        Music Assistant locks shuffle and repeat on such a queue. SHUFFLE_SET / REPEAT_SET stay
        declared all the same (4.21.1): dropping them made HA refuse `shuffle_set` before it
        reached MA, which broke automations that ask for the state the queue is already in
        (see async_set_shuffle). The card greys the buttons out from `queue_dynamic` instead.
        `is_dynamic` is missing from older models (client 1.3.3): never dynamic there.
        """
        self._queue_dynamic = bool(queue is not None and getattr(queue, "is_dynamic", False))

    def _is_bounce_back(self, item_id: str | None) -> bool:
        """Tell whether the queue just went back to the track it left (see BOUNCE_WINDOW)."""
        if item_id == self._shown_item_id:
            return False
        now = time.monotonic()
        if (
            item_id is not None
            and item_id == self._prev_item_id
            and now - self._item_changed_at < BOUNCE_WINDOW
        ):
            # Look again once the window is over: a real return then gets shown.
            if self._cancel_bounce_check is None:
                self._cancel_bounce_check = async_call_later(
                    self.hass, BOUNCE_WINDOW, self._async_bounce_check
                )
            return True
        self._prev_item_id, self._shown_item_id = self._shown_item_id, item_id
        self._item_changed_at = now
        return False

    async def _async_bounce_check(self, _now: datetime) -> None:
        """Refresh once the bounce window is over."""
        self._cancel_bounce_check = None
        await self.async_on_update()
        self.async_write_ha_state()

    @callback
    def _cancel_pending_bounce_check(self) -> None:
        if self._cancel_bounce_check is not None:
            self._cancel_bounce_check()
            self._cancel_bounce_check = None

    def _update_media_attributes(self, player: Player, queue: PlayerQueue | None) -> None:
        """Update media_* attributes from the active queue's current item."""
        self._attr_media_artist = None
        self._attr_media_album_artist = None
        self._attr_media_album_name = None
        self._attr_media_title = None
        self._attr_media_content_id = None
        self._attr_media_duration = None
        self._attr_media_position = None
        self._attr_media_position_updated_at = None

        if queue is None and player.current_media:
            self._attr_media_content_id = player.current_media.uri
            self._attr_app_id = player.active_source
            self._attr_media_title = player.current_media.title
            self._attr_media_artist = player.current_media.artist
            self._attr_media_album_name = player.current_media.album
            self._attr_media_duration = player.current_media.duration
            self._attr_shuffle = None
            self._attr_repeat = None
            if player.elapsed_time is not None:
                self._attr_media_position = max(0, int(player.elapsed_time))
                self._prev_time = player.elapsed_time
            self._attr_media_position_updated_at = (
                utc_from_timestamp(player.elapsed_time_last_updated)
                if player.elapsed_time_last_updated
                else None
            )
            return

        if queue is None:
            self._attr_source = player.active_source
            self._attr_app_id = player.active_source
            return

        self._attr_app_id = DOMAIN
        self._attr_shuffle = queue.shuffle_enabled
        self._attr_repeat = queue.repeat_mode.value
        if not (cur_item := queue.current_item):
            return

        self._attr_media_content_id = cur_item.uri
        self._attr_media_duration = cur_item.duration
        self._attr_media_position = max(0, int(queue.elapsed_time))
        self._attr_media_position_updated_at = utc_from_timestamp(queue.elapsed_time_last_updated)
        self._prev_time = queue.elapsed_time

        if (stream_details := cur_item.streamdetails) and stream_details.stream_title:
            self._attr_media_album_name = cur_item.name
            if " - " in stream_details.stream_title:
                artist, title = stream_details.stream_title.split(" - ", 1)
                self._attr_media_title = title
                self._attr_media_artist = artist
            else:
                self._attr_media_title = stream_details.stream_title
            return

        if not (media_item := cur_item.media_item):
            self._attr_media_title = cur_item.name
            return

        self._attr_media_title = media_item.name
        if media_item.media_type == MediaType.TRACK:
            if TYPE_CHECKING:
                assert isinstance(media_item, Track)
            self._attr_media_artist = media_item.artist_str
            if media_item.version:
                self._attr_media_title += f" ({media_item.version})"
            if media_item.album:
                self._attr_media_album_name = media_item.album.name
                self._attr_media_album_artist = getattr(media_item.album, "artist_str", None)

    def _update_media_image_url(self, player: Player, queue: PlayerQueue | None) -> None:
        """Update the media image URL for the active queue item."""
        if queue is None or queue.current_item is None:
            self._attr_media_image_url = None
            return
        if image_url := self.mass.get_media_item_image_url(queue.current_item):
            self._attr_media_image_remotely_accessible = self.mass.server_url not in image_url
            self._attr_media_image_url = image_url
            return
        self._attr_media_image_url = None

    @catch_musicassistant_error
    async def async_media_play(self) -> None:
        """Send play command to device."""
        await self.mass.players.play(self.player_id)

    @catch_musicassistant_error
    async def async_media_pause(self) -> None:
        """Send pause command to device."""
        await self.mass.players.pause(self.player_id)

    @catch_musicassistant_error
    async def async_media_stop(self) -> None:
        """Send stop command to device."""
        await self.mass.players.stop(self.player_id)

    @catch_musicassistant_error
    async def async_media_next_track(self) -> None:
        """Send next track command to device."""
        await self.mass.players.next_track(self.player_id)

    @catch_musicassistant_error
    async def async_media_previous_track(self) -> None:
        """Send previous track command to device."""
        await self.mass.players.previous_track(self.player_id)

    @catch_musicassistant_error
    async def async_media_seek(self, position: float) -> None:
        """Send seek command."""
        await self.mass.players.seek(self.player_id, int(position))

    @catch_musicassistant_error
    async def async_mute_volume(self, mute: bool) -> None:
        """Mute the volume."""
        await self.mass.players.volume_mute(self.player_id, mute)

    @catch_musicassistant_error
    async def async_set_volume_level(self, volume: float) -> None:
        """Send new volume_level to device."""
        await self.mass.players.volume_set(self.player_id, int(volume * 100))

    @catch_musicassistant_error
    async def async_volume_up(self) -> None:
        """Turn volume up for this entity."""
        await self.mass.players.volume_up(self.player_id)

    @catch_musicassistant_error
    async def async_volume_down(self) -> None:
        """Turn volume down for this entity."""
        await self.mass.players.volume_down(self.player_id)

    @catch_musicassistant_error
    async def async_turn_on(self) -> None:
        """Turn on device."""
        await self.mass.players.power(self.player_id, True)

    @catch_musicassistant_error
    async def async_turn_off(self) -> None:
        """Turn off device."""
        await self.mass.players.power(self.player_id, False)

    @catch_musicassistant_error
    async def async_set_shuffle(self, shuffle: bool) -> None:
        """Set shuffle state on the active queue.

        On a dynamic queue (shuffle imposed by MA), asking for the current state is a no-op:
        older MA servers refuse any shuffle command there, recent ones accept the same state.
        A real change is sent and MA's refusal reported.
        """
        if not (queue := self.active_queue):
            return
        if getattr(queue, "is_dynamic", False) and queue.shuffle_enabled == shuffle:
            return
        await self.mass.player_queues.shuffle(queue.queue_id, shuffle)

    @catch_musicassistant_error
    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Set repeat state on the active queue (same no-op rule as async_set_shuffle)."""
        if not (queue := self.active_queue):
            return
        mass_repeat = MassRepeatMode(repeat)
        if getattr(queue, "is_dynamic", False) and queue.repeat_mode == mass_repeat:
            return
        await self.mass.player_queues.repeat(queue.queue_id, mass_repeat)

    @catch_musicassistant_error
    async def async_clear_playlist(self) -> None:
        """Clear the active queue (the player's own queue when none is active)."""
        queue_id = queue.queue_id if (queue := self.active_queue) else self.player_id
        await self.mass.player_queues.clear(queue_id)

    @catch_musicassistant_error
    async def async_play_media(
        self,
        media_type: MediaType | str,
        media_id: str,
        enqueue: MediaPlayerEnqueue | None = None,
        **kwargs: Any,
    ) -> None:
        """Handle the generic media_player.play_media service.

        A media source (e.g. what `tts.speak` sends) is resolved to a URL Music Assistant can
        fetch. With `announce`, the media is played as a Music Assistant announcement: the
        player stops, plays it, and resumes what it was playing (a paused queue stays paused,
        at the same position).
        """
        if media_source.is_media_source_id(media_id):
            sourced = await media_source.async_resolve_media(self.hass, media_id, self.entity_id)
            media_id = async_process_play_media_url(self.hass, sourced.url)
        if kwargs.get(ATTR_MEDIA_ANNOUNCE):
            extra: dict[str, Any] = kwargs.get(ATTR_MEDIA_EXTRA) or {}
            await self._async_play_announcement(
                media_id,
                use_pre_announce=extra.get("use_pre_announce"),
                announce_volume=extra.get("announce_volume"),
            )
            return
        extra = kwargs.get(ATTR_MEDIA_EXTRA) or {}
        shuffle = extra.get(ATTR_SHUFFLE)
        await self._async_handle_play_media(
            media_id=media_id,
            enqueue=enqueue,
            shuffle=None if shuffle is None else bool(shuffle),
        )

    async def _async_play_announcement(
        self,
        url: str,
        use_pre_announce: bool | None = None,
        announce_volume: int | None = None,
    ) -> None:
        """Play `url` as a Music Assistant announcement (pre-announce chime and volume:
        the player's Music Assistant settings unless given)."""
        if not url.startswith("http"):
            raise HomeAssistantError(f"An announcement needs an http(s) URL, got {url!r}")
        await self.mass.players.play_announcement(
            self.player_id,
            url,
            pre_announce=use_pre_announce,
            volume_level=announce_volume,
        )

    @catch_musicassistant_error
    async def async_join_players(self, group_members: list[str]) -> None:
        """Join `group_members` as a player group with the current player."""
        profiles.check_players(self.hass, self._caller_user_id(), group_members)
        entity_registry = er.async_get(self.hass)
        player_ids: list[str] = []
        for child_entity_id in group_members:
            if not (entry := entity_registry.async_get(child_entity_id)):
                continue
            if entry.unique_id.startswith(UNIQUE_ID_PREFIX):
                player_ids.append(entry.unique_id[len(UNIQUE_ID_PREFIX):])
        await self.mass.players.group_many(self.player_id, player_ids)

    @catch_musicassistant_error
    async def async_unjoin_player(self) -> None:
        """Remove this player from any group."""
        await self.mass.players.ungroup(self.player_id)

    @catch_musicassistant_error
    async def _async_handle_play_media(
        self,
        media_id: str,
        enqueue: str | MediaPlayerEnqueue | None = None,
        radio_mode: bool | None = None,
        profile: str | None = None,
        start_item: str | None = None,
        shuffle: bool | None = None,
    ) -> None:
        """Resolve `media_id` to a URI and send it to the player's queue.

        Schema intentionally trimmed to what the card calls today: a single
        media_id (URI or free-text name), an enqueue mode, and radio_mode.
        `profile`: play with that profile's account (one of the profiles the caller may use).
        `start_item`: URI of the track an album or playlist starts from (the tracks before it
        are left out of the queue, the following ones keep playing).
        `shuffle`: shuffle state the queue plays the media in, settled by MA before the items are
        loaded (so the first track is random too). Needed to shuffle what replaces a dynamic
        queue: MA drops the shuffle a dynamic source imposed, and refuses `shuffle_set` before.
        """
        mass = self._caller_mass(profile)
        if "://" in media_id:
            uri = media_id
        elif item := await mass.music.get_item_by_name(name=media_id):
            uri = item.uri
        else:
            raise HomeAssistantError(f"Could not resolve {media_id!r} to a playable media item")

        queue_id = queue.queue_id if (queue := self.active_queue) else self.player_id
        option = self._convert_enqueue(enqueue)
        if shuffle is not None and not radio_mode:
            await self._async_play_media_shuffled(mass, queue_id, uri, option, start_item, shuffle)
            return
        await mass.player_queues.play_media(
            queue_id,
            media=[uri],
            option=option,
            radio_mode=bool(radio_mode),
            start_item=start_item or None,
        )

    async def _async_play_media_shuffled(
        self,
        mass: MusicAssistantClient,
        queue_id: str,
        uri: str,
        option: QueueOption | None,
        start_item: str | None,
        shuffle: bool,
    ) -> None:
        """`player_queues/play_media` with MA's `shuffle` argument.

        The client (1.5.1) doesn't expose it, so the command is sent as is. A server that
        doesn't know the argument refuses it ("Invalid parameter"): then play, and set
        shuffle afterwards (best effort, the first track is not shuffled).
        """
        try:
            await mass.send_command(
                "player_queues/play_media",
                queue_id=queue_id,
                media=[uri],
                option=option,
                start_item=start_item or None,
                shuffle=shuffle,
            )
        except MusicAssistantError as err:
            if "shuffle" not in str(err):
                raise
            await mass.player_queues.play_media(
                queue_id, media=[uri], option=option, start_item=start_item or None
            )
            await mass.player_queues.shuffle(queue_id, shuffle)

    async def _async_handle_transfer_queue(self, targets: list[str]) -> None:
        """Move what this player plays to `targets` (see outputs.async_transfer)."""
        profiles.check_players(self.hass, self._caller_user_id(), [self.entity_id, *targets])
        with profiles.acting_user(self._caller_user_id()):
            await outputs.async_transfer(self.hass, self.entity_id, targets)

    def _caller_user_id(self) -> str | None:
        """Home Assistant user who called the running action (None: automation, system)."""
        return self._context.user_id if self._context is not None else None

    def _caller_mass(self, as_profile: str | None = None) -> MusicAssistantClient:
        """Connection to start playback with: the caller's default profile's, else the main one.

        Music Assistant streams from, and records the history of, the user whose
        connection starts the playback: a profile's playback must go through it.
        With `as_profile`, that profile's (see profiles.resolve_profile).
        """
        user_id = self._caller_user_id()
        profile_id = profiles.resolve_profile(self.hass, user_id, as_profile)
        with profiles.acting_user(user_id, profile_id):
            mass = profiles.get_client(self.hass)
        if mass is None:
            raise HomeAssistantError("The Music Assistant connection of this user's profile is down")
        return mass

    @staticmethod
    def _convert_enqueue(enqueue: str | MediaPlayerEnqueue | None) -> QueueOption | None:
        """Coerce an enqueue value (HA enum, our own string, or None) to QueueOption."""
        if enqueue is None:
            return None
        if isinstance(enqueue, MediaPlayerEnqueue):
            return QueueOption(enqueue.value)
        return QueueOption(enqueue)
