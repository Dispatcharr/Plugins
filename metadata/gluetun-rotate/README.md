[Back to All Plugins](../../README.md)

# Gluetun Rotate

**Version:** `0.8.0` | **Author:** PilaScat | **Last Updated:** Dec 31 2026, 02:18 UTC

Moves Gluetun to another VPN server when the IPTV provider refuses the current exit address.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/PilaScat/gluetun-rotate)

## Downloads

### Latest Release

- **Download:** [`gluetun-rotate-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.8.0/gluetun-rotate-0.8.0.zip)
- **Built:** Dec 31 2026, 02:18 UTC
- **Source Commit:** [`fa2c2a20`](https://github.com/Dispatcharr/Plugins/commit/fa2c2a20d46cb281815c6ff6c68f111cc8592622)

**Checksums:**
```
MD5:    2a397b413c82636ad351f0699bee5ab5
SHA256: 36df96e7853d16f9219b7cda56a09f41b98526e4df3db915baf5b32a1533b5b9
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `0.8.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.8.0/gluetun-rotate-0.8.0.zip) | Dec 31 2026, 02:18 UTC | [`fa2c2a20`](https://github.com/Dispatcharr/Plugins/commit/fa2c2a20d46cb281815c6ff6c68f111cc8592622) | 2a397b413c82636ad351f0699bee5ab5 | 36df96e7853d16f9219b7cda56a09f41b98526e4df3db915baf5b32a1533b5b9 |
| `0.7.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.7.0/gluetun-rotate-0.7.0.zip) | Dec 10 2026, 19:06 UTC | [`41a2b81d`](https://github.com/Dispatcharr/Plugins/commit/41a2b81de0faa2118f21a67e7222c843e91647ec) | 8706cc16d6c3b7be55c5f904a31a7e37 | f6f5f7365f10a3094824661f57384ecd9b516d658a20d31876a12aa80dd8ee4f |
| `0.6.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.6.0/gluetun-rotate-0.6.0.zip) | Nov 17 2026, 20:02 UTC | [`09c9303`](https://github.com/Dispatcharr/Plugins/commit/09c9303d5caea451d515a0af4af18b6f136b819d) | b62a686d41b3ae3f0d397274901f1cd8 | 8f2521bf4f1a82765f33e84e210fdf454ff606dbfad73cd0e399e2509a7c1472 |
| `0.5.2` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.5.2/gluetun-rotate-0.5.2.zip) | Nov 09 2026, 13:06 UTC | [`8b44e7e`](https://github.com/Dispatcharr/Plugins/commit/8b44e7ecbb56d5d0a5385079b3f709574dddbca2) | ecccd1eea5e94bf4229c1f702ad331a3 | e81fca8da03d66d61db70e82daa7a53325244522cd438732039e26921395e7ef |
| `0.5.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.5.0/gluetun-rotate-0.5.0.zip) | Nov 06 2026, 17:15 UTC | [`6d521ed`](https://github.com/Dispatcharr/Plugins/commit/6d521eda9f2ec507ecc158b27fd70a6a49cdc807) | a167b6c09e608c2cdbd59b14f0dbe70e | 931bc3be1a782ef7ba72d8400fdc6dde37027cf8a6c182fcf1283673017ba636 |
| `0.4.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.4.0/gluetun-rotate-0.4.0.zip) | Oct 07 2026, 00:03 UTC | [`4b4e9db`](https://github.com/Dispatcharr/Plugins/commit/4b4e9db4f79245acaabfe246307e04da5de5dd57) | 83695e9fe933b7db232b53ccf02afdef | cf566a498f1be72ce5fff1e5a92871c9946e9b9895d97b4d43e94576444bf322 |
| `0.3.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.3.0/gluetun-rotate-0.3.0.zip) | Sep 21 2026, 03:52 UTC | [`f8bf9f3`](https://github.com/Dispatcharr/Plugins/commit/f8bf9f3352c6144f68d1955b4b3f4b24e6a01fc6) | 96f2cf2a44a22388174227c206d505b4 | 74f213ab9fa9822c681e86a0158e9ccfa329ee1d1cbb5cc57c97f40ddd1c880b |
| `0.2.1` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/gluetun-rotate-0.2.1/gluetun-rotate-0.2.1.zip) | Sep 14 2026, 20:13 UTC | [`4d30179`](https://github.com/Dispatcharr/Plugins/commit/4d3017960cd2e203ca01cf0c6d210b0fc54a982b) | 681861c916a6c62f919c78dccd78175a | ccd2a67bdc47db1c461d4cc96a31bd54a36a0e321b2fc667245da022adc7f5db |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/gluetun-rotate)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

# Gluetun Rotate

A Dispatcharr plugin that moves Gluetun to another VPN server when the IPTV provider refuses
the current exit address.

When Dispatcharr reaches the internet through Gluetun, the provider sees the VPN's address,
not yours. Sometimes Gluetun reconnects onto an address the provider's CDN will not serve:
every channel, on every list, answers HTTP 520 at once, while the same request from home
works. Nothing in Dispatcharr can fix that. The failover walks each chain onto the next
source, which is refused the same way, and the cure used to be restarting Gluetun by hand,
then Dispatcharr so it joins the new network namespace.

Gluetun Rotate notices the refusal and asks Gluetun for another server, without recreating
either container.

## Requirements

- Dispatcharr 0.34.0 or later. On older versions the Plugin Hub keeps offering 0.5.2
- Dispatcharr sharing Gluetun's network (`network_mode: container:gluetun` or `service:gluetun`)
- At least one active Xtream Codes account in Dispatcharr, which is what the plugin asks
- Gluetun's control server, with a role for this plugin (below)
- A Dispatcharr API key

## Install

Add a role to Gluetun's control server auth file, the one `HTTP_CONTROL_SERVER_AUTH_CONFIG_FILEPATH`
points to, and restart Gluetun once so it reads it, then Dispatcharr:

```toml
[[roles]]
name = "gluetun-rotate"
routes = ["GET /v1/publicip/ip", "GET /v1/vpn/status", "PUT /v1/vpn/status"]
auth = "apikey"
apikey = "a-long-random-key"
```

Then install the plugin from the Plugin Hub, or by unzipping the release into
`/data/plugins`, which creates the `gluetun-rotate` folder, and pressing refresh on the
Plugins page. Enable it, fill in
both keys, press **Apply**, and press **Ask** to see what the provider answers right now.
Dispatcharr first asks you to approve what the plugin does: a background service, a process of
its own and HTTP calls. Declining disables it. Once applied, the watcher runs whenever
Dispatcharr does: it comes back by itself within about half a minute of a restart or an update.

## Settings

| Setting | What it does |
|---|---|
| API key | A Dispatcharr API key of an **admin** user, from Settings → Users. The watcher reads the provider accounts with it, and Dispatcharr leaves the account password out for anyone else, so those accounts would be skipped as unusable |
| Gluetun key | The `apikey` of the role above |
| Dispatcharr URL | Dispatcharr as seen from inside its own container. The default fits unless `DISPATCHARR_PORT` was changed |
| Gluetun URL | Gluetun's control server as Dispatcharr sees it. The default fits a shared network namespace |
| Count a reset connection as a refusal | Off by default. On, a `player_api.php` that resets or refuses the connection counts as a refused round, like a 520. For a provider that is not behind Cloudflare and blocks an exit address that way |
| Count a plain 403 as a refusal | Off by default. On, a `player_api.php` that answers 403 counts as a refused round, like a 520. For a provider that is not behind Cloudflare and blocks an exit address that way |
| Rotate only when every account refuses | Off by default. On, with more than one Xtream Codes account, a round counts as refused only when all of them refuse, and a source behind the block page no longer rotates on its own. For channels that can fall back to a stream of another account |

## Actions

| Action | What it does |
|---|---|
| Apply settings | Starts the watcher, or restarts it with the new settings |
| Check status | The current exit address, the last rotation, and the journal |
| Ask the provider | Asks every account now and reports what each answered. Nothing is moved |
| Stop watcher | Stops it. The tunnel stays on whatever server it is on |

## How it works

Every two minutes the watcher asks each active Xtream Codes account for its
`player_api.php`, with the account's user agent. That request costs no stream connection.

Two rounds in a row in which any account answers between 520 and 527, Cloudflare's errors
for an origin that would not talk to it, count as a refused address. The watcher then stops
the tunnel through `PUT /v1/vpn/status`, starts it again, waits up to ninety seconds for a
different public address, and asks the provider once more. The journal records the old
address, the new one and the answer.

**A source behind Cloudflare's block page rotates in one round** (0.4.0). The provider sends
each exit address to an edge of its choosing, and an edge can block the address with
Cloudflare's "Website Access Blocked" page while every other edge and `player_api.php` still
answer. When the Dispatcharr log shows a 403, the watcher finds the URL the channel was trying
in the `Connection attempt` line before it and asks for it once, reading at most 16 KB and
closing the connection at once if the stream opens. A 403 carrying the block page is a refused
address: the journal records `blocked` with the feed and the edge, and the tunnel rotates
without waiting for a second round. The source is asked again every round, at most three
sources a round, until it opens (`unblocked`); if it is still blocked after a rotation, the
next round rotates again within the limits below. Any other 403 is only recorded.

**A reset connection can count as a refusal** (opt-in). A provider that is not behind
Cloudflare never answers 520, and some refuse an exit address by resetting the TCP connection
instead, while another address is served as usual. With **Count a reset connection as a
refusal** on, a `player_api.php` probe that is reset or refused counts as a refused round, and
the same two rounds in a row, cooldown, hourly limit and wait for viewers apply. It is off by
default, because a reset can also be a provider failing for everyone.

**A plain 403 can count as a refusal** (opt-in). Some providers not behind Cloudflare refuse an
exit address with HTTP 403 on `player_api.php`, even for a valid account. With **Count a plain
403 as a refusal** on, that answer counts as a refused round, under the same rules as a reset.
Only the probe is read this way: a 403 on a stream is still only recorded. It is off by default,
because an expired or banned account can answer 403 too, and the tunnel would then rotate up to
the hourly limit for nothing.

**A rotation can wait for every account** (opt-in). A channel with streams from more than one
account falls back to an account that still answers, and a rotation would drop it. With
**Rotate only when every account refuses** on, a round counts as refused only when every account
refuses, and a source behind the block page is recorded but no longer rotates on its own. While
only some accounts refuse, the journal records `refused` with `partial: true`, once each time
the set of refusing accounts changes. With one account it changes nothing.

Gluetun picks a server at random among those its filters allow each time the tunnel
starts, which is what makes this work. A filter narrowed to one server leaves nowhere to go.

It holds back when:

- **someone is watching a channel from the provider.** A rotation drops every connection
  through the tunnel, so it waits for the last viewer and goes on the first round after they
  leave. What counts is `/proxy/ts/status`: a channel with viewers whose source is not local.
  The fallback card, served from `127.0.0.1`, does not count — nothing is flowing from the
  provider there. There is no time limit, and a status that cannot be read does not hold the
  tunnel.
- the last rotation was less than two minutes ago
- three rotations have already happened in the last hour

A rotation that fails still counts toward both time limits, so a control server that keeps
refusing is not asked again every two minutes. Both hold across a restart of the watcher.

A tunnel that comes back on the same address is recorded as a failed rotation. A rotation
that fails part way can leave the tunnel stopped: the next round finds it stopped and starts
it again. A tunnel stopped by hand is left alone.

## What this does not fix

A provider that is failing on its own. A 403, 507 or 509 means the provider is answering
and saying no, to everyone; a new address would not change that, so those answers never
trigger a rotation. Neither does a timeout: a tunnel that is down is Gluetun's own
healthcheck to restart. A reset or refused connection, or a 403 on `player_api.php`, rotates
only when you turn it on, and then a provider that answers everyone that way is rotated
against too, up to the hourly limit.

A 403 from an edge that is not Cloudflare's block page. From Dispatcharr 0.31.0, which writes
its log to `/data/logs/dispatcharr.log`, the watcher counts the `HTTP 403` lines there every
round and records them in the journal per channel; only the block page rotates. Check status
says how many rounds had them and the counts of the last one; the first journal entry says
whether the log was found.

A rotation drops every connection through the tunnel, including the streams of an account
that still answers, and the viewer does not get it back seamlessly: measured on 7 October
2026, a stream through reservoarr stalled 11.6 s for the viewer, because the old connection
is never reset and reservoarr only reconnects after 25 s without data, and the new address
can itself be refused, which sends every channel to its fallback. So the watcher waits for
the last viewer on a provider source before it rotates, whatever the cause; with more than one
provider behind the tunnel, viewers of the others hold the rotation back as well.

## Development

```
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
pytest && mypy . && ruff check . && python scripts/build_zip.py
```

The same four checks run in CI on every push. Decisions, traps and the release routine are in
[docs/MEMORY.md](https://github.com/PilaScat/gluetun-rotate/blob/master/docs/MEMORY.md).

## License

MIT

The logo is built on Gluetun's own logo, from [qdm12/gluetun](https://github.com/qdm12/gluetun),
Copyright (c) 2018 Quentin McGaw, MIT licence.
