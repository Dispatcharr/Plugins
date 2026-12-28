import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    from . import espn, guide, logs
except ImportError:
    import espn
    import guide
    import logs

CHANNEL_NAME = "Fantasy Scores"
LOG_LIMIT = 2_000_000  # server.log is rolled over to server.log.1 at this size



def _read(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        os.chmod(path + ".tmp", 0o600)  # holds the cookies: owner only, set before anything is written
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def _python():
    venv = os.path.join(sys.prefix, "bin", "python")
    return venv if os.path.exists(venv) else (shutil.which("python3") or "python3")


def _season(settings):
    return int(settings.get("season") or espn.season_now())


def _number(settings, key, default):
    return int(settings.get(key) or default)


def _selected(settings, data_dir, key="league"):
    """League ids with the scoreboard ("league") or bracket/standings ("bracket") switch on."""
    known = _read(os.path.join(data_dir, "leagues.json"), {})
    ids = [int(i) for i in known if settings.get("%s_%s" % (key, i))]
    for part in str(settings.get("extra_ids") or "").replace(" ", "").split(","):
        if part.isdigit() and int(part) not in ids:
            ids.append(int(part))
    return ids


def _league(entry, lid):
    """leagues.json entries were plain names in version 0.1."""
    return entry if isinstance(entry, dict) else {"name": entry or "League %s" % lid, "teams": {}}


def _focus(settings, data_dir, key="team"):
    """{league id: [team ids]} with the score card ("team") or win probability ("win") switch on."""
    picked = {}
    for lid, entry in _read(os.path.join(data_dir, "leagues.json"), {}).items():
        ids = [int(t) for t in _league(entry, lid)["teams"] if settings.get("%s_%s_%s" % (key, lid, t))]
        if ids:
            picked[lid] = ids
    return picked


def _config(settings, data_dir):
    return {"swid": settings.get("swid", ""), "espn_s2": settings.get("espn_s2", ""),
            "season": _season(settings), "leagues": _selected(settings, data_dir),
            "teams": _focus(settings, data_dir),
            "wins": _focus(settings, data_dir, "win"), "brackets": _selected(settings, data_dir, "bracket"),
            "port": _number(settings, "port", 5970), "refresh": _number(settings, "refresh", 60),
            "status_file": os.path.join(data_dir, "status.json"),
            "music": str(settings.get("music") or "").strip(), "volume": _number(settings, "volume", 50),
            "timezone": str(settings.get("timezone") or "America/New_York").strip(),
            "jump": bool(settings.get("jump", True)),
            "game_day": bool(settings.get("game_day", False)),
            "delay": max(0, min(180, _number(settings, "delay", 0))),
            "guide_file": os.path.join(data_dir, "guide.xml") if settings.get("guide", True) else "",
            "debug": bool(settings.get("debug", False)),
            "league_logo": str(settings.get("league_logo") or "").strip()}


def _logo_source(context, setting):
    """(address Dispatcharr can show, True if it is the user's own) for the channel's guide logo."""
    if setting.startswith(("http://", "https://")):
        return setting, True
    if setting:  # a file name uploaded on the Logos page
        root = os.path.realpath(context["dispatcharr"]["directories"]["logos"])
        path = os.path.realpath(os.path.join(root, setting))
        if path.startswith(root + os.sep) and os.path.isfile(path):
            return path, True
    path = os.path.join(context["dispatcharr"]["ensure_directory"]("logos"), "fantasy_scoreboard_goalposts.png")
    shutil.copyfile(os.path.join(HERE, "logo.png"), path)
    return path, False


def _set_logo(context, channel, setting, data_dir):
    """Put the logo on the channel. A logo picked by hand stays unless the setting names one."""
    from apps.channels.models import Logo

    note = os.path.join(data_dir, "channel_logo.json")
    try:
        address, own = _logo_source(context, setting)
    except ValueError as e:  # Dispatcharr refuses a logos folder that is a symlink; the channel works without a logo
        context["logger"].warning("channel logo not set: %s", e)
        return
    if not own and channel.logo_id not in (None, _read(note, {}).get("id")):
        return
    logo, _ = Logo.objects.get_or_create(url=address, defaults={"name": "%s logo" % CHANNEL_NAME})
    if channel.logo_id != logo.id:
        channel.logo = logo
        channel.save(update_fields=["logo"])
    _write(note, {"id": logo.id})


def _tail(path, count, only=()):
    """The last lines of a log, optionally only those containing one of some words."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 65536))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    return [logs.scrub(line) for line in lines if not only or any(word in line for word in only)][-count:]


def _brief(lines, count=2):
    """Recent warnings cut down to fit Status: no timestamps or object addresses, repeats once."""
    out = []
    for line in reversed(lines):
        text = re.sub(r"^.*? (WARNING|ERROR) +| <[^<>]* object at 0x[0-9a-f]+>", "", line)[:90]
        if text not in out:
            out.append(text)
    return list(reversed(out[:count]))


def _roll(path):
    """Keep the log small. Copy then truncate, so a running process keeps writing to the same file."""
    try:
        if os.path.getsize(path) > LOG_LIMIT:
            shutil.copyfile(path, path + ".1")
            os.truncate(path, 0)
    except OSError:
        pass


def _import_guide(context, path):
    """Point a guide source at our listings file, give the channel that guide, and ask for a refresh.

    Returns False while there is no channel yet."""
    from django.db import close_old_connections
    from apps.channels.models import ChannelStream
    from apps.epg.models import EPGData, EPGSource

    close_old_connections()
    try:
        link = ChannelStream.objects.filter(stream__name=CHANNEL_NAME, stream__is_custom=True).first()
        if link is None:
            return False
        source = EPGSource.objects.filter(name=CHANNEL_NAME, source_type="xmltv").first()
        created = source is None
        if created:  # creating it starts the first import
            source = EPGSource.objects.create(name=CHANNEL_NAME, source_type="xmltv", file_path=path)
        elif source.file_path != path:
            source.file_path = path
            source.save(update_fields=["file_path"])
        data, _ = EPGData.objects.get_or_create(tvg_id=guide.GUIDE_ID, epg_source=source,
                                                defaults={"name": CHANNEL_NAME})
        channel = link.channel
        if channel.epg_data_id is None:  # a guide picked by hand stays
            channel.epg_data = data
            channel.save(update_fields=["epg_data"])
        if not created and source.is_active:
            context["dispatch_internal_task"]("apps.epg.tasks.refresh_epg_data", args=[source.id])
        return True
    finally:
        close_old_connections()


def _ensure_channel(context, number, port, logo, data_dir, previous=1070):
    from django.db import transaction
    from apps.channels.models import Channel, ChannelGroup, ChannelStream, Stream

    url = "http://127.0.0.1:%d/espn.ts" % port
    with transaction.atomic():
        stream = Stream.objects.filter(name=CHANNEL_NAME, is_custom=True).first()
        if stream is None:
            stream = Stream.objects.create(name=CHANNEL_NAME, url=url, is_custom=True)
        elif stream.url != url:
            stream.url = url
            stream.save()
        link = ChannelStream.objects.filter(stream=stream).first()
        if link:
            channel = link.channel
            _set_logo(context, channel, logo, data_dir)
            # move only when the setting changed, so a renumber made in Channels is kept
            if number != previous and number != channel.channel_number:
                if Channel.objects.filter(channel_number=number).exclude(pk=channel.pk).exists():
                    raise ValueError("Channel number %d is taken. Pick another in settings." % number)
                old, channel.channel_number = channel.channel_number, number
                channel.save(update_fields=["channel_number"])
                return "Moved channel %g to %g." % (old, number)
            return "Channel %g already exists." % channel.channel_number
        if Channel.objects.filter(channel_number=number).exists():
            raise ValueError("Channel number %d is taken. Pick another in settings." % number)
        group, _ = ChannelGroup.objects.get_or_create(name="Sports")
        channel = Channel.objects.create(name=CHANNEL_NAME, channel_number=number, channel_group=group)
        ChannelStream.objects.create(channel=channel, stream=stream, order=0)
        _set_logo(context, channel, logo, data_dir)
    return "Created channel %d." % number


class Plugin:
    name = "Fantasy Scoreboard for ESPN"

    def get_fields(self, context):
        fields = [
            {"id": "cookie_help", "label": "Finding your cookies", "type": "info",
             "description": "While signed in to ESPN, the ESPN Cookie Finder extension for Chrome shows both values: "
                            "https://chromewebstore.google.com/detail/espn-cookie-finder/oapfffhnckhffnpiophbcmjnpomjkfcj (third-party; it can read these cookies, so install it only if you trust it)."},
            {"id": "swid", "label": "ESPN SWID cookie", "type": "string", "input_type": "password", "default": ""},
            {"id": "espn_s2", "label": "ESPN espn_s2 cookie", "type": "string", "input_type": "password", "default": ""},
            {"id": "season", "label": "Season year (0 = current)", "type": "number", "default": 0},
            {"id": "channel_number", "label": "Channel number", "type": "number", "default": 1070},
            {"id": "refresh", "label": "Refresh scores every (seconds)", "type": "number", "default": 60},
            {"id": "timezone", "label": "Time zone", "type": "select", "default": "America/New_York",
             "options": [{"value": v, "label": n} for v, n in (
                 ("America/New_York", "Eastern"), ("America/Chicago", "Central"), ("America/Denver", "Mountain"),
                 ("America/Phoenix", "Arizona"), ("America/Los_Angeles", "Pacific"),
                 ("America/Anchorage", "Alaska"), ("Pacific/Honolulu", "Hawaii"), ("America/Halifax", "Atlantic"), ("Europe/London", "UK and Ireland"),
                 ("Europe/Berlin", "Central Europe"), ("Australia/Sydney", "Australia Eastern"))]},
            {"id": "league_logo", "label": "League and channel logo (web address, or a file name uploaded on the Logos page; blank = goalposts)",
             "type": "string", "default": ""},
            {"id": "music", "label": "Music: a radio stream address, or a file or folder name in /data/music (blank = silent, . = whole folder)",
             "type": "string", "default": ""},
            {"id": "volume", "label": "Music volume (1-100)", "type": "number", "default": 50},
            {"id": "game_day", "label": "NFL Game Day screen: this week's kickoff times, TV networks and live scores", "type": "boolean",
             "default": False},
            {"id": "guide", "label": "Show program listings for the channel in the guide", "type": "boolean",
             "default": True},
            {"id": "delay", "label": "Delay scores by (seconds, 0-180), so they do not get ahead of a game stream", "type": "number",
             "default": 0},
            {"id": "jump", "label": "Jump to a score card when its players score", "type": "boolean",
             "default": True},
            {"id": "debug", "label": "Detailed logging (for troubleshooting; applies after Save and Start)", "type": "boolean",
             "default": False},
            {"id": "port", "label": "Internal port", "type": "number", "default": 5970},
            {"id": "extra_ids", "label": "Extra league IDs (comma-separated, for leagues not listed)", "type": "string", "default": ""},
        ]
        known = _read(os.path.join(context.get("data_dir") or "", "leagues.json"), {})
        for lid, entry in sorted(known.items(), key=lambda kv: _league(kv[1], kv[0])["name"]):
            league = _league(entry, lid)
            fields.append({"id": "head_%s" % lid, "label": "━━  %s  ━━" % league["name"], "type": "info",
                           "description": "League screens first, then two switches for each team."})
            fields.append({"id": "league_%s" % lid, "label": "League  |  Scoreboard", "type": "boolean", "default": False})
            fields.append({"id": "bracket_%s" % lid, "label": "League  |  Playoff bracket (playoffs) or standings (regular season)",
                           "type": "boolean", "default": False})
            for tid, name in sorted(league["teams"].items(), key=lambda kv: kv[1].lower()):
                fields.append({"id": "team_%s_%s" % (lid, tid), "label": "%s  |  Score card" % name, "type": "boolean", "default": False})
                fields.append({"id": "win_%s_%s" % (lid, tid), "label": "%s  |  Win probability" % name, "type": "boolean", "default": False})
        return fields

    def run(self, action, params, context):
        settings, data = context["settings"], context["data_dir"]
        state_file = os.path.join(data, "state.json")
        log = context["logger"]
        logs.hide(settings.get("swid"), settings.get("espn_s2"))
        try:
            if action == "find":
                if not (settings.get("swid") and settings.get("espn_s2")):
                    return {"status": "error", "message": "Enter both cookies and save first."}
                season = _season(settings)
                found = espn.find_leagues(settings["swid"], settings["espn_s2"], season)
                ids = list(found) + [i for i in _selected(settings, data) if i not in found]
                leagues, failed = {}, []
                for i in ids:  # one bad league ID must not hide the others
                    try:
                        leagues[str(i)] = espn.league_info(settings["swid"], settings["espn_s2"], season, i)
                    except Exception as e:
                        log.warning("league %s could not be read: %s", i, logs.scrub("%s: %s" % (type(e).__name__, e)))
                        failed.append(str(i))
                log.info("find leagues, season %s: %d read, %d failed", season, len(leagues), len(failed))
                if not leagues:
                    return {"status": "error", "message": "No leagues could be read (%s). Check the cookies and season, "
                            "or add the league IDs by hand." % (", ".join(failed) or "none found")}
                _write(os.path.join(data, "leagues.json"), leagues)
                note = " Could not read league %s." % ", ".join(failed) if failed else ""
                return {"status": "ok", "message": "Found: %s. Press Reload Plugin to see the teams.%s" % (", ".join(
                    v["name"] for v in leagues.values()), note), "_dispatcharr": {"refresh": "plugin"}}
            if action == "start":
                cfg = _config(settings, data)
                if not (cfg["leagues"] or cfg["brackets"] or cfg["teams"] or cfg["wins"]):
                    return {"status": "error", "message": "Switch on at least one screen and save."}
                check = subprocess.run([_python(), "-c", "import PIL"], capture_output=True)
                if check.returncode:
                    return {"status": "error", "message": "The Pillow image library is missing in this container."}
                number = _number(settings, "channel_number", 1070)
                number_file = os.path.join(data, "channel.json")
                message = _ensure_channel(context, number, cfg["port"], cfg["league_logo"], data,
                                          _read(number_file, {}).get("number", 1070))
                _write(number_file, {"number": number})
                _write(state_file, {"run": True, "config": cfg})
                log.info("start: %s Leagues %s, game day %s, detailed logging %s", message, cfg["leagues"],
                         cfg["game_day"], cfg["debug"])
                return {"status": "ok", "message": message + " Scoreboard starts within 10 seconds."}
            if action == "stop":
                _write(state_file, {"run": False})
                log.info("stop requested")
                return {"status": "ok", "message": "Stopping."}
            if action == "status":
                state = _read(state_file, {})
                last = _read(os.path.join(data, "status.json"), {})
                errors = ", ".join("%s: %s" % kv for kv in (last.get("errors") or {}).items()) or "none"
                running = bool(state.get("run"))
                log_file = os.path.join(data, "server.log")
                message = "%s. Last ESPN update: %s. Screens: %s. Errors: %s" % (
                    "Running" if running else "Stopped", last.get("updated", "never"), last.get("screens", "?"), errors)
                try:
                    age = time.time() - os.path.getmtime(os.path.join(data, "status.json"))
                    if running and age > 3 * max(60, int(last.get("interval") or (state.get("config") or {}).get("refresh", 60))):
                        message += ". No update for %d minutes: see the log" % (age // 60)
                except OSError:
                    pass
                recent = _brief(_tail(log_file, 20, (" WARNING ", " ERROR ")))
                if recent:
                    message += ". Recent warnings: " + " / ".join(recent)
                return {"status": "ok", "message": message + ". Full log: " + log_file}
        except Exception as e:
            log.error("fantasy scoreboard %s failed:\n%s", action, logs.scrub(traceback.format_exc()))
            return {"status": "error", "message": logs.scrub("%s: %s" % (type(e).__name__, e))}
        return {"status": "error", "message": "Unknown action"}

    def on_leader_acquired(self, context):
        data = context["data_dir"]
        log = context.get("logger") or logging.getLogger(__name__)

        def supervise(stop_event):
            # Keeps one renderer process matching state.json, including after a restart.
            proc, running, started, delay, next_try = None, None, 0.0, 5, 0.0
            imported, import_after = 0.0, 0.0  # the guide file last handed to Dispatcharr
            log_file = os.path.join(data, "server.log")

            def end():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    log.warning("scoreboard did not stop in time; killing it")
                    proc.kill()
                    proc.wait()

            while not stop_event.is_set():
                try:
                    state = _read(os.path.join(data, "state.json"), {})
                    want = state.get("config") if state.get("run") else None
                    if want != running:  # new settings, or stopped: act at once
                        if proc:
                            log.info("stopping the scoreboard (%s)", "new settings" if want else "stop requested")
                            end()
                            proc = None
                        running, delay, next_try = want, 5, 0.0
                    if proc and proc.poll() is not None:
                        delay = min(300, delay * 2) if time.monotonic() - started < 60 else 5
                        log.error("scoreboard exited with code %s; restarting in %ds. Last lines of server.log:\n%s",
                                  proc.returncode, delay, "\n".join(_tail(log_file, 8)))
                        proc, next_try = None, time.monotonic() + delay
                    if want and proc is None and time.monotonic() >= next_try:
                        cfg_file = os.path.join(data, "config.json")
                        _write(cfg_file, dict(want, logos_dir=context["dispatcharr"]["directories"]["logos"]))
                        _roll(log_file)
                        with open(log_file, "a") as out:  # appended, so the reason for a crash survives the restart
                            proc = subprocess.Popen([_python(), os.path.join(HERE, "server.py"), cfg_file],
                                                    stdout=out, stderr=out)
                        started = time.monotonic()
                        log.info("scoreboard started (pid %d), log: %s", proc.pid, log_file)
                    _roll(log_file)
                    listing = (want or {}).get("guide_file")
                    if listing and os.path.isfile(listing) and time.monotonic() >= import_after:
                        changed = os.path.getmtime(listing)
                        if changed != imported:
                            import_after = time.monotonic() + 60
                            if _import_guide(context, listing):
                                imported = changed
                                log.info("guide listings sent to Dispatcharr")
                except Exception:  # the supervisor must outlive a bad file or a full disk
                    log.error("scoreboard supervisor: %s", logs.scrub(traceback.format_exc()))
                    next_try = time.monotonic() + 30
                stop_event.wait(5)
            if proc:
                end()

        context["start_service"](supervise, name="fantasy-scoreboard")
