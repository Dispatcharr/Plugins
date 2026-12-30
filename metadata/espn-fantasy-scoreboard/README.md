[Back to All Plugins](../../README.md)

# Fantasy Scoreboard for ESPN

**Version:** `1.14.2` | **Author:** jasonjday | **Last Updated:** Dec 30 2026, 03:06 UTC

A live TV channel of this week's scores for your ESPN Fantasy Football leagues. Unofficial; not affiliated with ESPN.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`espn-fantasy-scoreboard-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/espn-fantasy-scoreboard-1.14.2/espn-fantasy-scoreboard-1.14.2.zip)
- **Built:** Dec 30 2026, 03:06 UTC
- **Source Commit:** [`69091765`](https://github.com/Dispatcharr/Plugins/commit/690917651e78a182810e0e92768279b5b9df6a33)

**Checksums:**
```
MD5:    3cf9c316e5b02e967ed524013605124f
SHA256: 2815e7911037cea6847a99f9e6aa0a14e41b32de85e0276441f773a49831b2d8
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `1.14.2` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/espn-fantasy-scoreboard-1.14.2/espn-fantasy-scoreboard-1.14.2.zip) | Dec 30 2026, 03:06 UTC | [`69091765`](https://github.com/Dispatcharr/Plugins/commit/690917651e78a182810e0e92768279b5b9df6a33) | 3cf9c316e5b02e967ed524013605124f | 2815e7911037cea6847a99f9e6aa0a14e41b32de85e0276441f773a49831b2d8 |
| `1.10.3` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/espn-fantasy-scoreboard-1.10.3/espn-fantasy-scoreboard-1.10.3.zip) | Dec 28 2026, 16:01 UTC | [`14036116`](https://github.com/Dispatcharr/Plugins/commit/1403611619c2448df8d2cb1fd77dfe87d6a84d98) | ad67fa6b77016750d5752fb48900f26c | 2080d86bd06d2fe2da5227d9b7cf611204ac79f9ce27b181fd2373d1223edc04 |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/espn-fantasy-scoreboard)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

# Fantasy Scoreboard for ESPN (Dispatcharr plugin)

A TV channel that shows this week's scores for your ESPN Fantasy Football leagues.

Unofficial. Not affiliated with or endorsed by ESPN. It reads ESPN's undocumented web
service, which can change or stop working at any time.

## Features
- Per league: a scoreboard and standings in the regular season, the bracket and a consolation scoreboard in the playoffs, each with its own switch
- Playoff odds in the standings, with badges for teams that clinched a spot or are eliminated
- My Team: pick your team in each league and it is highlighted in gold on that league's screens
- Per team: a player-by-player score card and a win probability screen, each with its own switch
- Optional background music: an internet radio stream, or your own files in `/data/music` (shuffled). Only play music you have the right to use
- Projections, players left to play, game clock and red zone tags
- Chance of winning, with a chart of how it moves through the week
- Score arrows, TOUCHDOWN and FIELD GOAL call-outs, jump to the matchup that just scored
- Each player's game time and TV network on the score cards
- Optional NFL Game Day screen: the whole week's games with TV networks, live scores and finals (losers greyed out)
- League and team logos, with drawn stand-ins
- A goalpost logo on the channel in your guide, replaced by your league logo if you set one (press Start to apply)

- Program listings in the guide: "Week 16 Fantasy Scores", marked LIVE with the matchups while NFL games are on
- Optional score delay, so the channel does not get ahead of a game stream that runs behind
- Checks ESPN at your refresh interval during games and every 10 minutes otherwise, and slows down if ESPN refuses requests

## Install
1. In Dispatcharr, open My Plugins, choose Import Plugin and pick the zip.
2. Enable it, approve its permissions and restart Dispatcharr.
3. Enter your SWID and espn_s2 cookies and save.
4. Press Find, then Reload Plugin. Switch on the screens you want, save, then press Start.

Tested on Dispatcharr 0.35.1.

## Settings
Settings are grouped into boxes; click one to open it. Each league has its own box, with its teams inside.

| Setting | What it does |
| --- | --- |
| League: My Team | Highlights that team in gold on the scoreboard, standings, bracket, score cards and win probability screens. None by default. It does not switch any screen on |
| League, Regular Season: Scoreboard | All of the week's matchups, until the playoffs start |
| League, Regular Season: Standings with playoff odds | Standings with ESPN's own playoff odds, until the playoffs start. A red line marks the last playoff spot. The odds are left out when ESPN sends none or every team makes the playoffs |
| League, Playoffs: Playoff bracket | The bracket with live scores, once the playoffs start |
| League, Playoffs: Consolation scoreboard | The playoff weeks' games that are not on the bracket |
| Team: Score card | Both lineups of that team's matchup, player by player |
| Team: Win probability | That matchup's chances, charted through the week |
| Music and volume | A direct radio stream address, or a file or folder in `/data/music` (`.` plays all of it). Blank is silent |
| NFL Game Day screen | Off by default. Adds this week's NFL games with kickoff times, TV networks and live scores. ESPN lists national networks; CBS and FOX games vary by region |
| Jump to a score card | Shows a chosen team's matchup as soon as its players score |
| Show program listings | On by default. Adds a guide source named "Fantasy Scores" and assigns it to the channel, unless you gave the channel another guide. To remove the listings, switch this off and delete that source under M3U & EPG |
| Delay scores by | 0 by default, up to 180 seconds. Added on top of the refresh interval |
| Time zone, channel number, refresh, league logo | As named. To move the channel, change the number, Save, then Start. Refresh is how often ESPN is checked while games are on |

Press Save and then Start after changing settings.

To add your own music to a Docker install:

    docker exec dispatcharr mkdir -p /data/music
    docker cp song.mp3 dispatcharr:/data/music/

## Finding your cookies
Suggested: the [ESPN Cookie Finder](https://chromewebstore.google.com/detail/espn-cookie-finder/oapfffhnckhffnpiophbcmjnpomjkfcj)
extension for Chrome. Sign in to ESPN, open the extension and copy SWID and espn_s2.

It is a third-party extension that we do not make or control, and it can read the cookies
that open your ESPN account. If you would rather not install it, copy the two values from
your browser's developer tools, under cookies for espn.com.

If Find misses a league, add its number (leagueId in the league's web address)
under Extra league IDs, save, then press Find and Reload Plugin. The league gets its own box.
All of its league screens are on until you switch them off there.

## Your cookies
They give access to your ESPN account. Do not share them, screenshots of them, or your
Dispatcharr data folder. The plugin sends them only to ESPN. Besides ESPN, it connects to
the web addresses of league and team logos and of your music stream, without cookies.

## Limits
- Permissions used: a background service, a local port, running ffmpeg, outbound network, writing outside
  its own storage (only to put the goalpost logo in Dispatcharr's logos folder) and dispatching an approved
  Dispatcharr task (only to refresh the channel's guide)
- SVG logos are not supported; team logos must be https addresses
- Projections are calculated from ESPN's pregame player projections
- The chance of winning is our own estimate, not ESPN's. The chart starts when the channel starts

## License and credit
Anyone may use, change and share this code under the MIT license (see LICENSE).
If you use it or build on it, please credit us:

> Uses code from Fantasy Scoreboard for ESPN by Jason.

The bundled Roboto Condensed font is covered by fonts/OFL.txt.

## Troubleshooting

1. Press **Status**. It shows the last update, what is failing and the latest warnings.
2. The full log is `server.log` in the plugin's data folder (Status shows the path). It is rolled over to `server.log.1` at about 2 MB. Cookies are removed from it, and web addresses are cut down to the host.
3. For more detail, turn on **Detailed logging**, press **Save**, then **Start**.
4. Messages from Start, Find leagues and the background service are also in Dispatcharr's own log.
