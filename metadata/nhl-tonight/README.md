[Back to All Plugins](../../README.md)

# NHL Tonight

**Version:** `1.0.3` | **Author:** mstanka11 | **Last Updated:** Dec 10 2026, 13:22 UTC

Companion for the NHL Tonight info channel: creates the channel, guide and stream, and keeps the container's settings and channel numbers in sync.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/mstanka11/nhl-tonight)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`nhl-tonight-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/nhl-tonight-1.0.3/nhl-tonight-1.0.3.zip)
- **Built:** Dec 10 2026, 13:22 UTC
- **Source Commit:** [`70bcaa4e`](https://github.com/Dispatcharr/Plugins/commit/70bcaa4eb3ad1e668db3f6cf288519dc36db84f9)

**Checksums:**
```
MD5:    6aed6c15d5dcae60ae85f3f7b5c4daa2
SHA256: 2ce6d0fff86650fec765fa8398cdff19d13f3f3d00415f53ab11c47ecba668dc
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `1.0.3` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/nhl-tonight-1.0.3/nhl-tonight-1.0.3.zip) | Dec 10 2026, 13:22 UTC | [`70bcaa4e`](https://github.com/Dispatcharr/Plugins/commit/70bcaa4eb3ad1e668db3f6cf288519dc36db84f9) | 6aed6c15d5dcae60ae85f3f7b5c4daa2 | 2ce6d0fff86650fec765fa8398cdff19d13f3f3d00415f53ab11c47ecba668dc |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/nhl-tonight)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

# NHL Tonight

Companion plugin for **NHL Tonight**, a broadcast-style NHL info channel (live scores, matchups, goalies,
standings, goal alerts, music) that runs as its own Docker container and streams MPEG-TS.

**This plugin requires the NHL Tonight container** — install it first:
https://github.com/mstanka11/nhl-tonight

The plugin:
- creates (or adopts) the channel, the custom stream and the XMLTV EPG source, and links the guide;
- makes Dispatcharr the place to configure the channel (theme, music, goal alerts, on-demand, …) and keeps
  the container in sync, including channel numbers of your Teamarr event channels;
- adds buttons for status, refresh, skip track and restart.

Requires Dispatcharr 0.34.0+. Capabilities: `outbound_network`, `persistent_service`.
