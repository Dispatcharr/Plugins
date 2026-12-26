import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    from . import espn
except ImportError:
    import espn

CHANNEL_NAME = "Fantasy Scores"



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
            "league_logo": str(settings.get("league_logo") or "").strip()}


def _ensure_channel(number, port):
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
            return "Channel %g already exists." % link.channel.channel_number
        if Channel.objects.filter(channel_number=number).exists():
            raise ValueError("Channel number %d is taken. Pick another in settings." % number)
        group, _ = ChannelGroup.objects.get_or_create(name="Sports")
        channel = Channel.objects.create(name=CHANNEL_NAME, channel_number=number, channel_group=group)
        ChannelStream.objects.create(channel=channel, stream=stream, order=0)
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
            {"id": "league_logo", "label": "League logo (web address, or a file name uploaded on the Logos page)",
             "type": "string", "default": ""},
            {"id": "music", "label": "Music: a radio stream address, or a file or folder name in /data/music (blank = silent, . = whole folder)",
             "type": "string", "default": ""},
            {"id": "volume", "label": "Music volume (1-100)", "type": "number", "default": 50},
            {"id": "jump", "label": "Jump to a score card when its players score", "type": "boolean",
             "default": True},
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
        try:
            if action == "find":
                if not (settings.get("swid") and settings.get("espn_s2")):
                    return {"status": "error", "message": "Enter both cookies and save first."}
                season = _season(settings)
                found = espn.find_leagues(settings["swid"], settings["espn_s2"], season)
                ids = list(found) + [i for i in _selected(settings, data) if i not in found]
                leagues = {str(i): espn.league_info(settings["swid"], settings["espn_s2"], season, i) for i in ids}
                if not leagues:
                    return {"status": "error", "message": "No leagues found. Add the league IDs by hand."}
                _write(os.path.join(data, "leagues.json"), leagues)
                return {"status": "ok", "message": "Found: %s. Press Reload Plugin to see the teams." % ", ".join(
                    v["name"] for v in leagues.values()), "_dispatcharr": {"refresh": "plugin"}}
            if action == "start":
                cfg = _config(settings, data)
                if not (cfg["leagues"] or cfg["brackets"] or cfg["teams"] or cfg["wins"]):
                    return {"status": "error", "message": "Switch on at least one screen and save."}
                check = subprocess.run([_python(), "-c", "import PIL"], capture_output=True)
                if check.returncode:
                    return {"status": "error", "message": "The Pillow image library is missing in this container."}
                message = _ensure_channel(_number(settings, "channel_number", 1070), cfg["port"])
                _write(state_file, {"run": True, "config": cfg})
                return {"status": "ok", "message": message + " Scoreboard starts within 10 seconds."}
            if action == "stop":
                _write(state_file, {"run": False})
                return {"status": "ok", "message": "Stopping."}
            if action == "status":
                state = _read(state_file, {})
                last = _read(os.path.join(data, "status.json"), {})
                errors = ", ".join("%s: %s" % kv for kv in (last.get("errors") or {}).items()) or "none"
                return {"status": "ok", "message": "%s. Last ESPN update: %s. Errors: %s" % (
                    "Running" if state.get("run") else "Stopped", last.get("updated", "never"), errors)}
        except Exception as e:
            context["logger"].exception("fantasy scoreboard %s failed", action)
            return {"status": "error", "message": "%s: %s" % (type(e).__name__, e)}
        return {"status": "error", "message": "Unknown action"}

    def on_leader_acquired(self, context):
        data = context["data_dir"]

        def supervise(stop_event):
            # Keeps one renderer process matching state.json, including after a restart.
            proc, running = None, None
            while not stop_event.is_set():
                state = _read(os.path.join(data, "state.json"), {})
                want = state.get("config") if state.get("run") else None
                if proc and (want != running or proc.poll() is not None):
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    proc = None
                if want and proc is None:
                    cfg_file = os.path.join(data, "config.json")
                    _write(cfg_file, want)
                    with open(os.path.join(data, "server.log"), "w") as log:
                        proc = subprocess.Popen([_python(), os.path.join(HERE, "server.py"), cfg_file],
                                                stdout=log, stderr=log)
                    running = want
                stop_event.wait(5)
            if proc:
                proc.terminate()

        context["start_service"](supervise, name="fantasy-scoreboard")
