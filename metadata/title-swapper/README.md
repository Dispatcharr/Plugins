[Back to All Plugins](../../README.md)

# Title Swapper

**Version:** `1.5.0` | **Author:** 2Pixelated | **Last Updated:** Dec 29 2026, 21:01 UTC

See who is playing right in your guide. Replaces generic sports titles like "College Football" with the matchup, such as "Pop-Tarts Bowl: Oklahoma State vs. Clemson". Works on your real EPG with no virtual sources, and undoes everything if you remove it.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`title-swapper-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/title-swapper-1.5.0/title-swapper-1.5.0.zip)
- **Built:** Dec 29 2026, 21:02 UTC
- **Source Commit:** [`22cff4aa`](https://github.com/Dispatcharr/Plugins/commit/22cff4aab7bd6b88da217e2a7d6de43e5409e9a1)

**Checksums:**
```
MD5:    3ea97bd12bbed687657418f38dd63507
SHA256: f194376b62cb7ab48eabb4a97554bcd9ff13c8758ac34aaca0f4b1a64fa65663
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `1.5.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/title-swapper-1.5.0/title-swapper-1.5.0.zip) | Dec 29 2026, 21:02 UTC | [`22cff4aa`](https://github.com/Dispatcharr/Plugins/commit/22cff4aab7bd6b88da217e2a7d6de43e5409e9a1) | 3ea97bd12bbed687657418f38dd63507 | f194376b62cb7ab48eabb4a97554bcd9ff13c8758ac34aaca0f4b1a64fa65663 |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/title-swapper)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

# Title Swapper

**See who is playing, right in your guide.**

Many guides list every game under the same generic title. Title Swapper replaces it with the matchup.

| Before | After |
| --- | --- |
| College Football | Pop-Tarts Bowl: Oklahoma State vs. Clemson |
| College Football | JLab Birmingham Bowl: East Carolina vs. South Carolina |
| College Football | Freedom Mortgage Military Bowl: Army vs. Virginia Tech |

- **Works on your real EPG.** It creates no virtual EPG sources and never touches channel assignments.
- **Set and forget.** It runs again by itself after every EPG refresh.
- **Fully reversible.** Disabling or uninstalling the plugin puts back the original text.
- **Nothing leaves your server.** It makes no outside connections and needs no account.

> [!IMPORTANT]
> **Dry run is on when you first install. Your guide will not change until you turn it off** in Settings and save.

## Quick start

1. Install and enable the plugin.
2. In **Settings**, list the generic titles you want replaced, one per line, and save.
3. Click **Preview** and check the examples. Nothing is changed yet.
4. **Turn off Dry run**, save, and click **Swap now**.

From then on it runs whenever an EPG source finishes refreshing.

## Example settings

**Titles to replace**

```text
College Football
College Basketball
NFL Football
NBA Basketball
NHL Hockey
MLB Baseball
```

Titles must match your guide exactly, except for capital letters. `Football` does not match `College Football`. Guides word their titles differently, so click **Suggest titles** to pick from the ones yours uses.

| Setting | Default | What it does |
| --- | --- | --- |
| Titles to replace | College Football | The generic titles to look for. One per line, or separated by commas. If a title contains a comma, put it on its own line in double quotes. |
| Pick titles to add | None | Filled in by **Suggest titles**. Choose from the sports titles in your own guide, then click **Add picked titles**. |
| Dry run | On | Swaps are only written to the log, so you can try the plugin safely. Turn it off to go live. |
| Run automatically after every EPG refresh | On | Each refresh brings the generic titles back, so this swaps them again. |
| Longest title allowed (Advanced) | 80 | Leaves a program alone if its matchup is longer than this. 255 at most. |

## Buttons

| Button | What it does |
| --- | --- |
| Preview | Shows how many programs would change, with examples. Never changes anything. |
| Swap now | Replaces the titles right away. Only previews while Dry run is on. |
| Suggest titles | Finds other sports titles in your guide and lists them in Settings under **Suggested titles**, each with an example. |
| Add picked titles | Moves the titles you picked into **Titles to replace**. |
| Restore originals | Undoes every swap. The next refresh swaps again unless the automatic run is off. |
| After EPG refresh | The automatic run. You don't need to click it. |

## How it finds the matchup

1. **Subtitle.** If it contains a matchup ("vs.", "at" or "@"), it becomes the title, and the old title becomes the subtitle.
2. **Description.** Otherwise the team names are taken from the first sentence:
   "The Oregon Ducks (8-4) face the Houston Cougars (9-3) in the..." becomes "Oregon Ducks vs Houston Cougars". The description is not changed.
3. **No matchup found.** The program is left alone. "From Salem Stadium in Salem, Va." never becomes a title.

If the description is short and contains only the matchup, it trades places with the title.

## Common questions

**I clicked Swap now and nothing changed.** Dry run is still on. Turn it off in **Settings**, save, and click **Swap now** again.

**Preview says 0 matching.** The title isn't written the way your guide has it. Copy it from the guide, or click **Suggest titles**.

**Programs are skipped with "no matchup found".** Your guide data doesn't name both teams in a form the plugin recognizes. Description matching only understands English.

**Dispatcharr shows the new titles but my player doesn't.** Plex, Jellyfin, Emby and other players keep their own copy of the guide. Refresh the guide there.

**Will this affect recordings?** It can. A series recording set up for "College Football" may stop matching once each game has its own title. Check your recording rules after the first swap.

**I just assigned a channel and its games still have the old title.** Click **Swap now**, or wait for the next EPG refresh.

**How do I undo everything?** Click **Restore originals**, or disable or uninstall the plugin.

**Where are the logs?** Search the Dispatcharr log for `Title Swapper`.

## Requirements

Dispatcharr 0.34.0 or newer.

## License

MIT
