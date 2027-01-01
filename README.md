# My Music Library — Home Assistant Integration

A full-featured Music Assistant player card for Home Assistant: now playing, live queue, search, library and artist pages, playlists, and an output panel to move or group the music between speakers — with its own `media_player` entities for your automations.

![Version](https://img.shields.io/badge/version-4.26.0-blue)
![HA](https://img.shields.io/badge/Home%20Assistant-2026.2%2B-brightgreen)
[![Marketplace (HACS)](https://img.shields.io/badge/Marketplace%20%28HACS%29-default-41BDF5)](https://hacs.xyz/)

![Player with the live queue](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/player.png)

[![Open your Home Assistant instance and open this repository inside the Marketplace (HACS).](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patafoin&repository=ha-my-music-library&category=integration)

💬 Questions, feedback, ideas: [discussion on the Home Assistant Community forum](https://community.home-assistant.io/t/my-music-library-a-full-music-assistant-player-card-with-speaker-switching-and-grouping/1028632).

> [!TIP]
> **New in 4.20 — Browse everything, pin your favourite corners, and build your own dashboard around the card.**
> - A **Browse** tab walks through every Music Assistant source the way Music Assistant itself does: TuneIn categories, RadioBrowser genres and countries, Deezer's *Made For You*… no need to add anything to your library first.
> - Found a gem, say RadioBrowser › *By tag* › *Metal*? Tap **ⓘ**, copy, paste: you get a tab that opens **straight on that folder**, as a cover grid, with or without the path bar. **[A browse tab on one folder](#a-browse-tab-on-one-folder-path)**
> - Give the card a `card_id` and its current tab becomes an entity, **`select.mml_<card_id>_tab`**: your own buttons, conditional cards and automations can read it and change it, and every screen follows along. **[Exposed tab](#exposed-tab--drive-the-card-from-outside)**
>
> ![A browse tab pinned on RadioBrowser › Metal, in grid view](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/browse-path.png)

> [!NOTE]
> **Since 4.9 — Profiles.** Each member of the household can have **their own music** in the card: their own Music Assistant account, streaming account, library and speakers — a child's tablet with their Deezer account and the bedtime stories, without seeing (or messing with) the parents' library. **[Set up profiles](#profiles--one-music-assistant-account-per-user)**.

> [!WARNING]
> **Updating from 3.x?** Version 4 is a breaking update (Music Assistant API token, new player entities, new actions). Read **[Upgrading from 3.x](#upgrading-from-3x)** before updating.

<details>
<summary>What changes for 3.x users</summary>

- **New connection, token required.** My Music Library now connects to Music Assistant **by itself**. After the update and a restart, Home Assistant asks you to **re-authenticate**: enter your Music Assistant URL and a **long-lived API token** created in Music Assistant (**Settings > your user > API tokens**). Until you do, the card only shows a "reconnection needed" banner.
- **Home Assistant 2026.2 or later** is required (3.x ran on 2025.1), with a Music Assistant server able to issue API tokens (tested with 2.10).
- **New `media_player` entities.** My Music Library creates its own player entities. If the official Music Assistant integration is still installed, it keeps the original entity IDs and the new ones get a suffix (`media_player.kitchen_2`): a fixable issue in **Settings > Repairs** offers to swap them, so your automations, scripts and dashboards follow.
- **Actions.** `music_assistant.play_media` and the other actions of the official integration do not work on My Music Library players: use **`my_music_library.play_media`** and **`my_music_library.transfer_queue`**.
- **Card behaviour.** The device picker is replaced by an output panel and only offers **Music Assistant players** (add `show_other_players: true` to bring back other media players); the Library tab always shows your **favorites**.

Step-by-step guide: **[Upgrading from 3.x](#upgrading-from-3x)**.

</details>

---

## Contents

- [What's new in 4.x](#whats-new-in-4x-since-3140)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Upgrading from 3.x](#upgrading-from-3x)
- [Integration options](#integration-options) — default player, hidden players, players gone from Music Assistant, debug logging
- [Profiles — one Music Assistant account per user](#profiles--one-music-assistant-account-per-user)
- [Adding the card to a dashboard](#adding-the-card-to-a-dashboard)
- [Card configuration (YAML)](#card-configuration-yaml) — tabs, library sections, playlist tab, nav bar
- [Exposed tab — drive the card from outside](#exposed-tab--drive-the-card-from-outside) — `card_id`, `expose_tab`, entity `select.mml_<card_id>_tab`
- [Button actions](#button-actions)
- [Full configuration example](#full-configuration-example)
- [Actions and entities](#actions-and-entities) — announcements and TTS, `my_music_library.play_media`, `my_music_library.transfer_queue`
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Changelog](#changelog)

---

## What's new in 4.x (since 3.14.0)

- **Browse, pinned folders, exposed tab** (4.20) — a **Browse** tab for every source's own folders, tabs that open **straight on a folder** you picked (copied with the **ⓘ** button), list or cover grid, stable tab `id`s, and an exposed tab entity `select.mml_<card_id>_tab` to drive the card from buttons, conditional cards and automations. See [Browse tab](#browse-tab) and [Exposed tab](#exposed-tab--drive-the-card-from-outside).
- **Output panel** — one list of your speakers: **+ / −** to group them, tap a name to **control** it, **⇥** to **take the music** there (same track, same position, with *Undo*); favorite groups, power on from the card, a default output per device. The card's volume slider sets the whole group, with a button for each speaker's volume.
- **Profiles** (4.9) — each Home Assistant user can browse and play with their own Music Assistant account: their own library, music sources and speakers, and playback from their own streaming account. See [Profiles](#profiles--one-music-assistant-account-per-user).
- **Own Music Assistant connection and players** — no dependency on the official integration; live `media_player` entities usable in automations, with `my_music_library.play_media` and `my_music_library.transfer_queue` ("the music follows me").
- **Instant queue** — the queue updates as soon as Music Assistant changes it (pushed, no more delays).
- **Playback that keeps going** — with Music Assistant 2.10.5 or earlier, an album or playlist that stops after its first track is resumed automatically (fixed in Music Assistant 2.10.6, see [music-assistant/support#6562](https://github.com/music-assistant/support/issues/6562)).
- **Artist page** — favorites and full catalog split into albums, EPs, singles and live albums, reachable from search, the library or the new **Artist** button of the player.
- **Discovery tab** — Music Assistant's recommendation folders.
- **Safer setup** — connection test, re-authentication prompt, a clear banner when Music Assistant is unreachable, a Repairs flow for duplicate players.
- **Fixes** — browsing sub-folders of the filesystem provider ([#17](https://github.com/Patafoin/ha-my-music-library/issues/17)) and Deezer's "Made For You", "Start a mix" feedback, logging levels.

Details: [Changelog](https://github.com/Patafoin/ha-my-music-library/blob/main/CHANGELOG.md).

---

## Features

**Output panel** — group speakers, pick which one the card controls, or take the music to another one, from a single list; each group leader shows the profile it plays as, and the card's volume slider drives the whole group (per-speaker sliders one tap away):

![Output panel: one list with + / − to group, profile menu per group, group volume on the player](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/outputs.png)

**Artist page** — your favorites and the full catalog, split into albums, EPs and singles:

![Artist page](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/artist.png)

<img src="https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/mobile.png" alt="Phone layout" width="280" align="right">

- **Now Playing** — album art (on the left of a wide card, with the queue and then the track and controls on the right — or the controls under the cover with `controls_position: art`; above the track and controls on a narrow one), track title, artist, progress bar, volume control; a title or artist too long for the player scrolls sideways after 3 seconds, so it can be read in full
- **Playback controls** — play/pause, previous, next, shuffle, repeat (off / all / one) — shuffle and repeat are greyed out while Music Assistant plays a dynamic source (radio, dynamic playlist), which it doesn't allow
- **Queue** — live queue display alongside the player, updated as soon as Music Assistant changes it (pushed, no polling), persisted server-side per player across page reloads and devices
- **Search** — full-text search across artists, albums, playlists, radios, podcasts, audiobooks and tracks via Music Assistant (each radio shows where it comes from: your library, RadioBrowser, TuneIn…; tapping a podcast or an audiobook plays it); also searches local library (filenames) for more complete results
- **Library** — your Music Assistant favorites (artists, albums, playlists, tracks, radios…), or your whole library with `favorites_only: false`, with a source filter (All / Local / Streaming); **Browse mode** to navigate the filesystem directory tree and play folders
- **Discovery tab** — Music Assistant's recommendation folders (recently played, recently added, suggestions…), one section per folder
- **Browse tab** — every music source's own folders, as in Music Assistant: TuneIn categories, RadioBrowser lists, Deezer "Made For You"… without adding anything to your library first. Albums open their tracks, artists their page; a tab can be locked to one source
- **One source per tab** — `provider` on a library, discovery or browse tab keeps it to one Music Assistant source (a "Deezer" library tab, a "Radios" browse tab…)
- **Artist page** — the artist's favorites from your library, plus their full album catalog, split into albums, EPs, singles and live albums; reachable from search, the library, or the "Artist" button of the player
- **Album tracks** — the list button next to the **+** of every album (library, search, artist page) opens the album's tracks over the card: tap a track to play the album from it, or use its **+** to play it next, add it to the end, play only that track (the queue is replaced) or start a mix
- **Playlist tab** — a dedicated tab locked to one playlist (picked in the visual editor), showing every track with list/grid view toggle; tapping a track plays it instantly without leaving the tab, thanks to a compact player bar (transport, progress, volume, output row) pinned at the bottom
- **Own media players** — one `media_player` entity per Music Assistant player, updated live (push), usable in automations and scripts, plus a `my_music_library.play_media` action; announcements and `tts.speak` with resume of the music
- **Output panel** — the output row under the player shows where the music plays ("Living room + Kitchen") and opens a list of your speakers over the whole player tab. It starts with the group the card controls (highlighted), then the groups **playing elsewhere** (with what they play), then the **available** ones; a group's members sit under their leader. Each row has three actions, none of them hidden behind a hover:
  - **+ / −** (left): add the speaker to the group the card controls — the music plays there too — or take it out. A speaker playing in another group leaves it. **+** is greyed out, with the reason, when Music Assistant can't group them.
  - **the name**: the card now controls this speaker — or a member's whole group. Nothing else changes in the house. The round marker on the right shows which group the card controls (one per group, on its leader).
  - **⇥** (right): **take the music there**, alone — same track, same position. The previous speakers stop and the card controls the new one. A message offers **Undo** for a few seconds.

  Names: card alias → Home Assistant area → cleaned-up name (an "i" button shows the full name, entity, model and provider when the name is cut). Also: favorite groups ("Whole house"…) saved server-side — tap one and that group plays the music —, turn a speaker on from its row, and a per-device default output (pin, on the controlled speaker). With a group, the card's **volume slider moves the whole group**; the button next to it unfolds one slider per speaker (on a phone, with **–** / **+** buttons for 2 % steps). Offline speakers are not listed.
- **Profiles** — Music Assistant accounts given to Home Assistant users: each person sees their own library, music sources and speakers, and plays from their own streaming account; one user can use several profiles, e.g. a user shared by every tablet, each card naming its own (see [Profiles](#profiles--one-music-assistant-account-per-user))
- **Player exclusion** — hide specific players from the card via integration options; supports wildcard patterns (`media_player.browser_mod_*`)
- **Exposed tab** — a card with a `card_id` and `expose_tab: true` gets a `select.mml_<card_id>_tab` entity: its state is the tab shown, and changing it changes the tab. Build your own navigation (buttons that light up on the current tab), show other cards next to a given tab, open a tab from an automation; every screen showing that card follows the same tab
- **Fully configurable tabs** — reorder, rename, re-icon any tab; give a tab a stable `id`; add action buttons in the tab bar; control which library sections appear and in what order; style any tab's nav button with a custom element (e.g. `button-card`)
- **Visual card editor** — WYSIWYG editor in the Lovelace UI: drag-and-drop tab reorder, live preview, no YAML needed
- **Clear connection status** — if the Music Assistant connection is down (server unreachable, token revoked), the card shows a banner instead of going blank, and Home Assistant asks you to re-authenticate
- **Debug logging** — toggleable from integration options; detailed logs in HA and browser console for troubleshooting
- **Responsive layout** — stacked on mobile, side-by-side on tablet/desktop; horizontal scroll nav bar for small screens
- **Multilingual** — English, French, German (auto-detected from HA language setting)

---

## Requirements

- Home Assistant **2026.2** or later
- A [Music Assistant](https://music-assistant.io/) server reachable from Home Assistant, recent enough to issue **long-lived API tokens** (tested with 2.10), and a token for it (see below)

The official Music Assistant integration for Home Assistant is **not** required: My Music Library has its own connection to the server.

---

## Installation

### Via the Marketplace (HACS)

1. Settings → **Marketplace**, search for **My Music Library** and select **Install**. Before Home Assistant 2026.11, do the same search in **HACS**, download it, then restart Home Assistant.
2. In the Music Assistant web UI, create a long-lived API token: **Settings > your user > API tokens**, e.g. named `my_music_library`.
3. Go to **Settings > Devices & Services > Add Integration** and search for **My Music Library**.
4. Enter the Music Assistant server URL (e.g. `http://192.168.1.10:8095`) and the token. The connection is tested before the entry is created.
5. Optionally pick a **default player** in the integration options (see below) — it can only be chosen once the player entities exist.

> The Lovelace card resource is registered automatically — no manual resource addition required.

If the search does not find it, add the repository by its link: in the Marketplace, **Add from link** → `https://github.com/Patafoin/ha-my-music-library`; in HACS, ⋮ → **Custom repositories** → the same URL, type **Integration**.

If the token is later revoked or the server URL changes, Home Assistant shows a **re-authentication** prompt: enter the new URL and/or token there, no need to remove the integration.

---

## Upgrading from 3.x

Version 4 is a **breaking change**. In 3.x, My Music Library borrowed the connection of the official Music Assistant integration (`mass` / `music_assistant`) and drove its media players. Since 4.x it has its own connection, authenticated with a Music Assistant API token, and its own `media_player` entities.

What happens when you update:

1. **Restart Home Assistant** after the update, as for any integration update.
2. Your configuration is migrated automatically. Since a 3.x setup has no Music Assistant token, Home Assistant then shows a **re-authentication** prompt for My Music Library: enter the server URL and a long-lived token created in Music Assistant (**Settings > your user > API tokens**). Until then, the card shows a "reconnection needed" banner.
3. If you had chosen a default player in 3.x, it is kept and moved to the integration **options**.
4. My Music Library creates its own `media_player` entities, one per Music Assistant player.

**If the official Music Assistant integration is still installed**, it keeps the original entity IDs (e.g. `media_player.kitchen`), so the new My Music Library entities get a suffix (`media_player.kitchen_2`). Your automations, scripts and dashboards keep pointing at the official entities. My Music Library detects this and raises a fixable issue in **Settings > Repairs**:

- it lists the duplicated players, and the automations and scripts that use their original IDs;
- if you confirm, each official entity is renamed `<id>_music_assistant` (and optionally disabled), and the My Music Library entity takes the original ID — so automations, scripts and dashboards now drive My Music Library;
- both renames can be undone from each entity's settings.

After the swap, standard `media_player.*` actions (play, pause, stop, volume, shuffle, repeat, `media_player.play_media`, `media_player.clear_playlist`, grouping) keep working. **Actions of the official integration** (`music_assistant.play_media`, `music_assistant.play_announcement`, `music_assistant.transfer_queue`…) only work on the official entities: replace `music_assistant.play_media` with `my_music_library.play_media` (see [Actions and entities](#actions-and-entities)).

Queue transfer is available as `my_music_library.transfer_queue` (and in the card's output panel). Announcements work through the standard actions: `tts.speak`, or `media_player.play_media` with `announce: true` (see [Announcements and text-to-speech](#announcements-and-text-to-speech)). Once nothing uses the official integration anymore, you can disable it, then remove it.

**Card changes to know about:**

- The device picker is replaced by the **output panel** (output row under the player). Grouping now goes through Music Assistant directly; groups saved by the 3.x card are not carried over (Music Assistant already knows the real groups).
- The card only offers **Music Assistant players**. Other Home Assistant media players (TV, smart speakers, browser_mod…) cannot play Music Assistant's queue; add `show_other_players: true` to the card to control them from the output panel anyway.
- The Library tab always shows your **favorites** (the favorites toggle is gone): use Search or Browse mode for the full catalog.

Everything else — the card YAML configuration (tabs, sections, layouts, nav buttons) and your dashboards — keeps working as is.

---

## Integration Options

After installation, you can configure additional options via **Settings > Devices & Services > My Music Library > Configure**.

In the player lists (here and in [profiles](#profiles--one-music-assistant-account-per-user)), a dot in front of each name shows whether the player is available right now: 🟢 available, 🔴 unavailable (switched off, disconnected, or gone from Music Assistant).

### Default player

The player the card selects when it opens (until the user picks another one, which is remembered per browser). Leave on *Auto-detect* to use the first available player.

### Hidden players

Select one or more media player entities to hide from the device picker inside the card. This is useful to exclude virtual players, browser tabs, or any device you do not want to see in the list.

You can also type a **wildcard pattern** (e.g. `media_player.browser_mod_*`) and press **Enter** to exclude all matching players at once.

### Report players gone from Music Assistant

On by default. When a media player's Music Assistant player no longer exists (typically a speaker that came back under another identifier, leaving an old unavailable copy behind), a fixable issue in **Settings > Repairs** lists them and lets you delete them. Turn this option off if you don't want that alert: the issue disappears, and you can still delete such a player from its device page. Players that Music Assistant removes itself are always deleted at once, whatever this option.

### Debug logging

Enable the **"Enable debug logging"** toggle to activate detailed logging:

- **HA logs** — go to **Settings > System > Logs**, filter by `my_music_library` to see all backend activity (API calls, MA client, queue operations, etc.)
- **Browser console** — press **F12**, go to the Console tab, filter by `[MML]` to see frontend activity (config loading, search strategies, player selection, library loading, playback, etc.)

A pulsing orange **"Debug mode is active"** banner appears in the card's Settings panel as a reminder to disable it when you're done.

When debug logging is **off**, My Music Library does not set any log level of its own: the level configured with `logger:` in `configuration.yaml` applies (Home Assistant's default is `warning`). For example:

```yaml
logger:
  logs:
    custom_components.my_music_library: info
```

> Changes take effect immediately — no restart or refresh needed for the backend logs. Do a hard refresh (Ctrl+Shift+R) to pick up the frontend debug flag.

## Profiles — one Music Assistant account per user

By default, every Home Assistant user sees the same thing in the card: the library, music sources and speakers of the Music Assistant account whose token you entered at setup. With **profiles**, a Home Assistant user uses **their own Music Assistant account** instead.

**Example** — a child has a tablet with the Home Assistant app, their own Deezer account and a folder of bedtime stories. With a profile, the card on their tablet shows *their* Deezer library and stories, plays from *their* Deezer account (their listening history and recommendations stay theirs), and only offers the speakers they're allowed to use. The parents keep their own library, untouched.

### What you need

- Music Assistant with user accounts (tested with 2.10) — the server is shared, each person gets an account.
- One Home Assistant **user** per person who gets a profile (a login account; a *person* is not needed) — or a single user shared by several devices, each card naming its profile (see [One Home Assistant user, several profiles](#one-home-assistant-user-several-profiles-shared-tablets)).

### Step 1 — Music Assistant: create the user and choose what they may use

1. In Music Assistant, add the music sources of this person if they have their own — e.g. a second **Deezer** provider logged in with *their* account, a **local folder** provider for their files.
2. Go to **Settings > Users**, create the user (role **User**), and set their filters:
   - **Music sources (providers)** — the sources this user may use, e.g. *Deezer (child)* and *Stories*.
   - **Players** — leave it **empty** (all speakers). Since 4.12, the speakers a person may use are chosen in Home Assistant, on their profile (step 4): a Music Assistant player filter would also block a shared tablet that plays this person's music on its own speakers.
3. Do the same for **the account you entered at setup** if it should not see the other sources (e.g. exclude the child's Deezer from the parents' account). My Music Library applies these filters even to a Music Assistant admin.

### Step 2 — Music Assistant: create a token for that user

Log in to Music Assistant **as that user** and create a long-lived token (**Settings > your user > API tokens**). The token decides whose account is used: a token created by another user would show *their* library.

> An admin can also create a token for another user through Music Assistant's API (`auth/token/create` with `user_id`).

### Step 3 — Home Assistant: create the user

In **Settings > People**, add a person with **Allow person to login** (or create a user only, in **Settings > People > Users** with advanced mode). Give them a non-admin account if this is a child.

### Step 4 — Home Assistant: add the profile

A profile is **a Music Assistant account and the Home Assistant users who may use it**.

1. Go to **Settings > Devices & Services > My Music Library** and click **Add profile**.
2. Give it a **name** (shown in the card, and the value of the card's [`profile`](#one-home-assistant-user-several-profiles-shared-tablets) option) and paste the **Music Assistant token** from step 2.
3. Choose its users:
   - **Default profile of** — the Home Assistant user who gets this profile by default (a user has one default profile at most).
   - **Also usable by** — other Home Assistant users who may use it too: by naming it in their card, or by picking it per output (see [One Home Assistant user, several profiles](#one-home-assistant-user-several-profiles-shared-tablets)).
4. Optionally a **default player** (selected when the card opens on this profile on a device where no player was chosen yet), and the **Allowed outputs** its default user may use (none ticked: all of them). Home Assistant locks them: the card only offers these outputs, and the user's actions on other outputs are refused (card, `my_music_library.*` and `media_player.*` actions; automations are not restricted).
5. Submit: the integration checks the token and reconnects by itself — no restart needed.

Then log in to the Home Assistant app on their device **with their account**. Done.

To change the name, the token, the users, the default player or the allowed outputs later: on the integration page, open the profile's menu (**⋮**) > **Reconfigure** (leave the token empty to keep it). Deleting a profile sends its users back to their other profiles, or to the setup account.

### How it works

| | User **on** a profile | User **on no** profile |
|---|---|---|
| Library, search, browse, discovery | their Music Assistant account | the setup account |
| Music sources offered | their account's filters | the setup account's filters |
| Speakers offered and usable | their default profile's **Allowed outputs** (none ticked: its account's player filter, if any) | the setup account's player filter, if any |
| Playback started from the card | from their account (streaming account, history) | from the setup account |
| If their connection is down (token revoked…) | "not connected" banner — **never** someone else's library | — |

Good to know:

- **What the card shows** is separated. Home Assistant itself has no per-user permissions on entities: every user can still find every media player elsewhere in Home Assistant (developer tools, other dashboards).
- **Player controls** (play/pause, next, volume…) and automations go through the setup account; starting a playback from the card goes through the user's own account.
- **Same speaker, two people**: a speaker allowed to both plays whoever started the music last.
- **Favorites**: Music Assistant shares one library and one "favorite" flag between accounts; My Music Library only shows each user the items that are in *their own* library.

### One Home Assistant user, several profiles (shared tablets)

*New in 4.15* (before: the **Can switch Music Assistant user** option, migrated automatically). A Home Assistant user may use **every profile they're a user of** — e.g. a single Home Assistant user shared by every tablet of the home (casting dashboards with DashCast, which only knows one user), while each tablet should show its own person's music.

**One card per tablet: name its profile.** In each tablet's card, set the **Music Assistant profile** (visual editor) or `profile:` (YAML, the profile's name):

```yaml
type: custom:my-music-library-card
profile: Alice                       # this card runs as Alice's profile
entity: media_player.alice_bedroom   # with show_device_select: false, the output is fixed too
show_device_select: false
```

Everything this card shows and plays goes through that profile's Music Assistant account, whatever the device remembers. A card naming a profile its user may not use (or that doesn't exist) shows a warning, and Home Assistant refuses its requests: it never falls back to another account.

**Or pick it per output.** Without `profile` in the card, a user who may use several profiles picks, **per output**, the profile whose account is used there. In the output panel, each group leader shows it next to its name — **"Living room - Profile Parents ▾"** —; tap it to choose another one among the profiles you may use. A group plays under its leader's profile.

**Example** — the kitchen tablet is logged in as *Tablet*, whose default profile is on the parents' Music Assistant account, and which is also a user of the child's profile. A child asks for their music in the bathroom: open the output panel, tap the bathroom speaker's name (the panel stays open), then tap **Profile Parents ▾** next to it and choose the child's profile. While that output is selected, the card shows the child's library, search and discovery, and starts the playback from the child's account. Back on the kitchen speaker, the card is on the tablet's own account again.

- Since 4.25.2 the choice is kept **by Home Assistant**, for that output, and **shared by every card and every device**, until someone picks another profile. Each person only sees it when it is a profile they may use themselves: if a parent puts their own profile on the child's speaker, the child's card doesn't show it (nor uses it), it stays on the child's own profile there. Choices made on a device with 4.25.1 or earlier are sent to Home Assistant the first time the card opens. The output row shows the profile in use: "Bathroom · Child".
- No profile chosen for an output: the profile whose **default player** it is, among yours, else your own default profile.
- Changing the profile of the output the card controls switches the card's library, search and discovery to that account at once. Changing it on another output only prepares it: the card stays on the account of the output it controls until you control that other one.
- Only the profiles this user may use are offered; the right is checked by Home Assistant on each request, not just hidden in the card.
- A user with no default profile of their own (**Default profile of** left empty everywhere) starts on the first of their profiles by name.
- The outputs offered are always **the user's own** (their default profile's **Allowed outputs**), never those of the profile in use: the child's music goes to the speakers the tablet may use. Leave the **Players** filter of these Music Assistant accounts empty, or Music Assistant refuses the playback on a speaker outside it.
- Every user of a profile can use it: opening a profile to several users is a choice you make in the integration.

---

## Adding the Card to a Dashboard

In your dashboard, click **Add Card > Custom: My Music Library Card**. The visual editor lets you configure everything with no YAML needed.

Or use the YAML editor:

```yaml
type: custom:my-music-library-card
```

---

## Card Configuration (YAML)

All options are optional.

### Configurable tabs (recommended)

The `tabs` array gives you full control over which tabs appear, their order, labels, icons, and lets you insert action buttons anywhere in the tab bar.

```yaml
type: custom:my-music-library-card
default_tab: player
height: 600
entity: media_player.my_speaker

tabs:
  - type: player
    label: "My Player"          # optional custom label (overrides i18n)
    icon: "mdi:play-circle"     # optional custom icon

  - type: search

  - type: library
    sections:                   # optional: which sections, in which order
      - artists
      - albums
      - playlists
      - tracks
      - radios

  - type: button                # action button in the tab bar
    icon: mdi:home
    name: "Home"
    tap_action:
      action: navigate
      navigation_path: /

  - type: settings              # settings tab (positionable)
```

#### Tab types

| Type | Description |
|---|---|
| `player` | Now playing, controls, queue (`show_queue: false` removes the queue and its button) |
| `queue` | The queue alone ("Up next"), full size, on every screen width |
| `search` | Full-text search |
| `library` | Your Music Assistant favorites — or the whole library —, with a source filter (All / Local / Streaming) and Browse mode (options `sections`, `layout`, `provider`, `favorites_only`) |
| `discovery` | Music Assistant recommendation folders, one section per folder (option `provider`) |
| `browse` | Every music source's own folders, as in Music Assistant (options `provider`, `path`, `show_path`, `view`) |
| `playlist` | All tracks of one playlist, with a built-in mini player bar |
| `settings` | Integration settings (providers, debug indicator) |
| `button` | Action button (supports tap/hold/double-tap actions) |
| `custom_element` | Embed any HA custom element in the nav bar (e.g. `button-card`) |

Any tab can set `show_in_nav: false` to hide it from the nav bar while keeping it reachable via `mml_navigate_tab` actions.

#### Tab id

Every panel tab has an id, used by `mml_navigate_tab`, `default_tab`, the [exposed tab](#exposed-tab--drive-the-card-from-outside) entity, and what this device remembers per tab (playlist list / grid view, library source filter). By default it is computed from the tab's type and position (`library`, then `library-1`, `library-2`…), so it **changes when you reorder the tabs**. Give the tab its own `id` to keep it stable (visual editor: **Identifier**):

```yaml
tabs:
  - type: library
    id: biblio
    sections: [artists, albums, playlists, radios]
  - type: library
    id: recos
    sections: [flows, recommended, recently_played, recently_added]
  - type: search        # no id: keeps its automatic id, "search"
```

- allowed on `player`, `queue`, `search`, `library`, `discovery`, `browse` and `playlist` tabs (not on `settings`, `button` or `custom_element`);
- format: lowercase letters, digits, `-` and `_`, 32 characters at most, starting with a letter or a digit (`settings` is reserved);
- an invalid id is ignored (the tab keeps its automatic id) and the card shows a warning; two tabs with the same id (or an id equal to another tab's automatic id): the first one keeps it, the card shows a warning and the editor flags the tab;
- a tab without `id` keeps exactly the automatic id of earlier versions: nothing changes for existing cards. Adding an `id` to an existing tab starts its per-device memories afresh.

A tab target (`mml_navigate_tab`, `default_tab`, the exposed tab entity) is looked up by id first, then as a type (the first tab of that type).

#### Styled nav button for a panel tab

Any panel tab (`player`, `search`, `library`, `discovery`, `browse`, `playlist`, `settings`) can render its nav button with a custom element, the same way as `custom_element`, while still opening its panel when clicked:

```yaml
tabs:
  - type: library
    sections: [artists, albums, playlists, radios]
    element: custom:button-card
    element_config: { name: Library, icon: mdi:music-box-multiple }
    width: 90
```

In the visual editor, `element` / `element_config` are edited in the tab's **Advanced (YAML)** block.

#### Queue only

To show nothing but the queue, use a single `queue` tab and hide the nav bar:

```yaml
type: custom:my-music-library-card
tabs:
  - type: queue
nav_bar:
  hidden: true
```

The queue is the one of the card's active player, as on the player tab — the output last chosen on this device: tap a track to play it, ✕ to remove it. When `default_tab` names a tab the card doesn't have, the card opens on its first panel tab.

To keep the player without its queue (for instance next to a queue-only card), set `show_queue: false` on the player tab:

```yaml
tabs:
  - type: player
    show_queue: false
```

On a wide card (a player tab at least 800 px wide), the track and controls sit under the queue, on the right of the cover. To keep them under the cover instead, with the queue over the whole height on the right, set `controls_position: art` (*Controls on a wide player* in the visual editor). The default is `queue`. A narrower card always shows the cover above the controls.

```yaml
tabs:
  - type: player
    controls_position: art   # queue (default) | art
```

#### Library sections

When `type: library`, the optional `sections` array controls which media types appear and in what order. The library shows your **favorites** (what you saved in Music Assistant); with `favorites_only: false` (toggle *Favorites only* in the visual editor) it shows **your whole Music Assistant library**, loaded as you scroll. Use Search or Browse mode for the catalog of a source beyond your library.

```yaml
tabs:
  - type: library
    favorites_only: false     # the whole library, not only favorites
    layout: grid
    sections: [artists]
```

Valid values: `artists`, `albums`, `playlists`, `tracks`, `radios`, `recently_played`, `recently_added`, `recommended`, `flows`.

Defaults to `[artists, albums, playlists, tracks]` when omitted.

#### Browse tab

`type: browse` shows what each Music Assistant source offers, the way Music Assistant's own *Browse* page does: open a source, then its folders (TuneIn's *Music › Country*, RadioBrowser's *By popularity*, Deezer's *Made For You*…), whether or not the items are in your library. The breadcrumb at the top goes back up.

- tap a **folder** to open it; folders of local sources (your files) also have a play button;
- tap an **album** to see its tracks, an **artist** to open their page (when the card has a search tab), anything else (radio, track, playlist) to play it; the play button plays the album or artist, the **+** adds it to the queue;
- at the top level, the sources turned off in **Settings** are hidden;
- the button at the right of the breadcrumb switches between a **list** and a **grid** of covers; each device remembers the choice per tab (the library's Browse mode included);
- the **ⓘ** button next to the path shows the folder's path (`radiobrowser://category/country/rs`…) and a browse tab opening on it, ready to paste in YAML, each with a copy button.

![The ⓘ window: the folder's path and a ready-to-paste browse tab](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/browse-path-info.png)

#### A browse tab on one folder (`path`)

To open straight on a folder instead of walking down to it every time, copy its path with the **ⓘ** button, then give it to a browse tab (visual editor: **Path**). For instance, a "Metal" tab that always opens on RadioBrowser's metal stations, as a cover grid:

```yaml
tabs:
  - type: player
  - type: search
  - type: library
  - type: browse
    id: metal
    path: radiobrowser://category/tag/metal
    label: Metal
    view: grid
```

![The "Metal" tab: RadioBrowser's metal stations, pinned, in grid view](https://raw.githubusercontent.com/Patafoin/ha-my-music-library/main/images/browse-path.png)

Every option:

```yaml
tabs:
  - type: browse
    path: radiobrowser://category/country/rs
    label: Serbia             # name of the top of the tab (default: the end of the path, "rs")
    show_path: false          # no path bar (a back button shows up in sub-folders)
    view: grid                # always a grid (or list): no list / grid button
```

- the path is the top of the tab: sub-folders open as usual, but the tab never goes above it;
- the path names its source: `provider` is not needed (if both are given, the path wins and the card shows a warning);
- `show_path: false` hides the path bar; `view: list` or `view: grid` forces the display and removes the list / grid button; with both, the tab shows its content only;
- paths of sources such as Deezer or TuneIn contain the source's instance id (`deezer--6ZsVPa2v://…`): if the source is removed and added again in Music Assistant, the id changes and the tab shows "Nothing at …" until its path is copied again. A path also belongs to the account of the profile the card runs as.

Music Assistant only lists the sources that can be browsed; a folder shows up to 10,000 items.

#### One source per tab (`provider`)

`library`, `discovery` and `browse` tabs accept `provider`: the tab then only shows that Music Assistant source. In the visual editor it is the **Music source** list; in YAML, give the source's name as Music Assistant shows it, its type (`tunein`, `deezer`, `spotify`…) or its instance id.

```yaml
tabs:
  - type: browse
    provider: tunein          # starts at TuneIn's root, named after it
    label: Radios
    icon: mdi:radio
  - type: library
    provider: Deezer          # your Deezer favorites only
  - type: discovery
    provider: spotify         # Spotify's recommendations only
```

- **library**: only that source's favorites, no All / Local / Streaming filter, and Browse mode starts at that source;
- **discovery**: only that source's recommendation folders (not the library's own *Recently played*…);
- **browse**: starts at that source's root and never goes above it.

A tab's `provider` wins over the sources turned off in **Settings**. With two accounts of the same source (two Deezer accounts), pick the account in the editor (or give its name).

#### Playlist tab

When `type: playlist`, pick the playlist from the dropdown in the visual editor — it fills in `playlist_uri` (and caches `playlist_label` / `playlist_thumbnail` for display) automatically:

```yaml
- type: playlist
  playlist_uri: "library://playlist/123"   # set via the editor's playlist picker
  playlist_label: "Chill mix"              # cached display name (auto-filled)
  playlist_thumbnail: "/api/..."           # cached thumbnail URL (auto-filled)
```

Tapping a track plays it immediately — the tab stays active, it never switches to the Player tab. The pinned bottom bar (previous / play‑pause / next, progress bar, volume, device picker) keeps playback controllable without leaving the playlist. Use the header button to toggle between list and grid track display; the choice is remembered per tab.

### Legacy nav buttons (still supported)

For backward compatibility, `nav_buttons_left` and `nav_buttons_right` are still supported. If `tabs` is provided, these are ignored.

```yaml
type: custom:my-music-library-card
default_tab: player
height: 600
entity: media_player.my_speaker

nav_buttons_left:
  - icon: mdi:home
    tap_action:
      action: navigate
      navigation_path: /

nav_buttons_right:
  - icon: mdi:lightbulb
    entity: light.living_room
    tap_action:
      action: toggle
    hold_action:
      action: more-info
```

### General options

| Option | Type | Default | Description |
|---|---|---|---|
| `default_tab` | `string` | `player` | Tab shown on load: a [tab id](#tab-id), or a tab type (the first tab of that type). On an [exposed card](#exposed-tab--drive-the-card-from-outside), the entity's tab wins. |
| `card_id` | `string` | — | Name of the card for its [exposed tab](#exposed-tab--drive-the-card-from-outside): lowercase letters, digits and `_`, 32 characters at most. |
| `expose_tab` | `boolean` | `false` | With `card_id`: the tab shown lives in the entity `select.mml_<card_id>_tab`. |
| `height` | `number` or `string` | auto | Fixed card height (e.g. `600`, `"600px"`, `"80vh"`). Omit to fill the container (400 px at least). When the player is too short for everything, the cover shrinks first, then the player scrolls: the output row is never cut off. |
| `entity` | `string` | — | Pre-select a media_player entity. User's runtime choice is saved in localStorage. With `show_device_select: false`, this output is fixed: it wins over the device's saved or pinned output. |
| `profile` | `string` | — | Name (or id) of the [profile](#one-home-assistant-user-several-profiles-shared-tablets) this card runs as, among those its Home Assistant user may use. Empty: the user's default profile. |
| `show_device_select` | `boolean` | `true` | Show the output row at the bottom of the player tab (and in the playlist tab's mini player). Set to `false` to hide it. Hidden anyway when only one player is available (nothing to choose); shown with "No player found" when there is none. |
| `volume_controls` | `string` | `auto` | Per-speaker volume rows (button next to the player's volume slider, when the card controls a group): `slider`, `buttons` (– / + by 2 %, no slider) or `both`, on every screen. `auto`: slider and buttons on a phone, slider alone on a computer. |
| `show_other_players` | `boolean` | `false` | Also offer Home Assistant media players that are not Music Assistant players (Echo, TV, browser_mod…) — in the output panel, to control them only (no **+ / −** or **⇥**), since they can't play Music Assistant's queue or join its groups. |
| `devices` | `map` | — | Per-output overrides, keyed by entity ID: `name` (short name shown in the card), `icon` (`mdi:…`), `hidden: true` (never offered by this card). Editable in the visual editor's **Outputs** section. |

```yaml
devices:
  media_player.squeeze_salle_d_eau: { name: Bathroom, icon: mdi:shower }
  media_player.web_chrome_on_linux: { hidden: true }
```

### Nav bar layout

Control the position and alignment of the navigation bar with the `nav_bar` object:

| Option | Type | Default | Values | Description |
|---|---|---|---|---|
| `nav_bar.position` | `string` | `top` | `top` / `bottom` / `left` / `right` | Where the nav bar is rendered relative to the card content |
| `nav_bar.align` | `string` | `start` | `start` / `center` / `end` / `space-between` | How tabs are distributed along the nav bar |
| `nav_bar.hidden` | `boolean` | `false` | `true` / `false` | Hides the nav bar entirely: the card shows its default tab only |

```yaml
nav_bar:
  position: bottom    # top | bottom | left | right
  align: center       # start | center | end | space-between
```

---

## Exposed tab — drive the card from outside

A card can hand its tab over to Home Assistant: give it a `card_id` and `expose_tab: true`, and My Music Library creates the entity **`select.mml_<card_id>_tab`** ("MML tab lab"):

```yaml
type: custom:my-music-library-card
card_id: lab
expose_tab: true
nav_bar: { hidden: true }       # your own buttons instead, see below
tabs:
  - type: player
    id: lecteur
  - type: library
    id: biblio
    sections: [artists, albums, playlists, radios]
  - type: library
    id: recos
    sections: [flows, recommended, recently_played, recently_added]
  - type: search
```

- **state** = id of the tab shown (see [Tab id](#tab-id); giving your tabs an `id` keeps it stable). **Options** = the card's panel tabs (not `settings`). Attribute `tab_labels`: `{id: label}`.
- **changing it** (`select.select_option` from a button, a script, an automation) switches the card. An option that is not one of the card's tabs is refused, as for any `select`.
- **one tab per `card_id`, on every screen**: when the tab changes on one screen, every card with that `card_id` open elsewhere follows. To keep two screens independent, give their cards different `card_id`s.
- the state means **"last tab shown"**, not "someone is looking": it stays after the page is closed and after a restart. When the card loads, it opens on the entity's tab (it wins over `default_tab`); without a valid state, on `default_tab`, which it then publishes.
- the state change carries the Home Assistant user who changed tab from the card (`trigger.to_state.context.user_id` in an automation).
- the card's own nav bar keeps working (and updates the entity); `nav_bar.hidden: true` is for when you build your own.
- in the visual editor: **Card id** and **Expose the tab in Home Assistant**, with the entity that will be created.

The entity is created the first time the card is displayed, by whoever displays it (any Home Assistant user: tablets are often not administrators), and kept across restarts. At most 20 exposed cards; beyond that, the card shows an error. To remove one: **Settings → Devices & services → My Music Library → Configure**, step **Exposed cards**. A card still configured with `expose_tab` creates it again the next time it is displayed: remove `expose_tab` from it first. Profiles and allowed outputs are not involved: changing tab plays nothing.

### Your own nav bar (button-card)

One card, a row of [button-card](https://github.com/custom-cards/button-card) buttons that change the tab and light up on the current one:

```yaml
type: vertical-stack
cards:
  - type: horizontal-stack
    cards:
      - type: custom:button-card
        entity: select.mml_lab_tab
        name: Player
        icon: mdi:play-circle
        show_state: false
        tap_action:
          action: perform-action
          perform_action: select.select_option
          target: { entity_id: select.mml_lab_tab }
          data: { option: lecteur }
        state:
          - value: lecteur
            styles:
              card: [{ background-color: var(--primary-color) }]
              name: [{ color: var(--text-primary-color) }]
              icon: [{ color: var(--text-primary-color) }]
      - type: custom:button-card
        entity: select.mml_lab_tab
        name: Library
        icon: mdi:music-box-multiple
        show_state: false
        tap_action:
          action: perform-action
          perform_action: select.select_option
          target: { entity_id: select.mml_lab_tab }
          data: { option: biblio }
        state:
          - value: biblio
            styles:
              card: [{ background-color: var(--primary-color) }]
              name: [{ color: var(--text-primary-color) }]
              icon: [{ color: var(--text-primary-color) }]
      # … one button per tab (recos, search)
  - type: custom:my-music-library-card
    card_id: lab
    expose_tab: true
    nav_bar: { hidden: true }
    tabs: [...]               # as above
```

A button can also stay inside the card with `mml_navigate_tab`; going through the entity is what lets the other screens, conditional cards and automations follow.

### A card next to a given tab

Any card outside My Music Library can follow the tab, e.g. show the room's lights only next to the player:

```yaml
type: conditional
conditions:
  - condition: state
    entity: select.mml_lab_tab
    state: lecteur
card:
  type: entities
  entities: [light.living_room]
```

### Open a tab from an automation

```yaml
alias: Recommendations in the morning
triggers:
  - trigger: time
    at: "08:00:00"
actions:
  - action: select.select_option
    target: { entity_id: select.mml_lab_tab }
    data: { option: recos }
```

---

## Button Actions

Button tabs and legacy nav buttons support `tap_action`, `hold_action`, and `double_tap_action`.

### Button properties

| Property | Type | Description |
|---|---|---|
| `icon` | `string` | MDI icon name (e.g. `mdi:home`). Falls back to the entity's icon if `entity` is set. |
| `name` | `string` | Tooltip label shown on hover. |
| `entity` | `string` | HA entity ID. When provided the button highlights when the entity is `on`, `playing`, `active` or `home`. |
| `width` | `number \| string` | Button width override (px or CSS value). |
| `height` | `number \| string` | Button height override. |
| `tap_action` | `Action` | Action fired on a single click. |
| `hold_action` | `Action` | Action fired after holding for 500 ms. |
| `double_tap_action` | `Action` | Action fired on a double-click. |

### Action object

| `action` | Description | Extra fields |
|---|---|---|
| `none` | Do nothing. | — |
| `toggle` | Toggle an entity on/off. | `entity_id` (defaults to button's `entity`) |
| `more-info` | Open the More Info dialog. | `entity_id` |
| `navigate` | Navigate to a HA path. | `navigation_path: /lovelace/0` |
| `url` | Open a URL. | `url_path: https://…`, `new_tab: true` |
| `call-service` / `perform-action` | Call a HA service. | `perform_action: domain.service`, `data: {}`, `target: {}` |
| `assist` | Open the Assist dialog. | — |
| `mml_navigate_tab` | Navigate to a MML tab. | `tab:` a [tab id](#tab-id) (`biblio`, `library-1`…) or a type (`player` / `search` / `library` / `playlist` / `settings`…: the first tab of that type) |
| `mml_navigate_section` | Scroll to a library section. | `section: artists` / `albums` / `playlists` / `tracks` / `radios` / `recently_played` / `recently_added` / `recommended` / `flows` |
| `mml_control` | Trigger a player control. | `command: play_pause` / `next` / `prev` / `shuffle` / `repeat` / `mute` |

---

## Full Configuration Example

```yaml
type: custom:my-music-library-card
default_tab: player
height: 650
entity: media_player.kitchen_speaker
tabs:
  - type: button
    icon: mdi:home
    name: Home
    tap_action:
      action: navigate
      navigation_path: /lovelace/home

  - type: player

  - type: search

  - type: library
    sections:
      - artists
      - albums
      - playlists
      - tracks
      - radios

  - type: playlist
    playlist_uri: "library://playlist/123"
    playlist_label: "Chill mix"

  - type: button
    icon: mdi:lightbulb
    name: Lights
    entity: light.living_room
    tap_action:
      action: toggle
    hold_action:
      action: more-info

  - type: settings
```

---

## Actions and entities

### Media players

My Music Library creates one `media_player` entity per Music Assistant player (entity ID derived from the player name). They support play / pause / stop, previous / next, seek, volume (set, step, mute), shuffle, repeat, turn on / off, `media_player.play_media`, `media_player.clear_playlist` (empties the queue), announcements (`tts.speak`, `announce: true`) and grouping (join / unjoin, when the player supports it). Each entity exposes a `mass_player_id` attribute (the Music Assistant player ID) and `queue_dynamic`: `true` while the queue plays a dynamic source (radio, dynamic playlist).

**Shuffle and repeat on a dynamic queue** — Music Assistant imposes shuffle there and locks both settings. Asking for the state the queue is already in (`shuffle_set` with `shuffle: true`) does nothing and raises no error; a real change is refused with Music Assistant's message. When a script **replaces** a radio or a dynamic playlist with something to shuffle, a `shuffle_set` before `play_media` is lost (Music Assistant drops the shuffle the dynamic source imposed): pass `shuffle` in the play command instead, see below.

### Exposed tab

`select.mml_<card_id>_tab`, one per [exposed card](#exposed-tab--drive-the-card-from-outside): the tab it shows, which `select.select_option` changes.

### Announcements and text-to-speech

My Music Library players accept announcements, played by Music Assistant itself: the player stops, the announcement plays, then the music **resumes where it was** (a paused player stays paused, at the same position). The pre-announce chime and the announcement volume follow the player's settings in Music Assistant (**Settings > Players > the player > Announcements**).

Speak a text with any Home Assistant TTS engine:

```yaml
action: tts.speak
target:
  entity_id: tts.piper
data:
  media_player_entity_id: media_player.kids_room
  message: Time for bed!
```

Or play a sound file (any `http(s)` URL, or a media source such as `media-source://media_source/local/bell.mp3`):

```yaml
action: media_player.play_media
target:
  entity_id: media_player.kids_room
data:
  media_content_id: http://192.168.1.10:8123/local/bell.mp3
  media_content_type: music
  announce: true
  extra:
    use_pre_announce: false   # optional: chime before the announcement
    announce_volume: 40       # optional: volume (0-100) for the announcement only
```

Music Assistant downloads the announcement from Home Assistant: Home Assistant's URL (**Settings > System > Network**, local network) must be reachable from the Music Assistant server.

### `my_music_library.play_media`

Plays a Music Assistant item on one of these players.

| Field | Required | Description |
|---|---|---|
| `media_id` | yes | URI of a Music Assistant item (e.g. `library://playlist/16`), a stream URL, or a name to look up |
| `enqueue` | no | `play` (default), `replace`, `next`, `replace_next` or `add` |
| `radio_mode` | no | Keep playing similar tracks once the queue is finished |
| `start_item` | no | With an album or a playlist: URI of the track to start from (e.g. `library://track/42`); the tracks before it are left out, the following ones play next |
| `shuffle` | no | `true` / `false`: shuffle state the media plays in, set before it is loaded (the first track is random too). Works even when the queue was playing a radio or a dynamic playlist. Also accepted by `media_player.play_media` as `extra: {shuffle: true}` |
| `profile` | no | Play with that profile's Music Assistant account (profile id). Only one of the profiles the calling user [may use](#one-home-assistant-user-several-profiles-shared-tablets); used by the card |

```yaml
action: my_music_library.play_media
target:
  entity_id: media_player.living_room
data:
  media_id: https://stream.radiofrance.fr/fipreggae/fipreggae_hifi.m3u8
```

A wake-up playlist, shuffled, whatever the player was playing before:

```yaml
action: my_music_library.play_media
target:
  entity_id: media_player.bedroom
data:
  media_id: library://playlist/28
  enqueue: replace
  shuffle: true
```

Replaces `music_assistant.play_media` from the official integration (no `media_type` field: Music Assistant resolves the type itself).

### `my_music_library.transfer_queue`

Moves what a player is playing — same track, same position — to one or more other players ("the music follows me"). With several targets, the first one leads a group of them all. The source stops. Same as the output panel's **⇥** button.

| Field | Required | Description |
|---|---|---|
| `targets` | yes | My Music Library players that take over the music |

```yaml
action: my_music_library.transfer_queue
target:
  entity_id: media_player.living_room   # the source
data:
  targets:
    - media_player.office
```

---

## Troubleshooting

If something isn't working as expected:

1. **Enable debug logging** — go to **Settings > Devices & Services > My Music Library > Configure** and turn on **"Enable debug logging"**
2. **Reproduce the issue**
3. **Collect logs:**
   - **Backend (HA logs):** Settings > System > Logs, filter by `my_music_library`
   - **Frontend (browser console):** press F12, Console tab, filter by `[MML]`
4. **Open an issue** on [GitHub](https://github.com/Patafoin/ha-my-music-library/issues) — the issue template will guide you through what to include
5. **Disable debug logging** when done

### Common issues

| Problem | Solution |
|---|---|
| Card shows "configuration error" after update | Hard refresh: Ctrl+Shift+R |
| Card shows "Music Assistant reconnection needed" | The integration can't reach Music Assistant: check the server is running, then answer the re-authentication prompt (Settings > Devices & Services) with a valid URL and token |
| Re-authentication prompt after updating from 3.x | Expected: 4.x needs a Music Assistant API token — see [Upgrading from 3.x](#upgrading-from-3x) |
| Players have `_2` / `_3` suffixes | The official Music Assistant integration still owns the original IDs — use the fix in Settings > Repairs (see [Upgrading from 3.x](#upgrading-from-3x)) |
| An automation using `music_assistant.play_media` fails | That action only works on the official integration's entities: use `my_music_library.play_media` |
| Library is empty | The library only shows favorites by default: favorite some items in Music Assistant, set `favorites_only: false` on the library tab, or use Search / Browse mode; also try the source filter (All / Local / Streaming) |
| No players found | Make sure at least one My Music Library media player entity is enabled and not `unavailable` |
| Old copies of a player (`_2`, `_3`, unavailable) after a device came back | Music Assistant saw it under a new identifier (for Squeezelite: its MAC address — set a fixed one in the player's settings). Delete the old ones from Settings > Repairs (if the option *Report players gone from Music Assistant* is on), or from their device page |
| Players missing from picker | Check that they're not in the hidden players list (integration options), and — with [profiles](#profiles--one-music-assistant-account-per-user) — that they're ticked in the user's profile (**Allowed outputs**), or, with none ticked, allowed by the player filter of their Music Assistant account |
| A user sees someone else's library | They have no profile (they use the setup account), or their profile's token was created by another Music Assistant user: create the token while logged in as them (see [Profiles](#profiles--one-music-assistant-account-per-user)) |
| "Not connected" banner for one user only | Their profile's token was revoked or expired (Music Assistant tokens last one year): open the profile (⋮ > Reconfigure) and paste a new token |

---

## Project Structure

```
custom_components/my_music_library/
├── __init__.py          # Integration setup, static paths, Lovelace resource registration,
│                        # WebSocket command (my_music_library/config),
│                        # per-player queue and favorite-group storage (Store),
│                        # debug mode toggle
├── manifest.json        # Integration metadata (version, dependencies)
├── config_flow.py       # UI configuration flow (setup: URL + token, re-authentication,
│                        # options: default player, hidden players, missing players alert, debug mode;
│                        # profiles: Music Assistant token ↔ Home Assistant users)
├── mass_connection.py   # Own Music Assistant connections (connect, listen, auto-reload)
├── profiles.py          # Profiles: one Music Assistant connection per profile, per-request profile
├── entity.py            # Base entity for Music Assistant players
├── media_player.py      # media_player platform + play_media / transfer_queue actions
├── queue_push.py        # Relays Music Assistant queue events to the card (WebSocket subscription)
├── queue_watchdog.py    # Resumes queues stopped after a track (Music Assistant 2.10.5 and earlier)
├── duplicates.py        # Detects duplicates with the official integration, swaps entity IDs
├── missing_players.py   # Media players whose Music Assistant player is gone (removal, Repairs issue)
├── repairs.py           # Repairs fix flows (duplicates, players that no longer exist)
├── services.yaml        # Action descriptions
├── const.py             # Domain constants
├── api.py               # HTTP views for the card (search, library, browse, subitems, queue, outputs → MA)
├── outputs.py           # Output panel backend: outputs, transfer, group members, group volume, power, favorite groups
├── strings.json         # UI translation source
├── brand/
│   ├── icon.png         # Integration icon 256x256
│   ├── icon@2x.png      # Integration icon 512x512
│   ├── logo.png         # Logo 256x256 (home-assistant/brands)
│   └── logo@2x.png      # Logo 512x512 (home-assistant/brands)
├── translations/
│   ├── en.json
│   ├── fr.json
│   └── de.json
└── www/
    └── my-music-library-card.js   # Lovelace custom element (vanilla JS, no build step)
```

---

## Changelog

See [CHANGELOG.md](https://github.com/Patafoin/ha-my-music-library/blob/main/CHANGELOG.md).

---

## License

MIT
