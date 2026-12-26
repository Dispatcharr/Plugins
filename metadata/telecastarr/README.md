[Back to All Plugins](../../README.md)

# Telecastarr

**Version:** `0.4.1` | **Author:** mdisturbed | **Last Updated:** Dec 26 2026, 14:36 UTC

Turns your own movies and shows into TV-style channels with guide data: loop a folder, pick by decade, genre or actor, or follow a weekly schedule. Also plays public domain films.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/mdisturbed/telecastarr)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`telecastarr-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/telecastarr-0.4.1/telecastarr-0.4.1.zip)
- **Built:** Dec 26 2026, 14:37 UTC
- **Source Commit:** [`d2584529`](https://github.com/Dispatcharr/Plugins/commit/d2584529d1375e6f83465d4c1e128504b11bb676)

**Checksums:**
```
MD5:    8d42180be20ff832a78da555f74b501e
SHA256: 80b2ea9ac9871fb08a99a43b8db3802ac768942b7a70c3a6e02a01791a91784c
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `0.4.1` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/telecastarr-0.4.1/telecastarr-0.4.1.zip) | Dec 26 2026, 14:37 UTC | [`d2584529`](https://github.com/Dispatcharr/Plugins/commit/d2584529d1375e6f83465d4c1e128504b11bb676) | 8d42180be20ff832a78da555f74b501e | 80b2ea9ac9871fb08a99a43b8db3802ac768942b7a70c3a6e02a01791a91784c |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/telecastarr)

**Metadata:** [View full manifest](./manifest.json)

---

## Plugin README

Telecastarr turns your own movies and shows, and public domain films, into TV-style channels in Dispatcharr, with guide data. Each channel plays around the clock, and everyone who tunes in sees the same thing at the same moment.

- **One show or folder:** a channel that loops everything in it.
- **Smart picks:** 80s movies, family comedies, one actor or one franchise, chosen from your library.
- **Schedules:** cartoons on Saturday morning, sitcoms in the evening.
- **Holiday channels:** on the air only for the season.
- **Public domain films:** from the Internet Archive, NASA, Open Images and the Library of Congress. They play from those sites, and nothing is stored.

## Getting started

1. To use your own files, map your media folder into the Dispatcharr container read-only, for example `/path/to/your/media:/library:ro`. Public domain channels don't need this.
2. Install and enable the plugin, then **restart the Dispatcharr container once**. Channels don't play until you do.
3. In the plugin's settings, write one line per channel under **Channels** and save. Folder paths are the ones inside the container.

   ```
   Tulsa King = /library/TV/Tulsa King
   80s Movies = smart: kind movies; decade 1980s; order shuffle
   Space = nasa: apollo
   ```

   `smart:` lines pick from the folders listed under **Library folders**, such as `/library/Movies`.
4. Press **Preview** to check the lines, then **Apply** to make the channels. Press **Status** to follow the first scan.
5. Refresh the channel list and guide in your TV app.

The [full README](https://github.com/mdisturbed/telecastarr#readme) has the step-by-step install, every option, and what to do [if something doesn't work](https://github.com/mdisturbed/telecastarr#if-something-doesnt-work).

## Good to know

- Your media folders are only ever read.
- Show logos are looked up on TVmaze by the show's title or ID. Turn off **Look up show logos** to stop that.
- Public domain videos carry no age ratings, so look at what a channel holds before you add it to a children's profile.
- Press **Remove** in the plugin before you uninstall it, so that its channels go too.
