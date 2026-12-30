# Plugin Releases

This branch contains all published plugin releases.

## Quick Access

- [manifest.json](./manifest.json) - Complete plugin registry with metadata
- [metadata/](./metadata/) - Per-plugin manifests and READMEs

## Available Plugins

| Plugin | Version | Author | License | Description |
|--------|---------|-------|---------|-------------|
| [`AerioTV Presets`](#aeriotv-presets) | `0.0.8` | jonzey231 | AGPL-3.0-or-later | Preconfigure a user's AerioTV favorites, group order, hidden groups, and settings. Their AerioTV devices offer Dispatcharr Sync on first launch and start from this setup. Requires AerioTV 1.8.45 or newer on Apple devices and AerioTV for Android 0.5.14 or newer. |
| [`Audio Buffer Tuner`](#audio-buffer-tuner) | `0.4.2` | CtznSniiips | MIT | Speeds up channel startup for low-bitrate (usually audio only) streams by lowering the TS-proxy prebuffer for chosen Channel Groups. |
| [`Automap Channelarr`](#automap-channelarr) | `0.4.2` | Megamannen | Artistic-2.0 | Deterministic rule-based channel mapper: pools each M3U group's streams by normalized name and lays them out as channels from a configured start number. Event groups become schedule-ordered, self-cleaning channel blocks. Replaces the built-in automapper. |
| [`Channel Mapparr`](#channel-mapparr) | `1.26.3611706` | PiratesIRC | MIT | Standardizes broadcast (OTA) and premium/cable channel names using network data and channel lists. Supports M3U stream import, category organization, and fuzzy matching across about 43,100 channels in 13 countries. |
| [`Channel Name Cleaner`](#channel-name-cleaner) | `0.2.0` | noodlemctwoodle | MIT | Clean up messy IPTV channel names — strip pipe/bracket quality tags (| HD |, (1080p), [VIP]) and junk separators, with a dry-run preview, per-group scope, a protect-list, a collision strategy, stats, bulk apply, undo and an optional scheduler. |
| [`Clapparr`](#clapparr) | `1.3.0` | v8eta | MIT | The metadata slate for your DVR: writes Kodi/Plex NFO sidecars, posters and episode thumbnails so recordings present with real titles, summaries and artwork instead of 'Episode 08-18'. |
| [`Could Not Dispatch`](#could-not-dispatch) | `0.8.0` | PilaScat | MIT | Plays a looping image or video when every stream on a channel has failed, so viewers see a message instead of an error. It can show a second card when the provider is full, list the channels in use, and send channels back to their stream. |
| [`Decypharr VOD`](#decypharr-vod) | `1.0.7` | Tw1zT3d2four7 | MIT | Native Dispatcharr VOD integration for Decypharr media, providing automatic scanning and organization of movies, series, seasons, and episodes. |
| [`Dispatcharr Exporter`](#dispatcharr-exporter) | `3.4.0` | sethwv | MIT | Expose Dispatcharr metrics in Prometheus exporter-compatible format for monitoring |
| [`Ranked Matchups (Top Games)`](#ranked-matchups-top-games-) | `2.0.2` | Jacob-Lasky | MIT | Never miss a good game. Scores every upcoming game across 39 leagues, tours and competitions (22 of them soccer, plus NFL, NBA, MLB, NHL, NCAA D1 football and basketball, UFC, boxing, tennis, golf and motorsport), then builds a Top Matchups group holding only the ones worth watching and shows why each game ranked where it did in its EPG description. Finished games can clear themselves out and be replaced from a bench of the next-best fixtures. |
| [`Dispatcharr2OTel`](#dispatcharr2otel) | `0.1.0` | rknightion | MIT | Exports Dispatcharr metrics, logs and traces over OTLP/HTTP to any OpenTelemetry backend, with no extra dependencies. |
| [`Dispatchwrapparr`](#dispatchwrapparr) | `1.7.9` | jordandalley | MIT | An intelligent DRM/Clearkey capable stream profile for Dispatcharr |
| [`Dustarr`](#dustarr) | `1.26.3302105` | PiratesIRC | MIT | Records which channels are actually watched and reports the ones that are not, so you can turn off the dead weight in your lineup. Read only: it never changes a channel and never contacts your provider. |
| [`EPG & Sports Editor`](#epg-sports-editor) | `0.6.09` | jstevenscl | MIT | Transform and clean your EPG data using regex and find/replace rules. Creates virtual copies of your sources — originals are never touched. Fills placeholder schedules for channels with no EPG, and includes a Sports Editor: automatically renames Auto Channel Sync-created sports channels, assigns matchup logos, and generates real Pregame/Live/Postgame EPG data by matching against a live public schedule (93 leagues — every major US team sport, 30+ soccer competitions, tennis, golf, NASCAR, F1, UFC/MMA/boxing/darts, and more). Renamed from EPGeditARR; existing installs carry their settings forward automatically. |
| [`EPG Janitor`](#epg-janitor) | `1.26.3611438` | PiratesIRC | MIT | Scans for channels with EPG assignments but no program data. Auto-matches EPG to channels using intelligent fuzzy matching with aliases, removes EPG from hidden channels, and manages EPG assignments. |
| [`Fantasy Scoreboard for ESPN`](#fantasy-scoreboard-for-espn) | `1.14.2` | jasonjday | MIT | A live TV channel of this week's scores for your ESPN Fantasy Football leagues. Unofficial; not affiliated with ESPN. |
| [`Event Channel Managarr`](#event-channel-managarr) | `1.26.3611911` | PiratesIRC | MIT | Automates channel visibility by hiding channels without events and showing those with events, based on EPG data and channel names. Optionally manages dummy EPG for channels without real EPG. |
| [`Gluetun Rotate`](#gluetun-rotate) | `0.7.0` | PilaScat | MIT | Moves Gluetun to another VPN server when the IPTV provider refuses the current exit address. |
| [`Guide Watchdog`](#guide-watchdog) | `1.3.0` | funkasaur | MIT | Alerts when an EPG source or M3U account fails to refresh or goes stale, a source is about to run out of listings, or guide coverage drops; one alert when it starts, one when it clears. |
| [`IPTV Checker`](#iptv-checker) | `1.26.3611656` | PiratesIRC | MIT | A Dispatcharr Plugin that goes through a playlist to check IPTV channels |
| [`Lineuparr`](#lineuparr) | `1.26.3581154` | PiratesIRC | MIT | Mirror real-world provider channel lineups by creating channel groups, channels, and fuzzy-matching IPTV streams to them. |
| [`Logo Library`](#logo-library) | `0.2.1` | sethwv | MIT | Assign channel logos from a catalog (like the tv-logo/tv-logos repo) using manual mappings or group-based automatic matching. |
| [`M3U Expiration Notifier`](#m3u-expiration-notifier) | `1.0.0` | barryanderson | MIT | Checks your M3U account expiration dates on a schedule and emails you before (and when) they expire. |
| [`Multiview`](#multiview) | `0.7.1` | sethwv | MIT | Tile multiple Dispatcharr channel streams into multi-view outputs using FFmpeg |
| [`Newsflasharr`](#newsflasharr) | `1.26.2832058` | PiratesIRC | MIT | Central notification service: other plugins drop events, Newsflasharr routes them to Discord, a webhook, ntfy, Apprise, email, a Dispatcharr Connect Integration, or an on-screen banner over live TV, with deduplication, storm throttling, quiet hours and per-channel retry. |
| [`NHL Tonight`](#nhl-tonight) | `1.3.0` | mstanka11 | MIT | Companion for the NHL Tonight info channel: creates the channel, guide and stream, and keeps the container's settings and channel numbers in sync. |
| [`Packet Slapper`](#packet-slapper) | `2.7.0` | write-erase | MIT | Runs scheduled or on-demand Ookla speedtests through Dispatcharr's own network connection, with alerts and optional Discord posts and Prometheus metrics. |
| [`PWS - Pirate Weatharr Station`](#pws-pirate-weatharr-station) | `1.8.3` | dexdeadly | MIT | TV-style weather channels powered by the Pirate Weather API & NOAA. Runs up to three stations, each with its own location and Dispatcharr channel. |
| [`Profilarr`](#profilarr) | `2.1.6` | Tw1zT3d2four7 | MIT | Hybrid ffmpeg + cvlc stream profiles. ffmpeg fetches the provider stream directly with a custom user-agent and reconnect handling, and regenerates timestamps (+genpts+igndts+discardcorrupt); cvlc then buffers and delivers the already-clean stream, so downstream players don't freeze on a CDN-hiccup discontinuity. |
| [`reservoarr`](#reservoarr) | `6.13.0` | brko7 | MIT | Delay-buffer stream profile that absorbs IPTV CDN gaps so Plex Live TV stops dying |
| [`Segmentarr`](#segmentarr) | `1.5.7` | Tw1zT3d2four7 | MIT | HLS-segmenting stream profile for Dispatcharr: splits XC/URL provider streams into segments, repairs timestamp breaks, and delivers clean MPEG-TS through cvlc to a matching Output Profile. |
| [`Stream Dripper`](#stream-dripper) | `2.0.0` | Megamannen | Artistic-2.0 | Automatically drops all active streams once per day at a configured time, with a manual drop-now button. |
| [`Stream Guard`](#stream-guard) | `1.2.4` | funkasaur | MIT | Alerts when channels silently start playing a different stream (hash-key changes, provider renumbering) and can put the old streams back. |
| [`Stream-Mapparr`](#stream-mapparr) | `1.26.3611656` | PiratesIRC | MIT | Automatically add matching streams to channels based on name similarity and quality precedence. Supports unlimited stream matching, channel visibility management, and CSV export cleanup. |
| [`Stream Probe`](#stream-probe) | `1.2.3` | funkasaur | MIT | Plays each channel for a few seconds through Dispatcharr's own proxy, one at a time, and records resolution, codec, frame rate and bitrate on the stream that served it. Connection limits are respected, so a busy account is skipped, never kicked. Report-only. |
| [`Stream Usage`](#stream-usage) | `0.3.1` | funkasaur | MIT | Track sampled streaming traffic and watch time by user and channel. |
| [`Tablo Tuner`](#tablo-tuner) | `0.1.2` | jkoehler11 | MIT | Connects a legacy Tablo through tablo-bridge: creates the M3U account, XMLTV source, channels and EPG mapping, and keeps them in sync. |
| [`Telecastarr`](#telecastarr) | `0.4.1` | mdisturbed | MIT | Turns your own movies and shows into TV-style channels with guide data: loop a folder, pick by decade, genre or actor, or follow a weekly schedule. Also plays public domain films. |
| [`Telegram Alerts`](#telegram-alerts) | `0.4.5` | R3XCHRIS | MIT | Push Dispatcharr channel/stream/VOD events to a Telegram chat via a bot. Includes a manual test action, per-event toggles, and an optional cron-driven daily report (public IP + geo + speedtest + activity + source health). |
| [`Ticker`](#ticker) | `0.7.02` | jstevenscl | MIT | Dynamic text overlays for IPTV channels — Satellite Radio Now Playing, Sports Ticker, Custom Text, EAS/JAS Weather Alerts |
| [`Title Swapper`](#title-swapper) | `1.5.0` | 2Pixelated | MIT | See who is playing right in your guide. Replaces generic sports titles like "College Football" with the matchup, such as "Pop-Tarts Bowl: Oklahoma State vs. Clemson". Works on your real EPG with no virtual sources, and undoes everything if you remove it. |
| [`Twitcharr`](#twitcharr) | `1.4.5` | eliasbruno124-dev | MIT | Twitch live-TV plugin for Dispatcharr with automatic channels, streams, XMLTV guide data and Streamlink playback. |
| [`UK Sport on TV`](#uk-sport-on-tv) | `0.3.0` | petebutty | MIT | Which channel shows each UK football match, weeks ahead: UK TV (Sky Sports, TNT Sports, Premier Sports, BBC, ITV…, from live-footballontv.com), and club channels (Celtic TV, Hearts TV…) for the home club's games UK TV doesn't show. Added to those channels' guides at each match's time (gaps only) and kept for players such as Viewarr. Polite, cached fetching. |
| [`Underfed`](#underfed) | `0.12.0` | PilaScat | MIT | Moves a channel off a source that is starving it, drifting its sound, missing whole stretches, looping on corrupt packets or refusing it: to the next source when the stream arrives at a fraction of its bitrate, with its timestamps apart, with holes in its picture or sound or forcing reconnect after reconnect, to the back of the chain when the provider answers 403 or closes the connection without sending a byte. |
| [`Viewarr`](#viewarr) | `0.6.18` | petebutty | MIT | The server half of Viewarr: does the sports and guide work once for the whole house, puts each channel's best stream first, acts on reports from the TVs, so every TV is quicker and keeps working with the TVs off. |
| [`VOD Manager`](#vod-manager) | `2.6.5` | oxios0x00 | MIT | Curates Dispatcharr's VOD catalogue from vod-probe's measurements: keeps the versions matching your quality/language settings and prunes the rest. Optional .strm generation for Emby/Jellyfin. Needs vod-probe. Dry-run by default. |
| [`VOD Probe`](#vod-probe) | `1.3.4` | oxios0x00 | MIT | Probes the real quality of each VOD relation (movies and every episode of every series version) with ffprobe in a background task and writes it into the relation's custom_properties, so every tool reading Dispatcharr's API can use it. Can also backfill missing tmdb_id/imdb_id from the provider's per-title detail endpoint, merging safely into an existing catalogue entry when one already has the id. Dry run by default. |
| [`VOD Prunarr`](#vod-prunarr) | `1.8.3` | kristopherkick | MIT | Remove unwanted VOD movies and series by rule, along with their .strm files, so media servers like Jellyfin stay fast. |
| [`YouTube Channels`](#youtube-channels) | `0.3.2` | mdisturbed | MIT | Turns each listed YouTube channel into a TV-style channel that loops its newest videos from files stored on this server, with guide data. |
| [`YouTubearr`](#youtubearr) | `1.40.1` | jeff-gooch | Unlicense | Zero-dependency YouTube livestream plugin with automatic monitoring and configurable numbering |
| [`YuleLog`](#yulelog) | `0.2.20` | CtznSniiips | MIT | A Dispatcharr plugin for homemade Yule Log channels: a crackling fireplace (or any video or channel) with your own music on top, and a now-playing card with album art. |

---

### [AerioTV Presets](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/aeriotv-presets/README.md)

**Version:** `0.0.8` | **Author:** jonzey231 | **Last Updated:** Nov 13 2026, 20:03 UTC

Preconfigure a user's AerioTV favorites, group order, hidden groups, and settings. Their AerioTV devices offer Dispatcharr Sync on first launch and start from this setup. Requires AerioTV 1.8.45 or newer on Apple devices and AerioTV for Android 0.5.14 or newer.

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue?style=flat-square)](https://spdx.org/licenses/AGPL-3.0-or-later.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jonzey231/AerioTVPresets)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.33.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.0.8`)](https://github.com/Dispatcharr/Plugins/releases/download/aeriotv-presets-0.0.8/aeriotv-presets-0.0.8.zip)
- [All Versions (7 available)](./metadata/aeriotv-presets)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/aeriotv-presets) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/aeriotv-presets/README.md) | **Last Change:** [`221dcd55`](https://github.com/Dispatcharr/Plugins/commit/221dcd559adc08adc8019630368a45cbcbfdf7e4)

---


### [Audio Buffer Tuner](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/audio-buffer-tuner/README.md)

**Version:** `0.4.2` | **Author:** CtznSniiips | **Last Updated:** Nov 17 2026, 17:06 UTC

Speeds up channel startup for low-bitrate (usually audio only) streams by lowering the TS-proxy prebuffer for chosen Channel Groups.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1549510259775635536) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/CtznSniiips/audio-buffer-tuner)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.31.0-brightgreen?style=flat-square) ![Dispatcharr max](https://img.shields.io/badge/Dispatcharr_max-v0.34.1-orange?style=flat-square)

**Downloads:**
- [Latest Release (`0.4.2`)](https://github.com/Dispatcharr/Plugins/releases/download/audio-buffer-tuner-0.4.2/audio-buffer-tuner-0.4.2.zip)
- [All Versions (4 available)](./metadata/audio-buffer-tuner)

**Maintainers:** CtznSniiips | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/audio-buffer-tuner) | **Last Change:** [`81602d08`](https://github.com/Dispatcharr/Plugins/commit/81602d0812854e7c5a0160d11cbadc485750f45c)

---


### [Automap Channelarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/automap-channelarr/README.md)

**Version:** `0.4.2` | **Author:** Megamannen | **Last Updated:** Nov 01 2026, 16:20 UTC

Deterministic rule-based channel mapper: pools each M3U group's streams by normalized name and lays them out as channels from a configured start number. Event groups become schedule-ordered, self-cleaning channel blocks. Replaces the built-in automapper.

[![License: Artistic-2.0](https://img.shields.io/badge/License-Artistic--2.0-blue?style=flat-square)](https://spdx.org/licenses/Artistic-2.0.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Megamannen/dispatcharr-plugins/)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.4.2`)](https://github.com/Dispatcharr/Plugins/releases/download/automap-channelarr-0.4.2/automap-channelarr-0.4.2.zip)
- [All Versions (2 available)](./metadata/automap-channelarr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/automap-channelarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/automap-channelarr/README.md) | **Last Change:** [`6ff35461`](https://github.com/Dispatcharr/Plugins/commit/6ff35461444b88cf3890c91197b15b06ed449b8b)

---


### [Channel Mapparr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/channel-mapparr/README.md)

**Version:** `1.26.3611706` | **Author:** PiratesIRC | **Last Updated:** Dec 27 2026, 18:27 UTC

Standardizes broadcast (OTA) and premium/cable channel names using network data and channel lists. Supports M3U stream import, category organization, and fuzzy matching across about 43,100 channels in 13 countries.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1422963882548265110) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-Channel-Maparr-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3611706`)](https://github.com/Dispatcharr/Plugins/releases/download/channel-mapparr-1.26.3611706/channel-mapparr-1.26.3611706.zip)
- [All Versions (10 available)](./metadata/channel-mapparr)

**Maintainers:** PiratesIRC | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/channel-mapparr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/channel-mapparr/README.md) | **Last Change:** [`db4935ba`](https://github.com/Dispatcharr/Plugins/commit/db4935ba17f63fa0c273b2ef733e032f5005ecb3)

---


### [Channel Name Cleaner](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/channel-name-cleaner/README.md)

**Version:** `0.2.0` | **Author:** noodlemctwoodle | **Last Updated:** Oct 25 2026, 23:26 UTC

Clean up messy IPTV channel names — strip pipe/bracket quality tags (| HD |, (1080p), [VIP]) and junk separators, with a dry-run preview, per-group scope, a protect-list, a collision strategy, stats, bulk apply, undo and an optional scheduler.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/noodlemctwoodle/dispatcharr-channel-name-cleaner)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.2.0`)](https://github.com/Dispatcharr/Plugins/releases/download/channel-name-cleaner-0.2.0/channel-name-cleaner-0.2.0.zip)
- [All Versions (1 available)](./metadata/channel-name-cleaner)

**Maintainers:** noodlemctwoodle | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/channel-name-cleaner) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/channel-name-cleaner/README.md) | **Last Change:** [`e59d4dc6`](https://github.com/Dispatcharr/Plugins/commit/e59d4dc67585aa93c278f17bb7307f8cdd539dc8)

---


### [Clapparr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/clapparr/README.md)

**Version:** `1.3.0` | **Author:** v8eta | **Last Updated:** Aug 22 2026, 22:50 UTC

The metadata slate for your DVR: writes Kodi/Plex NFO sidecars, posters and episode thumbnails so recordings present with real titles, summaries and artwork instead of 'Episode 08-18'.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/v8eta/clapparr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.3.0`)](https://github.com/Dispatcharr/Plugins/releases/download/clapparr-1.3.0/clapparr-1.3.0.zip)
- [All Versions (1 available)](./metadata/clapparr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/clapparr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/clapparr/README.md) | **Last Change:** [`41752afd`](https://github.com/Dispatcharr/Plugins/commit/41752afd9a5678d2f7a9a49f2209331a620e119f)

---


### [Could Not Dispatch](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/could-not-dispatch/README.md)

**Version:** `0.8.0` | **Author:** PilaScat | **Last Updated:** Nov 17 2026, 19:41 UTC

Plays a looping image or video when every stream on a channel has failed, so viewers see a message instead of an error. It can show a second card when the provider is full, list the channels in use, and send channels back to their stream.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PilaScat/could-not-dispatch)

**Downloads:**
- [Latest Release (`0.8.0`)](https://github.com/Dispatcharr/Plugins/releases/download/could-not-dispatch-0.8.0/could-not-dispatch-0.8.0.zip)
- [All Versions (10 available)](./metadata/could-not-dispatch)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/could-not-dispatch) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/could-not-dispatch/README.md) | **Last Change:** [`ef58756d`](https://github.com/Dispatcharr/Plugins/commit/ef58756d8de3605ffaeb134d0e1af0e3c75eb9a6)

---


### [Decypharr VOD](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/decypharr-vod/README.md)

**Version:** `1.0.7` | **Author:** Tw1zT3d2four7 | **Last Updated:** Oct 02 2026, 18:22 UTC

Native Dispatcharr VOD integration for Decypharr media, providing automatic scanning and organization of movies, series, seasons, and episodes.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Tw1zT3d2four7/Decypharr_vod)

**Downloads:**
- [Latest Release (`1.0.7`)](https://github.com/Dispatcharr/Plugins/releases/download/decypharr-vod-1.0.7/decypharr-vod-1.0.7.zip)
- [All Versions (9 available)](./metadata/decypharr-vod)

**Maintainers:** Tw1zT3d2four7 | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/decypharr-vod) | **Last Change:** [`2055cc80`](https://github.com/Dispatcharr/Plugins/commit/2055cc80f96ee26d0ebf3d5adfa2dd73c6bdf0d7)

---


### [Dispatcharr Exporter](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/dispatcharr-exporter/README.md)

**Version:** `3.4.0` | **Author:** sethwv | **Last Updated:** Nov 18 2026, 20:00 UTC

Expose Dispatcharr metrics in Prometheus exporter-compatible format for monitoring

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1451260201775923421) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/swvn-dispatch/dispatcharr-exporter)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.35.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`3.4.0`)](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.4.0/dispatcharr-exporter-3.4.0.zip)
- [All Versions (8 available)](./metadata/dispatcharr-exporter)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatcharr-exporter) | **Last Change:** [`2e435063`](https://github.com/Dispatcharr/Plugins/commit/2e435063184e3c2a38876a583b96a39de9706da6)

---


### [Ranked Matchups (Top Games)](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/dispatcharr-ranked-matchups/README.md)

**Version:** `2.0.2` | **Author:** Jacob-Lasky | **Last Updated:** Nov 26 2026, 15:15 UTC

Never miss a good game. Scores every upcoming game across 39 leagues, tours and competitions (22 of them soccer, plus NFL, NBA, MLB, NHL, NCAA D1 football and basketball, UFC, boxing, tennis, golf and motorsport), then builds a Top Matchups group holding only the ones worth watching and shows why each game ranked where it did in its EPG description. Finished games can clear themselves out and be replaced from a bench of the next-best fixtures.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1508938899865604167) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Jacob-Lasky/dispatcharr_ranked_matchups)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`2.0.2`)](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-ranked-matchups-2.0.2/dispatcharr-ranked-matchups-2.0.2.zip)
- [All Versions (10 available)](./metadata/dispatcharr-ranked-matchups)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatcharr-ranked-matchups) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/dispatcharr-ranked-matchups/README.md) | **Last Change:** [`56f9fa53`](https://github.com/Dispatcharr/Plugins/commit/56f9fa53c013cb8b121114aac980da83bbf92c69)

---


### [Dispatcharr2OTel](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/dispatcharr2otel/README.md)

**Version:** `0.1.0` | **Author:** rknightion | **Last Updated:** Dec 09 2026, 18:31 UTC

Exports Dispatcharr metrics, logs and traces over OTLP/HTTP to any OpenTelemetry backend, with no extra dependencies.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/rknightion/dispatcharr2otel)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.1.0`)](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr2otel-0.1.0/dispatcharr2otel-0.1.0.zip)
- [All Versions (1 available)](./metadata/dispatcharr2otel)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatcharr2otel) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/dispatcharr2otel/README.md) | **Last Change:** [`9959bdd5`](https://github.com/Dispatcharr/Plugins/commit/9959bdd5b30387463525b30606846e9419541abd)

---


### [Dispatchwrapparr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/dispatchwrapparr/README.md)

**Version:** `1.7.9` | **Author:** jordandalley | **Last Updated:** Dec 22 2026, 11:14 UTC

An intelligent DRM/Clearkey capable stream profile for Dispatcharr

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1422776847703212132) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jordandalley/dispatchwrapparr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.31.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.7.9`)](https://github.com/Dispatcharr/Plugins/releases/download/dispatchwrapparr-1.7.9/dispatchwrapparr-1.7.9.zip)
- [All Versions (10 available)](./metadata/dispatchwrapparr)

**Maintainers:** michaelmurfy | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatchwrapparr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/dispatchwrapparr/README.md) | **Last Change:** [`77b33931`](https://github.com/Dispatcharr/Plugins/commit/77b33931018f84ddbb10bd472760052e00d1bc16)

---


### [Dustarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/dustarr/README.md)

**Version:** `1.26.3302105` | **Author:** PiratesIRC | **Last Updated:** Nov 26 2026, 23:25 UTC

Records which channels are actually watched and reports the ones that are not, so you can turn off the dead weight in your lineup. Read only: it never changes a channel and never contacts your provider.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1542141054080524310) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-Dustarr-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3302105`)](https://github.com/Dispatcharr/Plugins/releases/download/dustarr-1.26.3302105/dustarr-1.26.3302105.zip)
- [All Versions (8 available)](./metadata/dustarr)

**Maintainers:** PiratesIRC | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dustarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/dustarr/README.md) | **Last Change:** [`bf84f624`](https://github.com/Dispatcharr/Plugins/commit/bf84f6245a02b58af5d4c2f458a95c8cad147304)

---


### [EPG & Sports Editor](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/epg-and-sports-editor/README.md)

**Version:** `0.6.09` | **Author:** jstevenscl | **Last Updated:** Dec 28 2026, 05:33 UTC

Transform and clean your EPG data using regex and find/replace rules. Creates virtual copies of your sources — originals are never touched. Fills placeholder schedules for channels with no EPG, and includes a Sports Editor: automatically renames Auto Channel Sync-created sports channels, assigns matchup logos, and generates real Pregame/Live/Postgame EPG data by matching against a live public schedule (93 leagues — every major US team sport, 30+ soccer competitions, tennis, golf, NASCAR, F1, UFC/MMA/boxing/darts, and more). Renamed from EPGeditARR; existing installs carry their settings forward automatically.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jstevenscl/epg-and-sports-editor)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.6.09`)](https://github.com/Dispatcharr/Plugins/releases/download/epg-and-sports-editor-0.6.09/epg-and-sports-editor-0.6.09.zip)
- [All Versions (10 available)](./metadata/epg-and-sports-editor)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/epg-and-sports-editor) | **Last Change:** [`cb962718`](https://github.com/Dispatcharr/Plugins/commit/cb9627182b765d99616d15aadd29d397961c805d)

---


### [EPG Janitor](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/epg-janitor/README.md)

**Version:** `1.26.3611438` | **Author:** PiratesIRC | **Last Updated:** Dec 27 2026, 15:50 UTC

Scans for channels with EPG assignments but no program data. Auto-matches EPG to channels using intelligent fuzzy matching with aliases, removes EPG from hidden channels, and manages EPG assignments.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1420051973994053848) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-EPG-Janitor-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3611438`)](https://github.com/Dispatcharr/Plugins/releases/download/epg-janitor-1.26.3611438/epg-janitor-1.26.3611438.zip)
- [All Versions (10 available)](./metadata/epg-janitor)

**Maintainers:** PiratesIRC | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/epg-janitor) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/epg-janitor/README.md) | **Last Change:** [`07fa1d26`](https://github.com/Dispatcharr/Plugins/commit/07fa1d26040b26fd7e0b9ed7fe621e1ad974d19a)

---


### [Fantasy Scoreboard for ESPN](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/espn-fantasy-scoreboard/README.md)

**Version:** `1.14.2` | **Author:** jasonjday | **Last Updated:** Dec 30 2026, 03:06 UTC

A live TV channel of this week's scores for your ESPN Fantasy Football leagues. Unofficial; not affiliated with ESPN.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.14.2`)](https://github.com/Dispatcharr/Plugins/releases/download/espn-fantasy-scoreboard-1.14.2/espn-fantasy-scoreboard-1.14.2.zip)
- [All Versions (2 available)](./metadata/espn-fantasy-scoreboard)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/espn-fantasy-scoreboard) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/espn-fantasy-scoreboard/README.md) | **Last Change:** [`69091765`](https://github.com/Dispatcharr/Plugins/commit/690917651e78a182810e0e92768279b5b9df6a33)

---


### [Event Channel Managarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/event-channel-managarr/README.md)

**Version:** `1.26.3611911` | **Author:** PiratesIRC | **Last Updated:** Dec 27 2026, 21:18 UTC

Automates channel visibility by hiding channels without events and showing those with events, based on EPG data and channel names. Optionally manages dummy EPG for channels without real EPG.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3611911`)](https://github.com/Dispatcharr/Plugins/releases/download/event-channel-managarr-1.26.3611911/event-channel-managarr-1.26.3611911.zip)
- [All Versions (10 available)](./metadata/event-channel-managarr)

**Maintainers:** PiratesIRC | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/event-channel-managarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/event-channel-managarr/README.md) | **Last Change:** [`f0c64996`](https://github.com/Dispatcharr/Plugins/commit/f0c6499661d3a98d5670995cfda91027b7a96c4b)

---


### [Gluetun Rotate](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/gluetun-rotate/README.md)

**Version:** `0.7.0` | **Author:** PilaScat | **Last Updated:** Dec 10 2026, 19:06 UTC

Moves Gluetun to another VPN server when the IPTV provider refuses the current exit address.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PilaScat/gluetun-rotate)

**Downloads:**
- [Latest Release (`0.7.0`)](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.7.0/gluetun-rotate-0.7.0.zip)
- [All Versions (7 available)](./metadata/gluetun-rotate)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/gluetun-rotate) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/gluetun-rotate/README.md) | **Last Change:** [`41a2b81d`](https://github.com/Dispatcharr/Plugins/commit/41a2b81de0faa2118f21a67e7222c843e91647ec)

---


### [Guide Watchdog](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/guide-watchdog/README.md)

**Version:** `1.3.0` | **Author:** funkasaur | **Last Updated:** Dec 13 2026, 12:57 UTC

Alerts when an EPG source or M3U account fails to refresh or goes stale, a source is about to run out of listings, or guide coverage drops; one alert when it starts, one when it clears.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/funkasaur/dispatcharr-guide-watchdog)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.3.0`)](https://github.com/Dispatcharr/Plugins/releases/download/guide-watchdog-1.3.0/guide-watchdog-1.3.0.zip)
- [All Versions (2 available)](./metadata/guide-watchdog)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/guide-watchdog) | **Last Change:** [`b500b54b`](https://github.com/Dispatcharr/Plugins/commit/b500b54b849a9f2a2cbcc4288f22dc3946d5b32c)

---


### [IPTV Checker](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/iptv-checker/README.md)

**Version:** `1.26.3611656` | **Author:** PiratesIRC | **Last Updated:** Dec 28 2026, 14:37 UTC

A Dispatcharr Plugin that goes through a playlist to check IPTV channels

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-IPTV-Checker-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3611656`)](https://github.com/Dispatcharr/Plugins/releases/download/iptv-checker-1.26.3611656/iptv-checker-1.26.3611656.zip)
- [All Versions (10 available)](./metadata/iptv-checker)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/iptv-checker) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/iptv-checker/README.md) | **Last Change:** [`4e28f1e2`](https://github.com/Dispatcharr/Plugins/commit/4e28f1e203f5bae8bb57b49af1ede18c47511980)

---


### [Lineuparr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/lineuparr/README.md)

**Version:** `1.26.3581154` | **Author:** PiratesIRC | **Last Updated:** Dec 24 2026, 12:10 UTC

Mirror real-world provider channel lineups by creating channel groups, channels, and fuzzy-matching IPTV streams to them.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-Lineuparr-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3581154`)](https://github.com/Dispatcharr/Plugins/releases/download/lineuparr-1.26.3581154/lineuparr-1.26.3581154.zip)
- [All Versions (10 available)](./metadata/lineuparr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/lineuparr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/lineuparr/README.md) | **Last Change:** [`2514e5b5`](https://github.com/Dispatcharr/Plugins/commit/2514e5b5408aebd1bf29fc8fbd0087e0e790ec8f)

---


### [Logo Library](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/logo-library/README.md)

**Version:** `0.2.1` | **Author:** sethwv | **Last Updated:** Dec 11 2026, 15:40 UTC

Assign channel logos from a catalog (like the tv-logo/tv-logos repo) using manual mappings or group-based automatic matching.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1570480168391282718) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/swvn-dispatch/logo-library)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.2.1`)](https://github.com/Dispatcharr/Plugins/releases/download/logo-library-0.2.1/logo-library-0.2.1.zip)
- [All Versions (5 available)](./metadata/logo-library)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/logo-library) | **Last Change:** [`8f51712e`](https://github.com/Dispatcharr/Plugins/commit/8f51712efe3cfefa4db993f24ec925e6902bfceb)

---


### [M3U Expiration Notifier](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/m3u-expiration-notifier/README.md)

**Version:** `1.0.0` | **Author:** barryanderson | **Last Updated:** Jul 17 2026, 00:26 UTC

Checks your M3U account expiration dates on a schedule and emails you before (and when) they expire.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/barryanderson/dispatcharr-m3u-expiration-notifier)

**Downloads:**
- [Latest Release (`1.0.0`)](https://github.com/Dispatcharr/Plugins/releases/download/m3u-expiration-notifier-1.0.0/m3u-expiration-notifier-1.0.0.zip)
- [All Versions (1 available)](./metadata/m3u-expiration-notifier)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/m3u-expiration-notifier) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/m3u-expiration-notifier/README.md) | **Last Change:** [`af83e505`](https://github.com/Dispatcharr/Plugins/commit/af83e5054bf456bbe78b841eabc3a3373abbbae1)

---


### [Multiview](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/multiview/README.md)

**Version:** `0.7.1` | **Author:** sethwv | **Last Updated:** Dec 15 2026, 17:13 UTC

Tile multiple Dispatcharr channel streams into multi-view outputs using FFmpeg

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1509200002407465001) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/swvn-dispatch/dispatcharr-multiview)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.7.1`)](https://github.com/Dispatcharr/Plugins/releases/download/multiview-0.7.1/multiview-0.7.1.zip)
- [All Versions (11 available)](./metadata/multiview)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/multiview) | **Last Change:** [`3e1e4745`](https://github.com/Dispatcharr/Plugins/commit/3e1e47451f7251d9e6fdcd1e0bb448d70ad340a2)

---


### [Newsflasharr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/newsflasharr/README.md)

**Version:** `1.26.2832058` | **Author:** PiratesIRC | **Last Updated:** Oct 10 2026, 21:19 UTC

Central notification service: other plugins drop events, Newsflasharr routes them to Discord, a webhook, ntfy, Apprise, email, a Dispatcharr Connect Integration, or an on-screen banner over live TV, with deduplication, storm throttling, quiet hours and per-channel retry.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1533575430400114730) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Dispatcharr-Newsflasharr-Plugin)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.2832058`)](https://github.com/Dispatcharr/Plugins/releases/download/newsflasharr-1.26.2832058/newsflasharr-1.26.2832058.zip)
- [All Versions (7 available)](./metadata/newsflasharr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/newsflasharr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/newsflasharr/README.md) | **Last Change:** [`13822829`](https://github.com/Dispatcharr/Plugins/commit/13822829cdf4fed14bf51148eceb56804a0c57b8)

---


### [NHL Tonight](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/nhl-tonight/README.md)

**Version:** `1.3.0` | **Author:** mstanka11 | **Last Updated:** Dec 27 2026, 17:38 UTC

Companion for the NHL Tonight info channel: creates the channel, guide and stream, and keeps the container's settings and channel numbers in sync.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/mstanka11/nhl-tonight)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.3.0`)](https://github.com/Dispatcharr/Plugins/releases/download/nhl-tonight-1.3.0/nhl-tonight-1.3.0.zip)
- [All Versions (4 available)](./metadata/nhl-tonight)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/nhl-tonight) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/nhl-tonight/README.md) | **Last Change:** [`b31da4e3`](https://github.com/Dispatcharr/Plugins/commit/b31da4e3474564b1ff6cc153ebc89e7d9ce3f6bd)

---


### [Packet Slapper](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/packet-slapper/README.md)

**Version:** `2.7.0` | **Author:** write-erase | **Last Updated:** Dec 27 2026, 17:36 UTC

Runs scheduled or on-demand Ookla speedtests through Dispatcharr's own network connection, with alerts and optional Discord posts and Prometheus metrics.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1553848252644859974) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/write-erase/packet-slapper)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`2.7.0`)](https://github.com/Dispatcharr/Plugins/releases/download/packet-slapper-2.7.0/packet-slapper-2.7.0.zip)
- [All Versions (10 available)](./metadata/packet-slapper)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/packet-slapper) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/packet-slapper/README.md) | **Last Change:** [`cb1af91f`](https://github.com/Dispatcharr/Plugins/commit/cb1af91fec07b0c51de0fa7741ade971ebd6015a)

---


### [PWS - Pirate Weatharr Station](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/pirate-weatharr-station/README.md)

**Version:** `1.8.3` | **Author:** dexdeadly | **Last Updated:** Dec 29 2026, 20:54 UTC

TV-style weather channels powered by the Pirate Weather API & NOAA. Runs up to three stations, each with its own location and Dispatcharr channel.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/dexdeadly/pirate-weatharr-station/)

**Downloads:**
- [Latest Release (`1.8.3`)](https://github.com/Dispatcharr/Plugins/releases/download/pirate-weatharr-station-1.8.3/pirate-weatharr-station-1.8.3.zip)
- [All Versions (6 available)](./metadata/pirate-weatharr-station)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/pirate-weatharr-station) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/pirate-weatharr-station/README.md) | **Last Change:** [`932f33eb`](https://github.com/Dispatcharr/Plugins/commit/932f33eb65e392e832e94f7258809c6d3f1c77e9)

---


### [Profilarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/profilarr/README.md)

**Version:** `2.1.6` | **Author:** Tw1zT3d2four7 | **Last Updated:** Sep 24 2026, 04:31 UTC

Hybrid ffmpeg + cvlc stream profiles. ffmpeg fetches the provider stream directly with a custom user-agent and reconnect handling, and regenerates timestamps (+genpts+igndts+discardcorrupt); cvlc then buffers and delivers the already-clean stream, so downstream players don't freeze on a CDN-hiccup discontinuity.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Tw1zT3d2four7/Profilarr)

**Downloads:**
- [Latest Release (`2.1.6`)](https://github.com/Dispatcharr/Plugins/releases/download/profilarr-2.1.6/profilarr-2.1.6.zip)
- [All Versions (10 available)](./metadata/profilarr)

**Maintainers:** Tw1zT3d2four7 | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/profilarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/profilarr/README.md) | **Last Change:** [`f5a6a0bd`](https://github.com/Dispatcharr/Plugins/commit/f5a6a0bd3da24796156d458289cd813bf713e9d6)

---


### [reservoarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/reservoarr/README.md)

**Version:** `6.13.0` | **Author:** brko7 | **Last Updated:** Dec 23 2026, 20:17 UTC

Delay-buffer stream profile that absorbs IPTV CDN gaps so Plex Live TV stops dying

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/brko7/reservoarr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.25.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`6.13.0`)](https://github.com/Dispatcharr/Plugins/releases/download/reservoarr-6.13.0/reservoarr-6.13.0.zip)
- [All Versions (10 available)](./metadata/reservoarr)

**Maintainers:** brko7 | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/reservoarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/reservoarr/README.md) | **Last Change:** [`513c278d`](https://github.com/Dispatcharr/Plugins/commit/513c278dab82d11603e6d758ee1a1212c727534b)

---


### [Segmentarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/segmentarr/README.md)

**Version:** `1.5.7` | **Author:** Tw1zT3d2four7 | **Last Updated:** Oct 09 2026, 14:25 UTC

HLS-segmenting stream profile for Dispatcharr: splits XC/URL provider streams into segments, repairs timestamp breaks, and delivers clean MPEG-TS through cvlc to a matching Output Profile.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Tw1zT3d2four7/Segmentarr)

**Downloads:**
- [Latest Release (`1.5.7`)](https://github.com/Dispatcharr/Plugins/releases/download/segmentarr-1.5.7/segmentarr-1.5.7.zip)
- [All Versions (3 available)](./metadata/segmentarr)

**Maintainers:** Tw1zT3d2four7 | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/segmentarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/segmentarr/README.md) | **Last Change:** [`56c22204`](https://github.com/Dispatcharr/Plugins/commit/56c222040c2a2357c79de3d96d4142cbeeed01b6)

---


### [Stream Dripper](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/stream-dripper/README.md)

**Version:** `2.0.0` | **Author:** Megamannen | **Last Updated:** Sep 15 2026, 20:02 UTC

Automatically drops all active streams once per day at a configured time, with a manual drop-now button.

[![License: Artistic-2.0](https://img.shields.io/badge/License-Artistic--2.0-blue?style=flat-square)](https://spdx.org/licenses/Artistic-2.0.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/Megamannen/dispatcharr-plugins/)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.25.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`2.0.0`)](https://github.com/Dispatcharr/Plugins/releases/download/stream-dripper-2.0.0/stream-dripper-2.0.0.zip)
- [All Versions (2 available)](./metadata/stream-dripper)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/stream-dripper) | **Last Change:** [`11962f98`](https://github.com/Dispatcharr/Plugins/commit/11962f98d23be75084ab4c565f834e547c2ad0a3)

---


### [Stream Guard](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/stream-guard/README.md)

**Version:** `1.2.4` | **Author:** funkasaur | **Last Updated:** Dec 13 2026, 12:57 UTC

Alerts when channels silently start playing a different stream (hash-key changes, provider renumbering) and can put the old streams back.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/funkasaur/dispatcharr-stream-guard)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.2.4`)](https://github.com/Dispatcharr/Plugins/releases/download/stream-guard-1.2.4/stream-guard-1.2.4.zip)
- [All Versions (2 available)](./metadata/stream-guard)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/stream-guard) | **Last Change:** [`1773589c`](https://github.com/Dispatcharr/Plugins/commit/1773589c416223fc6a28e6e2671a1e30b8818dfc)

---


### [Stream-Mapparr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/stream-mapparr/README.md)

**Version:** `1.26.3611656` | **Author:** PiratesIRC | **Last Updated:** Dec 27 2026, 17:16 UTC

Automatically add matching streams to channels based on name similarity and quality precedence. Supports unlimited stream matching, channel visibility management, and CSV export cleanup.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PiratesIRC/Stream-Mapparr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.26.3611656`)](https://github.com/Dispatcharr/Plugins/releases/download/stream-mapparr-1.26.3611656/stream-mapparr-1.26.3611656.zip)
- [All Versions (10 available)](./metadata/stream-mapparr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/stream-mapparr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/stream-mapparr/README.md) | **Last Change:** [`373f4fe0`](https://github.com/Dispatcharr/Plugins/commit/373f4fe09c93e3f4104ac80f86b01a3e0fb772be)

---


### [Stream Probe](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/stream-probe/README.md)

**Version:** `1.2.3` | **Author:** funkasaur | **Last Updated:** Dec 14 2026, 13:17 UTC

Plays each channel for a few seconds through Dispatcharr's own proxy, one at a time, and records resolution, codec, frame rate and bitrate on the stream that served it. Connection limits are respected, so a busy account is skipped, never kicked. Report-only.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/funkasaur/dispatcharr-stream-probe)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.2.3`)](https://github.com/Dispatcharr/Plugins/releases/download/stream-probe-1.2.3/stream-probe-1.2.3.zip)
- [All Versions (3 available)](./metadata/stream-probe)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/stream-probe) | **Last Change:** [`352287fd`](https://github.com/Dispatcharr/Plugins/commit/352287fd4569f437541349debc0eadd6205e6510)

---


### [Stream Usage](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/stream-usage/README.md)

**Version:** `0.3.1` | **Author:** funkasaur | **Last Updated:** Dec 14 2026, 13:16 UTC

Track sampled streaming traffic and watch time by user and channel.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/funkasaur/dispatcharr-stream-usage)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.3.1`)](https://github.com/Dispatcharr/Plugins/releases/download/stream-usage-0.3.1/stream-usage-0.3.1.zip)
- [All Versions (2 available)](./metadata/stream-usage)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/stream-usage) | **Last Change:** [`f1cae314`](https://github.com/Dispatcharr/Plugins/commit/f1cae31446fab92cae5d978fdd0cd16e6fd5613e)

---


### [Tablo Tuner](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/tablo-tuner/README.md)

**Version:** `0.1.2` | **Author:** jkoehler11 | **Last Updated:** Nov 29 2026, 23:08 UTC

Connects a legacy Tablo through tablo-bridge: creates the M3U account, XMLTV source, channels and EPG mapping, and keeps them in sync.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jkoehler11/tablo-dispatcharr-plugin)

**Downloads:**
- [Latest Release (`0.1.2`)](https://github.com/Dispatcharr/Plugins/releases/download/tablo-tuner-0.1.2/tablo-tuner-0.1.2.zip)
- [All Versions (2 available)](./metadata/tablo-tuner)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/tablo-tuner) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/tablo-tuner/README.md) | **Last Change:** [`990ba906`](https://github.com/Dispatcharr/Plugins/commit/990ba906d6ecde4b82df62022c1b4dc35a9c9f94)

---


### [Telecastarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/telecastarr/README.md)

**Version:** `0.4.1` | **Author:** mdisturbed | **Last Updated:** Dec 26 2026, 14:36 UTC

Turns your own movies and shows into TV-style channels with guide data: loop a folder, pick by decade, genre or actor, or follow a weekly schedule. Also plays public domain films.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/mdisturbed/telecastarr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.4.1`)](https://github.com/Dispatcharr/Plugins/releases/download/telecastarr-0.4.1/telecastarr-0.4.1.zip)
- [All Versions (1 available)](./metadata/telecastarr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/telecastarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/telecastarr/README.md) | **Last Change:** [`d2584529`](https://github.com/Dispatcharr/Plugins/commit/d2584529d1375e6f83465d4c1e128504b11bb676)

---


### [Telegram Alerts](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/telegram-alerts/README.md)

**Version:** `0.4.5` | **Author:** R3XCHRIS | **Last Updated:** Jun 01 2026, 20:07 UTC

Push Dispatcharr channel/stream/VOD events to a Telegram chat via a bot. Includes a manual test action, per-event toggles, and an optional cron-driven daily report (public IP + geo + speedtest + activity + source health).

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/R3XCHRIS/telegram-alerts)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.4.5`)](https://github.com/Dispatcharr/Plugins/releases/download/telegram-alerts-0.4.5/telegram-alerts-0.4.5.zip)
- [All Versions (1 available)](./metadata/telegram-alerts)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/telegram-alerts) | **Last Change:** [`04aa4f43`](https://github.com/Dispatcharr/Plugins/commit/04aa4f43926c2ca7cefc5c802166a02fe43b3500)

---


### [Ticker](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/ticker/README.md)

**Version:** `0.7.02` | **Author:** jstevenscl | **Last Updated:** Dec 28 2026, 16:25 UTC

Dynamic text overlays for IPTV channels — Satellite Radio Now Playing, Sports Ticker, Custom Text, EAS/JAS Weather Alerts

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jstevenscl/ticker)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.7.02`)](https://github.com/Dispatcharr/Plugins/releases/download/ticker-0.7.02/ticker-0.7.02.zip)
- [All Versions (10 available)](./metadata/ticker)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/ticker) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/ticker/README.md) | **Last Change:** [`60459e64`](https://github.com/Dispatcharr/Plugins/commit/60459e64da458fc7739281616e6fae3a066b7359)

---


### [Title Swapper](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/title-swapper/README.md)

**Version:** `1.5.0` | **Author:** 2Pixelated | **Last Updated:** Dec 29 2026, 21:01 UTC

See who is playing right in your guide. Replaces generic sports titles like "College Football" with the matchup, such as "Pop-Tarts Bowl: Oklahoma State vs. Clemson". Works on your real EPG with no virtual sources, and undoes everything if you remove it.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.5.0`)](https://github.com/Dispatcharr/Plugins/releases/download/title-swapper-1.5.0/title-swapper-1.5.0.zip)
- [All Versions (1 available)](./metadata/title-swapper)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/title-swapper) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/title-swapper/README.md) | **Last Change:** [`22cff4aa`](https://github.com/Dispatcharr/Plugins/commit/22cff4aab7bd6b88da217e2a7d6de43e5409e9a1)

---


### [Twitcharr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/twitcharr/README.md)

**Version:** `1.4.5` | **Author:** eliasbruno124-dev | **Last Updated:** Dec 22 2026, 12:24 UTC

Twitch live-TV plugin for Dispatcharr with automatic channels, streams, XMLTV guide data and Streamlink playback.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/eliasbruno124-dev/Twitcharr)

**Downloads:**
- [Latest Release (`1.4.5`)](https://github.com/Dispatcharr/Plugins/releases/download/twitcharr-1.4.5/twitcharr-1.4.5.zip)
- [All Versions (10 available)](./metadata/twitcharr)

**Maintainers:** eliasbruno124-dev | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/twitcharr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/twitcharr/README.md) | **Last Change:** [`39328748`](https://github.com/Dispatcharr/Plugins/commit/39328748a507cba7cc4c1e4f6ef9cd1e68077265)

---


### [UK Sport on TV](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/uk-sport-on-tv/README.md)

**Version:** `0.3.0` | **Author:** petebutty | **Last Updated:** Nov 12 2026, 17:07 UTC

Which channel shows each UK football match, weeks ahead: UK TV (Sky Sports, TNT Sports, Premier Sports, BBC, ITV…, from live-footballontv.com), and club channels (Celtic TV, Hearts TV…) for the home club's games UK TV doesn't show. Added to those channels' guides at each match's time (gaps only) and kept for players such as Viewarr. Polite, cached fetching.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/petebutty/uk-sport-on-tv)

**Downloads:**
- [Latest Release (`0.3.0`)](https://github.com/Dispatcharr/Plugins/releases/download/uk-sport-on-tv-0.3.0/uk-sport-on-tv-0.3.0.zip)
- [All Versions (1 available)](./metadata/uk-sport-on-tv)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/uk-sport-on-tv) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/uk-sport-on-tv/README.md) | **Last Change:** [`b7fef30c`](https://github.com/Dispatcharr/Plugins/commit/b7fef30cae184337cd5ac0ea7337ed101c1c63e6)

---


### [Underfed](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/underfed/README.md)

**Version:** `0.12.0` | **Author:** PilaScat | **Last Updated:** Dec 24 2026, 13:40 UTC

Moves a channel off a source that is starving it, drifting its sound, missing whole stretches, looping on corrupt packets or refusing it: to the next source when the stream arrives at a fraction of its bitrate, with its timestamps apart, with holes in its picture or sound or forcing reconnect after reconnect, to the back of the chain when the provider answers 403 or closes the connection without sending a byte.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PilaScat/underfed)

**Downloads:**
- [Latest Release (`0.12.0`)](https://github.com/Dispatcharr/Plugins/releases/download/underfed-0.12.0/underfed-0.12.0.zip)
- [All Versions (10 available)](./metadata/underfed)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/underfed) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/underfed/README.md) | **Last Change:** [`f6fca3f7`](https://github.com/Dispatcharr/Plugins/commit/f6fca3f7b705ae475e5fbfb958526d24c509b051)

---


### [Viewarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/viewarr/README.md)

**Version:** `0.6.18` | **Author:** petebutty | **Last Updated:** Dec 24 2026, 03:56 UTC

The server half of Viewarr: does the sports and guide work once for the whole house, puts each channel's best stream first, acts on reports from the TVs, so every TV is quicker and keeps working with the TVs off.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/petebutty/viewarr-plugin)

**Downloads:**
- [Latest Release (`0.6.18`)](https://github.com/Dispatcharr/Plugins/releases/download/viewarr-0.6.18/viewarr-0.6.18.zip)
- [All Versions (3 available)](./metadata/viewarr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/viewarr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/viewarr/README.md) | **Last Change:** [`a59e3762`](https://github.com/Dispatcharr/Plugins/commit/a59e3762953305c24e14e2da0cce57367a9bdc99)

---


### [VOD Manager](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/vod-manager/README.md)

**Version:** `2.6.5` | **Author:** oxios0x00 | **Last Updated:** Nov 20 2026, 14:17 UTC

Curates Dispatcharr's VOD catalogue from vod-probe's measurements: keeps the versions matching your quality/language settings and prunes the rest. Optional .strm generation for Emby/Jellyfin. Needs vod-probe. Dry-run by default.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/oxios0x00/dispatcharr-vod-manager)

**Downloads:**
- [Latest Release (`2.6.5`)](https://github.com/Dispatcharr/Plugins/releases/download/vod-manager-2.6.5/vod-manager-2.6.5.zip)
- [All Versions (3 available)](./metadata/vod-manager)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/vod-manager) | **Last Change:** [`4a21509c`](https://github.com/Dispatcharr/Plugins/commit/4a21509c78d3d7b11c33487c8c8a73e7ff8e5b81)

---


### [VOD Probe](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/vod-probe/README.md)

**Version:** `1.3.4` | **Author:** oxios0x00 | **Last Updated:** Oct 24 2026, 07:02 UTC

Probes the real quality of each VOD relation (movies and every episode of every series version) with ffprobe in a background task and writes it into the relation's custom_properties, so every tool reading Dispatcharr's API can use it. Can also backfill missing tmdb_id/imdb_id from the provider's per-title detail endpoint, merging safely into an existing catalogue entry when one already has the id. Dry run by default.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/oxios0x00/dispatcharr-vod-probe)

**Downloads:**
- [Latest Release (`1.3.4`)](https://github.com/Dispatcharr/Plugins/releases/download/vod-probe-1.3.4/vod-probe-1.3.4.zip)
- [All Versions (3 available)](./metadata/vod-probe)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/vod-probe) | **Last Change:** [`6aed0202`](https://github.com/Dispatcharr/Plugins/commit/6aed02022cc080d7109f9519db52b6982313c0af)

---


### [VOD Prunarr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/vod-prunarr/README.md)

**Version:** `1.8.3` | **Author:** kristopherkick | **Last Updated:** Dec 23 2026, 15:38 UTC

Remove unwanted VOD movies and series by rule, along with their .strm files, so media servers like Jellyfin stay fast.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/kristopherkick/vod-prunarr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.8.3`)](https://github.com/Dispatcharr/Plugins/releases/download/vod-prunarr-1.8.3/vod-prunarr-1.8.3.zip)
- [All Versions (1 available)](./metadata/vod-prunarr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/vod-prunarr) | **Last Change:** [`94c15220`](https://github.com/Dispatcharr/Plugins/commit/94c1522074e0755e12515a7b2b074039300dc084)

---


### [YouTube Channels](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/youtube-channels/README.md)

**Version:** `0.3.2` | **Author:** mdisturbed | **Last Updated:** Dec 24 2026, 23:54 UTC

Turns each listed YouTube channel into a TV-style channel that loops its newest videos from files stored on this server, with guide data.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/mdisturbed/dispatcharr-youtube-channels)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.3.2`)](https://github.com/Dispatcharr/Plugins/releases/download/youtube-channels-0.3.2/youtube-channels-0.3.2.zip)
- [All Versions (3 available)](./metadata/youtube-channels)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/youtube-channels) | **Last Change:** [`3053a93c`](https://github.com/Dispatcharr/Plugins/commit/3053a93cea6ca06b7e570c9eacb460689110ea2b)

---


### [YouTubearr](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/youtubearr/README.md)

**Version:** `1.40.1` | **Author:** jeff-gooch | **Last Updated:** Sep 16 2026, 12:55 UTC

Zero-dependency YouTube livestream plugin with automatic monitoring and configurable numbering

[![License: Unlicense](https://img.shields.io/badge/License-Unlicense-blue?style=flat-square)](https://spdx.org/licenses/Unlicense.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/jeff-gooch/youtubearr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.20.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`1.40.1`)](https://github.com/Dispatcharr/Plugins/releases/download/youtubearr-1.40.1/youtubearr-1.40.1.zip)
- [All Versions (8 available)](./metadata/youtubearr)

**Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/youtubearr) | [README](https://github.com/Dispatcharr/Plugins/blob/main/plugins/youtubearr/README.md) | **Last Change:** [`e14ea92d`](https://github.com/Dispatcharr/Plugins/commit/e14ea92d80763c52784047f843aa76069b45c7c1)

---


### [YuleLog](https://github.com/Dispatcharr/Plugins/blob/releases/metadata/yulelog/README.md)

**Version:** `0.2.20` | **Author:** CtznSniiips | **Last Updated:** Dec 24 2026, 16:39 UTC

A Dispatcharr plugin for homemade Yule Log channels: a crackling fireplace (or any video or channel) with your own music on top, and a now-playing card with album art.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1583498556940091422) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/CtznSniiips/YuleLog)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

**Downloads:**
- [Latest Release (`0.2.20`)](https://github.com/Dispatcharr/Plugins/releases/download/yulelog-0.2.20/yulelog-0.2.20.zip)
- [All Versions (9 available)](./metadata/yulelog)

**Maintainers:** CtznSniiips | **Source:** [Browse](https://github.com/Dispatcharr/Plugins/tree/main/plugins/yulelog) | **Last Change:** [`3fccc4db`](https://github.com/Dispatcharr/Plugins/commit/3fccc4dbb819e17125114a7874279462b4a5f754)

---



## Deprecated Plugins

These plugins are deprecated and may be removed in the future.

## Using the Manifest

Fetch `manifest.json` to programmatically access plugin metadata and download URLs:

```bash
curl https://raw.githubusercontent.com/Dispatcharr/Plugins/releases/manifest.json
```

---

*Last updated: Dec 30 2026, 19:16 UTC*
