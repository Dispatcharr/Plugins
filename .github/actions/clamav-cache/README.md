# ClamAV preparation and warming

`action.yml` is shared by PR scans and `warm-scan-caches.yml`. It restores apt
packages and engine-compatible definitions, installs current ClamAV packages,
and always runs `freshclam`, including after an exact cache hit. Restore failures
fall back to local downloads. Install or update failures fail the job rather
than scanning with definitions that could not be checked.
The updater starts without sudo as the runner account and uses a runner-temporary
log. Starting as root would let the configured `DatabaseOwner` drop privileges
to `clamav`, which cannot traverse private runner-temporary directories.

The action never saves caches. PR scans explicitly use read-only cache access.
Only the main-branch warming workflow publishes nonempty bounded payloads:
packages up to 256 MiB and definitions up to 512 MiB. Packages use weekly keys
including the runner image and architecture; definitions use daily keys including
the engine version. Older compatible entries can seed downloads and updates.
Keys rotate to publish updates, not to impose an expiration on existing entries.
GitHub manages cache eviction.

The **Warm scan caches** workflow supports manual dispatch on main. Its Monday
04:23 UTC schedule warms both CodeQL and ClamAV; the other daily runs warm only
ClamAV. Main pushes changing runtime queries warm CodeQL, and changes to this
action warm ClamAV. No plugin sources, scan results, or credentials are cached.
