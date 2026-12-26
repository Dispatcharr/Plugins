"""Draws the scoreboard and serves it as MPEG-TS on 127.0.0.1. Run: python server.py config.json"""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espn  # noqa: E402
import logos  # noqa: E402
import art  # noqa: E402
import odds  # noqa: E402
import music  # noqa: E402

W, H, FPS = 1280, 720, 5
PER_PAGE, PAGE_SECONDS = 6, 12
# Light cards under a dark navy header with red and gold accents
BG, CARD, INK, GREY = (237, 238, 240), (255, 255, 255), (29, 31, 35), (116, 121, 130)
NAVY, WHITE, GOLD, RED = (22, 28, 40), (255, 255, 255), (240, 188, 60), (204, 0, 0)
RULE = (224, 226, 230)


def font(size, bold=True):
    name = "RobotoCondensed-%s.ttf" % ("Bold" if bold else "Regular")
    try:
        return ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", name), size)
    except OSError:
        pass
    return ImageFont.load_default(size=size)


F_TITLE, F_SUB, F_NAME, F_SCORE, F_TAG = font(50), font(26, False), font(30), font(42), font(19)
F_TINY = font(16, False)
F_TAG_R = font(18, False)
F_SUB_B = font(27)


def fit(draw, text, f, width):
    if draw.textlength(text, font=f) <= width:
        return text
    while text and draw.textlength(text + "...", font=f) > width:
        text = text[:-1]
    return text.rstrip() + "..."


def message_page(text):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.text((W / 2, H / 2 - 40), "Fantasy Football", font=F_TITLE, fill=WHITE, anchor="mm")
    d.text((W / 2, H / 2 + 30), text, font=F_SUB, fill=GOLD, anchor="mm")
    return img


def fit_name(d, text, width, size):
    """Shrink a team name until it fits; only an extreme one still gets cut off."""
    for s in range(size, 15, -1):
        f = font(s)
        if d.textlength(text, font=f) <= width:
            return text, f
    return fit(d, text, f, width), f


def name_lines(d, text, width, wrap=True):
    """One line if it fits at a readable size, otherwise two, so bracket names stay whole."""
    for s in range(21, 16, -1):
        if d.textlength(text, font=font(s)) <= width:
            return [text], font(s)
    if not wrap:  # short rows in a big bracket have no room for a second line
        name, f = fit_name(d, text, width, 17)
        return [name], f
    words = text.split()
    for s in range(17, 11, -1):
        f = font(s)
        for i in range(len(words) - 1, 0, -1):
            lines = [" ".join(words[:i]), " ".join(words[i:])]
            if all(d.textlength(t, font=f) <= width for t in lines):
                return lines, f
    return [fit(d, text, f, width)], f


def team_logo(board, side, size):
    return logos.small(side.get("logo"), size) or art.helmet("%s:%s" % (board.get("id"), side.get("id")), size)


HOLD_SECONDS = 90  # how long a changed score stays marked, at the least
BLINK_SECONDS, BLINK_STEP = 4.8, 0.6  # four blinks each time a screen comes up


def draw_score(d, right, y, points, f, color, delta=0, show=True):
    """A right-aligned score. A changed one gets an arrow, turns green or red, goes heavier and blinks."""
    text = "%.2f" % points
    if not delta:
        d.text((right, y), text, font=f, fill=color, anchor="rm")
        return
    color = LIVE if delta > 0 else DONE
    x, tip = right - d.textlength(text, font=f) - 14, -8 if delta > 0 else 8
    d.polygon([(x - 9, y - tip), (x + 9, y - tip), (x, y + tip)], fill=color)
    if show:
        d.text((right, y), text, font=f, fill=color, anchor="rm", stroke_width=1, stroke_fill=color)


def all_sides(board):
    """Every side on screen this week: matchups, byes and the current bracket round."""
    for g in board["games"]:
        yield g["away"]
        yield g["home"]
    yield from board.get("byes") or []
    for games in board.get("bracket") or []:
        for game in games:
            yield from (s for s in game if s and s.get("now"))


class Changes:
    """Remembers the last score of every team and player, and which way it last moved."""

    def __init__(self):
        self.seen = {}
        self.tds = {}

    def _scored(self, key, count, now, hold):
        """(still being called out, only just happened) for a touchdown or field goal count."""
        old, when = self.tds.get(key, (count, None))
        if count > old:
            when = now
        elif count < old:  # ESPN took one back
            when = None
        self.tds[key] = (count, when)
        return when is not None and now - when <= hold, when == now

    def _delta(self, key, points, now, hold):
        old, delta, when = self.seen.get(key, (points, 0, 0))
        if abs(points - old) >= 0.005:
            delta, when = (1 if points > old else -1), now
        self.seen[key] = (points, delta, when)
        return delta if now - when <= hold else 0

    def mark(self, board, now, hold):
        """Set "delta" on each side and player; True if anything is flashing."""
        week = (board.get("id"), board.get("scoring_period"), board.get("week"))
        changed = False
        for side in all_sides(board):
            side["delta"] = self._delta(week + (side["id"],), side["points"], now, hold)
            changed = changed or bool(side["delta"])
            for p in side["players"]:
                p["delta"] = self._delta(week + (side["id"], p["name"]), p["points"], now, hold)
                p["td"], new_td = self._scored(week + (side["id"], p["name"]), p.get("tds", 0), now, hold)
                kicked, new_fg = self._scored(week + (side["id"], p["name"], "fg"), p.get("fgs", 0), now, hold)
                p["new"] = new_td or new_fg
                p["call"] = "TOUCHDOWN!" if p["td"] else "FIELD GOAL!" if kicked else ""
                changed = changed or bool(p["delta"]) or bool(p["call"])
        return changed


def game_of(games, pro):
    """(state, kickoff, clock, share left, red zone) for a player's NFL team."""
    info = tuple((games or {}).get(pro) or ())
    return info + (None, None, "", None, False)[len(info):]


def outlook(side, games):
    """(projected total, starters still to finish), or None without NFL game data."""
    if not games or not side["players"]:
        return None
    total, waiting = side["points"], 0
    for p in side["players"]:
        state, _, _, left, _ = game_of(games, p.get("pro"))
        if state in ("pre", "in"):
            waiting += 1
            share = 1.0 if state == "pre" else 0.5 if left is None else left
            total += p.get("proj", 0) * share
    return total, waiting


def add_chances(board, games):
    """Set "win" (0-100) on both sides of every matchup."""
    for g in board["games"]:
        sides = (g["away"], g["home"])
        if not games or not all(s["players"] for s in sides):
            continue
        looks = []
        for side in sides:
            variance = 0.0
            for p in side["players"]:
                state, _, _, left, _ = game_of(games, p.get("pro"))
                if state in ("pre", "in"):
                    share = 1.0 if state == "pre" else 0.5 if left is None else left
                    variance += (max(p.get("proj", 0), odds.FLOOR) * odds.SPREAD) ** 2 * share
            looks.append((outlook(side, games)[0], variance))
        sides[0]["win"] = odds.chance(looks[0], looks[1])
        sides[1]["win"] = 100 - sides[0]["win"]


def chart_page(board, sides, points, updated):
    """How the chances have moved: the line rises toward the first team, falls toward the second."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(img, d, board, updated)
    d.rounded_rectangle((40, 116, 1240, 672), radius=8, fill=CARD, outline=RULE, width=2)
    d.text((640, 148), "WIN PROBABILITY", font=F_NAME, fill=RED, anchor="mm")
    colors = (RED, (33, 82, 160))
    for i, side in enumerate(sides):
        right = i == 1
        x = 1150 if right else 80
        logo = team_logo(board, side, 50)
        img.paste(logo, (x + (50 - logo.width) // 2, 170 - logo.height // 2), logo)
        name, f = fit_name(d, side["name"], 330, 28)
        edge = x - 14 if right else x + 64
        d.text((edge, 154), name, font=f, fill=INK, anchor="rm" if right else "lm")
        d.text((edge, 190), "%d%%" % side.get("win", 50), font=F_TITLE, fill=colors[i],
               anchor="rm" if right else "lm")
    left, top, right, bottom = 130, 236, 1210, 628

    def y_of(pct):
        return bottom - (bottom - top) * pct / 100

    for pct, text in ((100, "100%"), (75, "75%"), (50, "50%"), (25, "75%"), (0, "100%")):
        d.line((left, y_of(pct), right, y_of(pct)), fill=GREY if pct == 50 else RULE, width=2 if pct == 50 else 1)
        d.text((left - 10, y_of(pct)), text, font=F_TINY, fill=colors[0] if pct > 50 else
               colors[1] if pct < 50 else GREY, anchor="rm")
    step = (right - left) / max(1, len(points) - 1)
    day, last_label = None, -100
    for i, (when, pct) in enumerate(points):
        x = left + i * step
        name = time.strftime("%a", time.localtime(when))
        if name != day:  # mark where each day's action starts
            day = name
            if x - last_label > 50:
                d.line((x, top, x, bottom), fill=RULE, width=1)
                d.text((x + 4, bottom + 18), name, font=F_TINY, fill=GREY, anchor="lm")
                last_label = x
        if i:
            px, py = left + (i - 1) * step, y_of(points[i - 1][1])
            d.line((px, py, x, y_of(pct)), fill=colors[0] if pct >= 50 else colors[1], width=4)
    end = colors[0] if points[-1][1] >= 50 else colors[1]
    d.ellipse((right - 8, y_of(points[-1][1]) - 8, right + 8, y_of(points[-1][1]) + 8), fill=end)
    return img


def _footer():
    """The plugin's name and version, read from its manifest so they never drift apart."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugin.json")) as f:
        manifest = json.load(f)
    return "%s v%s" % (manifest["name"], manifest["version"])


FOOTER = _footer()


def header(img, d, board, updated):
    """The same frame on every score screen: logo, name and week on top, plugin and version bottom left, update time bottom right."""
    d.rectangle((0, 0, W, 100), fill=NAVY)
    d.rectangle((0, 100, W, 104), fill=RED)
    left = 140
    logo = logos.small(board.get("league_logo"), 90) or art.goalposts(90)
    img.paste(logo, (32 + (90 - logo.width) // 2, 50 - logo.height // 2), logo)
    name, f = fit_name(d, board["name"].upper(), 900 - left, 48)
    d.text((left, 50), name, font=f, fill=WHITE, anchor="lm")
    week = (board.get("week_label") or "Week %s" % board["week"]).upper()
    d.rounded_rectangle((W - 68 - d.textlength(week, font=F_NAME), 28, W - 40, 72), radius=6, fill=GOLD)
    d.text((W - 54, 50), week, font=F_NAME, fill=NAVY, anchor="rm")
    d.text((40, H - 14), FOOTER, font=F_TAG_R, fill=GREY, anchor="ld")
    d.text((W - 40, H - 14), "Updated " + updated, font=F_TAG_R, fill=GREY, anchor="rd")


def bracket_page(board, updated, show=True):
    rounds = board["bracket"]
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(img, d, board, updated)
    n, gap = len(rounds), 44
    width = min(560, (W - 80 - gap * (n - 1)) // n)
    left = (W - (width * n + gap * (n - 1))) // 2
    top, height = 134, 540
    boxes = []  # per round: (x, middle y, team ids)
    for r, games in enumerate(rounds):
        slots = max(2 ** (n - 1 - r), len(games))
        x = left + r * (width + gap)
        title = ("Championship", "Semifinals", "Quarterfinals")[n - 1 - r] if n - 1 - r < 3 else "Round %d" % (r + 1)
        d.text((x + width / 2, 122), title.upper(), font=F_TAG, fill=RED, anchor="mm")
        step = height / slots
        row = int(min(46, (step - 8) / 2))
        boxes.append([])
        for i in range(slots):
            game = games[i] if i < len(games) else [None, None]
            mid = int(top + step * (i + 0.5))
            d.rounded_rectangle((x, mid - row, x + width, mid + row), radius=8, fill=CARD, outline=RULE, width=2)
            d.line((x + 10, mid, x + width - 10, mid), fill=RULE, width=2)
            boxes[r].append((x, mid, [s["id"] for s in game if s]))
            bye = bool(game[0]) != bool(game[1])
            decided = any(s and s["won"] for s in game)
            for k, side in enumerate(game):
                y = mid - row // 2 if k == 0 else mid + row // 2
                if not side:
                    d.text((x + 50, y), "BYE" if bye else "TBD", font=F_TAG, fill=GREY, anchor="lm")
                    continue
                color = GREY if decided and not side["won"] else INK
                if side.get("seed"):
                    d.text((x + 17, y), str(side["seed"]), font=F_TINY, fill=GREY, anchor="mm")
                size = min(28, row - 8)
                logo = team_logo(board, side, size)
                img.paste(logo, (x + 32 + (size - logo.width) // 2, y - logo.height // 2), logo)
                score = "" if bye else "%.2f" % side["points"]
                if score:
                    draw_score(d, x + width - 12, y, side["points"], F_SUB_B, color, side.get("delta"), show)
                start = x + 38 + size
                room = x + width - 12 - d.textlength(score, font=F_SUB_B) - 30 - start
                lines, f = name_lines(d, side["name"], room, row >= 40)
                for j, line in enumerate(lines):
                    d.text((start, y + (j * 2 - len(lines) + 1) * 9), line, font=f, fill=color, anchor="lm")
    for r in range(n - 1):
        for i, (x, mid, ids) in enumerate(boxes[r]):
            # follow a team into the next round; otherwise use its place in the bracket
            nxt = next((b for b in boxes[r + 1] if set(ids) & set(b[2])), None)
            nxt = nxt or boxes[r + 1][min(i // 2, len(boxes[r + 1]) - 1)]
            turn = x + width + gap // 2
            d.line((x + width, mid, turn, mid, turn, nxt[1], nxt[0], nxt[1]), fill=(176, 180, 188), width=2)
    return img


def score_pages(board, updated, show=True, games=None, matchups=True, extra=True):
    """matchups: the week's score screen. extra: the bracket in the playoffs, standings before them."""
    pages = []
    if extra:
        if board.get("bracket"):
            pages.append(bracket_page(board, updated, show))
        else:
            pages += standings_pages(board, updated)
    if matchups:
        # games already on the bracket are not repeated
        listed = [g for g in board["games"] if not (extra and board.get("bracket") and g["label"] == "PLAYOFFS")]
        if listed or not pages:
            pages += league_pages(dict(board, games=listed), updated, show, games)
    return pages


def standings_pages(board, updated, per_page=12):
    rows, pages = board.get("standings") or [], []
    for start in range(0, len(rows), per_page):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        header(img, d, board, updated)
        d.rounded_rectangle((40, 116, 1240, 678), radius=8, fill=CARD, outline=RULE, width=2)
        d.text((60, 138), "STANDINGS", font=F_TAG, fill=RED, anchor="lm")
        for x, text in ((880, "W-L"), (1050, "PTS FOR"), (1220, "PTS AGAINST")):
            d.text((x, 138), text, font=F_TAG, fill=GREY, anchor="rm")
        d.line((42, 158, 1238, 158), fill=INK, width=2)
        for i, row in enumerate(rows[start:start + per_page]):
            y = 180 + i * 42
            if i:
                d.line((60, y - 21, 1220, y - 21), fill=RULE, width=1)
            d.text((80, y), str(start + i + 1), font=F_SUB, fill=GREY, anchor="mm")
            logo = team_logo(board, row, 34)
            img.paste(logo, (110 + (34 - logo.width) // 2, y - logo.height // 2), logo)
            name, f = fit_name(d, row["name"], 560, 26)
            d.text((158, y), name, font=f, fill=INK, anchor="lm")
            record = "%d-%d" % (row["wins"], row["losses"]) + ("-%d" % row["ties"] if row["ties"] else "")
            d.text((880, y), record, font=F_SUB, fill=INK, anchor="rm")
            d.text((1050, y), "%.1f" % row["pf"], font=F_SUB, fill=INK, anchor="rm")
            d.text((1220, y), "%.1f" % row["pa"], font=F_SUB, fill=GREY, anchor="rm")
        pages.append(img)
    return pages


def league_pages(board, updated, show=True, games=None):
    nfl, games = games, board["games"]
    if not games:
        return [message_page("%s: no matchups this week" % board["name"])]
    pages = []
    for start in range(0, len(games), PER_PAGE):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        header(img, d, board, updated)
        for i, g in enumerate(games[start:start + PER_PAGE]):
            x, y = 40 + (i % 2) * 610, 116 + (i // 2) * 188
            d.rounded_rectangle((x, y, x + 590, y + 170), radius=8, fill=CARD, outline=RULE, width=2)
            d.line((x + 2, y + 37, x + 588, y + 37), fill=RULE, width=2)
            d.text((x + 20, y + 9), g["label"] or "MATCHUP", font=F_TAG, fill=RED)
            best = max(g["home"]["points"], g["away"]["points"])
            for row, side in enumerate((g["away"], g["home"])):
                ty = y + 68 + row * 62
                color = INK if side["points"] >= best else GREY
                logo = team_logo(board, side, 46)
                img.paste(logo, (x + 20 + (46 - logo.width) // 2, ty - logo.height // 2), logo)
                room = 570 - d.textlength("%.2f" % side["points"], font=F_SCORE) - 30 - 78
                name, f = fit_name(d, side["name"], room, 24)
                ahead = outlook(side, nfl)
                if ahead:
                    note = ["Proj %.1f" % ahead[0]] if ahead[1] else ["Final lineup"]
                    if "win" in side:
                        note.append("%d%% to win" % side["win"])
                    if ahead[1]:
                        note.append("%d left" % ahead[1])
                    d.text((x + 78, ty + 17), "  |  ".join(note), font=F_TINY, fill=GREY, anchor="lm")
                d.text((x + 78, ty - 8 if ahead else ty), name, font=f, fill=color, anchor="lm")
                draw_score(d, x + 570, ty, side["points"], F_SCORE, color, side.get("delta"), show)
        pages.append(img)
    return pages


LIVE, DONE = (22, 163, 74), (220, 38, 38)
SILVER = (196, 200, 208)  # position badge: not played yet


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


def kickoff_text(epoch):
    if not epoch:
        return ""
    t = time.localtime(epoch)
    return "%s %s" % (time.strftime("%a", t), time.strftime("%I:%M %p", t).lstrip("0"))


def focus_page(board, sides, label, updated, games=None, show=True, shout=False):
    """One matchup with each starter's points for this week."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(img, d, board, updated)
    best = max(s["points"] for s in sides)
    for i, side in enumerate(sides):
        x = 40 + i * 610
        d.rounded_rectangle((x, 116, x + 590, 672), radius=8, fill=CARD, outline=RULE, width=2)
        d.line((x + 2, 175, x + 588, 175), fill=INK, width=3)
        color = INK if side["points"] >= best else GREY
        logo = team_logo(board, side, 50)
        img.paste(logo, (x + 20 + (50 - logo.width) // 2, 146 - logo.height // 2), logo)
        room = 570 - d.textlength("%.2f" % side["points"], font=F_TITLE) - 32 - 82
        name, f = fit_name(d, side["name"], room, 27)
        d.text((x + 82, 146), name, font=f, fill=color, anchor="lm")
        draw_score(d, x + 570, 146, side["points"], F_TITLE, color, side.get("delta"), show)
        players = side["players"]
        step = min(48, 440 // max(1, len(players)))
        if not players:
            d.text((x + 20, 204), "No player detail from ESPN yet", font=F_SUB, fill=GREY, anchor="lm")
        for row, p in enumerate(players):
            y = 200 + row * step
            if row:
                d.line((x + 14, y - step // 2, x + 576, y - step // 2), fill=RULE, width=1)
            state, kickoff, clock, _, red = game_of(games, p.get("pro"))
            # the position badge shows game status: green playing, red finished, silver to come or bye
            badge = LIVE if state == "in" else DONE if state == "post" else SILVER if games else BG
            d.rounded_rectangle((x + 14, y - 13, x + 74, y + 13), radius=5, fill=badge)
            d.text((x + 44, y), p["slot"], font=F_TAG, fill=WHITE if badge in (LIVE, DONE) else INK, anchor="mm")
            under = (kickoff_text(kickoff) if state == "pre" else clock if state == "in"
                     else "BYE" if games and state is None else "")
            name = fit(d, p["name"], F_SUB, 340)
            ny = y - 8 if under or red else y  # make room for the game time underneath
            if shout and p.get("call"):  # takes turns with the name while the score blinks
                d.text((x + 90, ny), p["call"], font=F_SUB_B, fill=LIVE, anchor="lm", stroke_width=1,
                       stroke_fill=LIVE)
            else:
                d.text((x + 90, ny), name, font=F_SUB, fill=INK, anchor="lm")
            if under:
                d.text((x + 90, y + 14), under, font=F_TINY, fill=GREY, anchor="lm")
            if red and p["slot"] != "D/ST":
                tag = x + 90 + (d.textlength(under, font=F_TINY) + 10 if under else 0)
                d.rounded_rectangle((tag, y + 6, tag + d.textlength("RED ZONE", font=F_TINY) + 10, y + 23),
                                    radius=4, fill=RED)
                d.text((tag + 5, y + 14), "RED ZONE", font=F_TINY, fill=WHITE, anchor="lm")
            draw_score(d, x + 570, y, p["points"], F_NAME, INK, p.get("delta"), show)
        d.text((x + 20, 650), "Bench this week: %.2f" % side["bench"], font=F_TAG, fill=GREY, anchor="lm")
        ahead = outlook(side, games)
        if ahead:
            note = ["Projected %.1f" % ahead[0]] if ahead[1] else ["Lineup finished"]
            if "win" in side:
                note.append("Win %d%%" % side["win"])
            if ahead[1]:
                note.append("%d left" % ahead[1])
            d.text((x + 570, 650), "  |  ".join(note), font=F_TAG, fill=INK, anchor="rm")
    if len(sides) == 1:
        d.text((945, 380), "Bye week", font=F_TITLE, fill=GREY, anchor="mm")
    return img


def focus_pages(board, team_ids, updated, games=None, hot=None, history=None, win_ids=()):
    """Score card and/or win probability screen for chosen teams. Each page is three frames."""
    matchups = [([g["away"], g["home"]], g["label"]) for g in board["games"]]
    matchups += [([side], "") for side in board["byes"]]
    pages = []
    for sides, label in matchups:
        card = any(side["id"] in team_ids for side in sides)
        if card:
            changed = any(side.get("delta") or any(p.get("delta") or p.get("call") for p in side["players"]) for side in sides)
            scored = any(p.get("call") for side in sides for p in side["players"])
            on = focus_page(board, sides, label, updated, games)
            called = focus_page(board, sides, label, updated, games, True, True) if scored else on
            blank = focus_page(board, sides, label, updated, games, False) if changed else on
            if hot is not None and any(p.get("new") for side in sides if side["id"] in team_ids for p in side["players"]):
                hot.append(len(pages))
            pages.append((on, called, blank))  # settled, blink on, blink off
        if len(sides) == 2 and "win" in sides[0]:
            points = None
            if history is not None:  # every matchup is recorded, so a chart switched on later has its history
                key = "%s:%s:%s:%s" % (board.get("id"), board.get("week"), sides[0]["id"], sides[1]["id"])
                points = history.add(key, time.time(), sides[0]["win"])
            if any(side["id"] in win_ids for side in sides):
                points = points or [[int(time.time()), sides[0]["win"]]]
                pages.append((chart_page(board, sides, points * 2 if len(points) == 1 else points, updated),) * 3)
    return pages


def frame_index(elapsed):
    """Which of a page's three frames to send: settled, blink on or blink off."""
    seconds = elapsed % PAGE_SECONDS
    return 0 if seconds >= BLINK_SECONDS else 1 + int(seconds / BLINK_STEP) % 2


class State:
    def __init__(self, cfg):
        self.cfg = cfg
        self.changes = Changes()
        self.history = odds.History(os.path.join(os.path.dirname(cfg["status_file"]), "history.json"))
        self.pages = [(message_page("Loading scores...").tobytes(),) * 3]
        self.rotation = (0, time.monotonic())  # (first page, when it went up)

    def frame(self, now):
        pages, (first, since) = self.pages, self.rotation
        elapsed = max(0.0, now - since)
        return pages[(first + int(elapsed // PAGE_SECONDS)) % len(pages)][frame_index(elapsed)]

    def update(self):
        c, pages, errors, nfl, hot = self.cfg, [], {}, {}, []
        updated = time.strftime("%I:%M %p").lstrip("0")
        focus, wins = c.get("teams") or {}, c.get("wins") or {}
        brackets = c.get("brackets") or []
        show = list(c["leagues"])
        for other in list(brackets) + [int(k) for k in list(focus) + list(wins)]:
            if other not in show:
                show.append(other)
        for lid in show:
            try:
                board = espn.scoreboard(c["swid"], c["espn_s2"], c["season"], lid)
                board["league_logo"] = c.get("league_logo")
                hold = max(HOLD_SECONDS, len(self.pages) * PAGE_SECONDS + 15)  # at least one full rotation
                flashing = self.changes.mark(board, time.monotonic(), hold)
                week = board.get("scoring_period")
                if week not in nfl:
                    try:
                        nfl[week] = espn.nfl_games(week)
                    except Exception as e:  # scores still show without game status
                        errors["nfl"] = type(e).__name__
                        nfl[week] = {}
                add_chances(board, nfl[week])
                which = (lid in c["leagues"], lid in brackets)
                if any(which):
                    on = score_pages(board, updated, True, nfl[week], *which)
                    blank = score_pages(board, updated, False, nfl[week], *which) if flashing else on
                    pages += list(zip(on, on, blank))
                mine = []
                built = focus_pages(board, focus.get(str(lid), ()), updated, nfl[week], mine, self.history,
                                    wins.get(str(lid), ()))
                hot += [len(pages) + i for i in mine]
                pages += built
            except HTTPError as e:
                errors[str(lid)] = "ESPN returned %s" % e.code
                pages.append((message_page("League %s: ESPN returned %s. Check your cookies." % (lid, e.code)),) * 3)
            except Exception as e:  # keep the channel up whatever ESPN sends
                errors[str(lid)] = type(e).__name__
                pages.append((message_page("League %s: could not load scores" % lid),) * 3)
        done = []
        for frames in pages or [(message_page("No leagues selected"),) * 3]:
            raw = {}  # identical frames share one buffer
            for img in frames:
                if id(img) not in raw:
                    raw[id(img)] = img.tobytes()
            done.append(tuple(raw[id(img)] for img in frames))
        self.pages = done
        if hot and c.get("jump", True):  # a chosen team just scored: show that matchup now
            self.rotation = (hot[0], time.monotonic())
        with open(c["status_file"], "w") as f:
            json.dump({"updated": time.strftime("%Y-%m-%d %H:%M:%S"), "errors": errors}, f)

    def loop(self):
        while True:
            try:
                self.update()
            except Exception as e:
                print("update failed:", type(e).__name__, e, flush=True)
            time.sleep(max(30, self.cfg.get("refresh", 60)))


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
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/espn.ts":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "video/mp2t")
            self.end_headers()
            audio_in, audio_out = os.pipe()
            proc = subprocess.Popen(ffmpeg_cmd(audio_in), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    pass_fds=(audio_in,))
            os.close(audio_in)
            player = music.Player(audio_out, state.cfg.get("music"), state.cfg.get("volume", 50))

            def feed():
                start, n = time.monotonic(), 0
                try:
                    while proc.poll() is None:
                        proc.stdin.write(state.frame(time.monotonic()))
                        proc.stdin.flush()
                        n += 1
                        time.sleep(max(0, start + n / FPS - time.monotonic()))
                except (BrokenPipeError, ValueError, OSError):
                    pass

            threading.Thread(target=feed, daemon=True).start()
            try:
                while True:
                    chunk = proc.stdout.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                player.stop()
                proc.kill()
                proc.wait()

    return Handler


def main():
    with open(sys.argv[1]) as f:
        cfg = json.load(f)
    set_timezone(cfg.get("timezone"))  # containers usually run on UTC
    state = State(cfg)
    threading.Thread(target=state.loop, daemon=True).start()
    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer(("127.0.0.1", cfg["port"]), make_handler(state)).serve_forever()


if __name__ == "__main__":
    main()
