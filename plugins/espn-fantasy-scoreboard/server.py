"""Keeps the screens up to date and serves them as MPEG-TS on 127.0.0.1. Run: python server.py config.json"""
import json
import logging
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espn  # noqa: E402
import guide  # noqa: E402
import logos  # noqa: E402
import logs  # noqa: E402
import music  # noqa: E402
import odds  # noqa: E402
from render import (FOOTER, H, HOLD_SECONDS, PAGE_SECONDS, W, Changes, add_chances, clock_text,  # noqa: E402
                    focus_pages, frame_index, game_day_pages, message_page, score_pages)

FPS = 5
IDLE_SECONDS = 600  # how often ESPN is checked when no NFL game is on
MAX_BACKOFF = 900
KEEP_SECONDS = 900  # how long the last good screens stand in for a league ESPN will not serve
GUIDE_SECONDS = 1800
log = logging.getLogger("ffs.server")

# POSIX rules work even in containers that ship without the time zone database.
ZONES = {"America/New_York": "EST5EDT,M3.2.0,M11.1.0", "America/Chicago": "CST6CDT,M3.2.0,M11.1.0",
         "America/Denver": "MST7MDT,M3.2.0,M11.1.0", "America/Phoenix": "MST7",
         "America/Los_Angeles": "PST8PDT,M3.2.0,M11.1.0", "America/Anchorage": "AKST9AKDT,M3.2.0,M11.1.0",
         "Pacific/Honolulu": "HST10", "America/Halifax": "AST4ADT,M3.2.0,M11.1.0",
         "Europe/London": "GMT0BST,M3.5.0/1,M10.5.0", "Europe/Berlin": "CET-1CEST,M3.5.0,M10.5.0/3",
         "Australia/Sydney": "AEST-10AEDT,M10.1.0,M4.1.0/3"}


def set_timezone(name):
    os.environ["TZ"] = ZONES.get(name, ZONES["America/New_York"])
    time.tzset()


class State:
    def __init__(self, cfg):
        self.cfg = cfg
        self.changes = Changes()
        self.history = odds.History(os.path.join(os.path.dirname(cfg["status_file"]), "history.json"))
        self.pages = [(message_page("Loading scores...").tobytes(),) * 3]
        self.rotation = (0, time.monotonic())  # (first page, when it went up)
        self.problems = {}  # what is failing now, so each problem is logged once and again when it clears
        self.shown = None
        self.lock = threading.Lock()
        self.pending = []  # (when to show, screens, screens to jump to), for the score delay
        self.good = {}  # league id: (when, screens, screens to jump to)
        self.failures, self.retry_after, self.interval = 0, 0, None
        self.guide_due, self.guide_text = 0, None

    def release(self, now):
        """Put up any screens whose delay has passed."""
        with self.lock:
            due = [p for p in self.pending if p[0] <= now]
            if not due:
                return
            del self.pending[:len(due)]
            pages = due[-1][1]
            self.pages = pages
            hot = [i for i in due[-1][2] if i < len(pages)]
            if hot and self.cfg.get("jump", True):  # a chosen team just scored: show that matchup now
                log.info("a chosen team scored: jumping to its score card")
                self.rotation = (hot[0], now)

    def publish(self, pages, hot, now):
        delay = max(0, min(180, self.cfg.get("delay", 0))) if self.shown is not None else 0
        with self.lock:
            self.pending.append((now + delay, pages, hot))
        self.release(now)

    def next_check(self, nfl, errors, now):
        """Seconds until ESPN is asked again: often during games, rarely otherwise, slower while refused."""
        normal = max(30, self.cfg.get("refresh", 60))
        if errors:
            self.failures += 1
            return max(min(MAX_BACKOFF, normal * 2 ** min(self.failures - 1, 5)), min(MAX_BACKOFF, self.retry_after))
        self.failures = 0
        games = [g for week in nfl.values() for g in week.values()]
        if not games:  # no game status: assume there could be football
            return normal
        if any(g[0] == "in" for g in games):
            return normal
        kickoffs = [g[1] - now for g in games if g[0] == "pre" and g[1]]
        if not kickoffs:
            return IDLE_SECONDS
        return int(max(normal, min(IDLE_SECONDS, min(kickoffs) - 600)))  # back to normal 10 minutes before

    def write_guide(self, now):
        """Refresh guide.xml when its listings change; the plugin imports it into Dispatcharr."""
        path = self.cfg.get("guide_file")
        if not path or now < self.guide_due:
            return
        try:
            week, games = espn.nfl_schedule()
            text = guide.xmltv(week, games, time.time(), "Fantasy Scores")
            if text != self.guide_text or not os.path.exists(path):
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(path + ".tmp", path)
                self.guide_text = text
                log.info("guide listings updated (week %s, %d games)", week, len(games))
            self.guide_due = now + GUIDE_SECONDS
            self._problem("guide")
        except Exception as e:  # the screens carry on without listings
            self.guide_due = now + 300
            self._problem("guide", e)

    def _problem(self, name, error=None):
        """Call with an exception while something fails, and with nothing once it works."""
        if error is None:
            if self.problems.pop(name, None):
                log.info("%s: working again", name)
            return
        text = "ESPN returned %s" % error.code if isinstance(error, HTTPError) else type(error).__name__
        if self.problems.get(name) != text:
            hint = " (check the SWID and espn_s2 cookies)" if getattr(error, "code", None) in (401, 403) else ""
            unexpected = not isinstance(error, (HTTPError, OSError, ValueError))
            log.warning("%s: %s%s: %s", name, text, hint, logs.scrub(error), exc_info=error if unexpected else None)
            self.problems[name] = text
        return text

    def frame(self, now):
        self.release(now)
        pages, (first, since) = self.pages, self.rotation
        elapsed = max(0.0, now - since)
        return pages[(first + int(elapsed // PAGE_SECONDS)) % len(pages)][frame_index(elapsed)]

    def _reuse(self, lid, now, pages):
        """Keep showing a league's last good screens through a short outage."""
        when, kept = self.good.get(lid, (0, []))
        if not kept or now - when > KEEP_SECONDS:
            return False
        pages.extend(kept)
        return True

    def update(self):
        c, pages, errors, nfl, hot = self.cfg, [], {}, {}, []
        began, updated = time.monotonic(), clock_text()
        self.retry_after = 0
        focus, wins = c.get("teams") or {}, c.get("wins") or {}
        scoreboards, standings = c["leagues"], c.get("brackets") or []
        # settings started by a version before 1.14.0 have no playoff lists until the next Start
        playoffs = c.get("playoffs", list(scoreboards) + list(standings))
        consolation = c.get("consolation", scoreboards)
        show = list(scoreboards)
        for other in list(standings) + list(playoffs) + list(consolation) + [int(k) for k in list(focus) + list(wins)]:
            if other not in show:
                show.append(other)
        for lid in show:
            start = len(pages)
            try:
                board = espn.scoreboard(c["swid"], c["espn_s2"], c["season"], lid)
                board["league_logo"] = c.get("league_logo")
                board["mine"] = (c.get("mine") or {}).get(str(lid))
                hold = max(HOLD_SECONDS, len(self.pages) * PAGE_SECONDS + 15)  # at least one full rotation
                flashing = self.changes.mark(board, time.monotonic(), hold)
                week = board.get("scoring_period")
                if week not in nfl:
                    try:
                        nfl[week] = espn.nfl_games(week)
                        self._problem("NFL game status")
                    except Exception as e:  # scores still show without game status
                        errors["nfl"] = self._problem("NFL game status", e)
                        nfl[week] = {}
                add_chances(board, nfl[week])
                which = [lid in on for on in (scoreboards, standings, playoffs, consolation)]
                if any(which):
                    on = score_pages(board, updated, True, nfl[week], *which)
                    blank = score_pages(board, updated, False, nfl[week], *which) if flashing else on
                    pages += list(zip(on, on, blank))
                mine = []
                built = focus_pages(board, focus.get(str(lid), ()), updated, nfl[week], mine, self.history,
                                    wins.get(str(lid), ()))
                hot += [len(pages) + i for i in mine]
                pages += built
                self.good[lid] = (began, pages[start:])
                self._problem("league %s" % lid)
            except HTTPError as e:
                errors[str(lid)] = self._problem("league %s" % lid, e)
                self.retry_after = max(self.retry_after, _retry_after(e))
                del pages[start:]
                if e.code in (401, 403) or not self._reuse(lid, began, pages):
                    pages.append((message_page("League %s: ESPN returned %s. Check your cookies." % (lid, e.code)),) * 3)
            except Exception as e:  # keep the channel up whatever ESPN sends
                errors[str(lid)] = self._problem("league %s" % lid, e)
                del pages[start:]
                if not self._reuse(lid, began, pages):
                    pages.append((message_page("League %s: could not load scores" % lid),) * 3)
        if c.get("game_day"):
            try:
                week, games = espn.nfl_schedule()
                pages += [(img,) * 3 for img in game_day_pages(week, games, updated, c.get("league_logo"))]
                self._problem("game day")
                log.debug("game day: week %s, %d games", week, len(games))
            except Exception as e:  # the fantasy screens carry on without it
                errors["game day"] = self._problem("game day", e)
        done = []
        empty = "Nothing is switched on for this part of the season" if show else "No leagues selected"
        for frames in pages or [(message_page(empty),) * 3]:
            raw = {}  # identical frames share one buffer
            for img in frames:
                if id(img) not in raw:
                    raw[id(img)] = img.tobytes()
            done.append(tuple(raw[id(img)] for img in frames))
        self.publish(done, hot, time.monotonic())
        took = time.monotonic() - began
        level = logging.INFO if len(done) != self.shown else logging.DEBUG
        log.log(level, "updated: %d screens, %d problems, %.1fs", len(done), len(errors), took)
        self.shown = len(done)
        interval = self.next_check(nfl, errors, time.time())
        if interval != self.interval:
            log.info("checking ESPN every %ds", interval)
            self.interval = interval
        with open(c["status_file"] + ".tmp", "w") as f:  # swapped in whole, so Status never reads half a file
            json.dump({"updated": time.strftime("%Y-%m-%d %H:%M:%S"), "errors": errors, "screens": len(done),
                       "interval": interval}, f)
        os.replace(c["status_file"] + ".tmp", c["status_file"])

    def loop(self):
        while True:
            try:
                self.update()
            except Exception:
                log.exception("update failed; trying again")
                self.interval = None
            self.write_guide(time.monotonic())
            time.sleep(self.interval or max(30, self.cfg.get("refresh", 60)))


def _retry_after(error):
    """Seconds ESPN asked us to wait, or 0."""
    try:
        return int(error.headers.get("Retry-After") or 0)
    except (AttributeError, ValueError):
        return 0


def ffmpeg_cmd(audio_fd):
    return ["ffmpeg", "-hide_banner", "-loglevel", "warning",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "pipe:0",
            "-f", "s16le", "-sample_rate", str(music.RATE), "-ch_layout", "stereo", "-i", "pipe:%d" % audio_fd,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-pix_fmt", "yuv420p",
            "-r", "30", "-g", "30", "-b:v", "2000k", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-flush_packets", "1", "-f", "mpegts", "pipe:1"]


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            log.debug("http: " + fmt, *args)

        def do_GET(self):
            if self.path != "/espn.ts":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "video/mp2t")
            self.end_headers()
            audio_in, audio_out = os.pipe()
            try:
                proc = subprocess.Popen(ffmpeg_cmd(audio_in), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        pass_fds=(audio_in,))
            except OSError:
                log.exception("could not start ffmpeg")
                os.close(audio_in)
                os.close(audio_out)
                return
            os.close(audio_in)
            began, sent = time.monotonic(), 0
            log.info("stream started (encoder pid %d)", proc.pid)
            player = music.Player(audio_out, state.cfg.get("music"), state.cfg.get("volume", 50))

            def feed():
                start, n = time.monotonic(), 0
                try:
                    while proc.poll() is None:
                        proc.stdin.write(state.frame(time.monotonic()))
                        proc.stdin.flush()
                        n += 1
                        time.sleep(max(0, start + n / FPS - time.monotonic()))
                except (ValueError, OSError) as e:
                    log.debug("stopped feeding frames: %s", type(e).__name__)

            threading.Thread(target=feed, daemon=True).start()
            try:
                while True:
                    chunk = proc.stdout.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    sent += len(chunk)
                log.warning("the encoder stopped by itself; its messages are above")
            except (BrokenPipeError, ConnectionResetError):
                pass  # the viewer left
            finally:
                player.stop()
                proc.kill()
                proc.wait()
                log.info("stream ended after %.0fs, %.1f MB sent", time.monotonic() - began, sent / 1e6)

    return Handler


def main():
    with open(sys.argv[1]) as f:
        cfg = json.load(f)
    set_timezone(cfg.get("timezone"))  # containers usually run on UTC
    logs.hide(cfg.get("swid"), cfg.get("espn_s2"))
    logs.setup(cfg.get("debug"))
    logos.UPLOADS = cfg.get("logos_dir") or ""
    log.info("%s starting: port %s, scoreboards %s, standings %s, brackets %s, consolation %s, game day %s, refresh %ss, time zone %s",
             FOOTER, cfg.get("port"), cfg.get("leagues"), cfg.get("brackets"), cfg.get("playoffs"), cfg.get("consolation"), bool(cfg.get("game_day")),
             cfg.get("refresh"), cfg.get("timezone"))
    try:
        state = State(cfg)
        ThreadingHTTPServer.allow_reuse_address = True
        server = ThreadingHTTPServer(("127.0.0.1", cfg["port"]), make_handler(state))
    except OSError as e:
        log.error("cannot start on port %s: %s. Pick another internal port in settings.", cfg.get("port"), e)
        sys.exit(1)
    threading.Thread(target=state.loop, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
