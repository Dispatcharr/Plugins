"""Draws every screen. No network or streaming here, apart from fetching logos."""
import json
import os
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

import art
import logos
import odds
from espn import round_name

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720
PER_PAGE, PAGE_SECONDS = 6, 12
# Light cards under a dark navy header with red and gold accents
BG, CARD, INK, GREY = (237, 238, 240), (255, 255, 255), (29, 31, 35), (116, 121, 130)
NAVY, WHITE, GOLD, RED = (22, 28, 40), (255, 255, 255), (240, 188, 60), (204, 0, 0)
RULE = (224, 226, 230)
MINE = (255, 243, 208)  # behind the owner's own team, with a GOLD bar at the edge
LIVE, DONE = (22, 163, 74), (220, 38, 38)
SILVER = (196, 200, 208)  # position badge: not played yet


@lru_cache(maxsize=None)  # a few dozen sizes at most; names are re-fitted on every redraw
def font(size, bold=True):
    name = "RobotoCondensed-%s.ttf" % ("Bold" if bold else "Regular")
    try:
        return ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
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


def mark_mine(d, board, side, box, corners=(False,) * 4, bar_right=False):
    """Highlight one team's area if it is the owner's team. Draw it before the text and rules.

    corners: which to round (top left, top right, bottom right, bottom left), to sit inside a card."""
    if board.get("mine") is None or side.get("id") != board["mine"]:
        return
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=6, fill=MINE, corners=corners)
    near = (corners[1], corners[2]) if bar_right else (corners[0], corners[3])
    bar = (x1 - 6, y0, x1, y1) if bar_right else (x0, y0, x0 + 6, y1)
    d.rounded_rectangle(bar, radius=6, fill=GOLD, corners=(False, near[0], near[1], False) if bar_right
                        else (near[0], False, False, near[1]))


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
    """(state, kickoff, clock, share left, red zone, TV) for a player's NFL team."""
    info = tuple((games or {}).get(pro) or ())
    return info + (None, None, "", None, False, "")[len(info):]


def outlook(side, games):
    """(projected total, starters still to finish), or None without NFL game data."""
    if not games or not side["players"]:
        return None
    total, waiting = side["points"], 0
    for p in side["players"]:
        state, _, _, left = game_of(games, p.get("pro"))[:4]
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
                state, _, _, left = game_of(games, p.get("pro"))[:4]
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
        mark_mine(d, board, side, (792, 118, 1238, 214) if right else (42, 118, 488, 214),
                  (not right, right, False, False), right)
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
    with open(os.path.join(HERE, "plugin.json")) as f:
        manifest = json.load(f)
    return "%s v%s" % (manifest["name"], manifest["version"])


FOOTER = _footer()


def header(img, d, board, updated):
    """The same frame on every score screen: logo, name and week on top, plugin and version bottom left, update time bottom right."""
    d.rectangle((0, 0, W, 100), fill=NAVY)
    d.rectangle((0, 100, W, 104), fill=RED)
    left = 140
    logo = logos.small(board.get("league_logo"), 90, uploads=True) or art.goalposts(90)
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
        d.text((x + width / 2, 122), round_name(r, n).upper(), font=F_TAG, fill=RED, anchor="mm")
        step = height / slots
        row = int(min(46, (step - 8) / 2))
        boxes.append([])
        for i in range(slots):
            game = games[i] if i < len(games) else [None, None]
            mid = int(top + step * (i + 0.5))
            d.rounded_rectangle((x, mid - row, x + width, mid + row), radius=8, fill=CARD, outline=RULE, width=2)
            for k, side in enumerate(game):
                if side:
                    mark_mine(d, board, side, (x + 2, mid + 1, x + width - 2, mid + row - 2) if k else
                              (x + 2, mid - row + 2, x + width - 2, mid - 1), (not k, not k, bool(k), bool(k)))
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


def consolation_board(board):
    """The same league with the badge naming these games, which are not part of the bracket's round."""
    return dict(board, week_label="Consolation")


def score_pages(board, updated, show=True, games=None, scoreboard=True, standings=True, bracket=True, consolation=True):
    """A league's own screens. The first two switches count in the regular season, the last two in the playoffs."""
    if board.get("bracket"):
        pages = [bracket_page(board, updated, show)] if bracket else []
        listed = [g for g in board["games"] if g["label"] != "PLAYOFFS"]  # the rest are on the bracket
        if consolation and listed:
            pages += league_pages(dict(consolation_board(board), games=listed), updated, show, games)
        return pages
    pages = standings_pages(board, updated) if standings else []
    if scoreboard and (board["games"] or not pages):
        pages += league_pages(board, updated, show, games)
    return pages


def _draw_outlook(d, right, y, row):
    """A team's playoff chance, or a badge once ESPN says it is settled."""
    badge = {"top": ("TOP SEED", LIVE), "in": ("CLINCHED", LIVE), "out": ("ELIMINATED", DONE)}.get(row["status"])
    if badge:
        d.rounded_rectangle((right - 116, y - 15, right, y + 15), radius=6, fill=badge[1])
        d.text((right - 58, y), badge[0], font=F_TAG, fill=WHITE, anchor="mm")
    elif row["chance"] is not None:
        # never 0% or 100% before it is settled
        pct = round(row["chance"] * 100)
        text = "<1%" if pct < 1 else ">99%" if pct > 99 else "%d%%" % pct
        d.text((right, y), text, font=F_SUB, fill=INK, anchor="rm")


def standings_pages(board, updated, per_page=12):
    rows, pages = board.get("standings") or [], []
    spots = board.get("playoff_spots")
    # no column when ESPN sends no odds, or when every team makes the playoffs
    odds = bool(spots) and any(r.get("chance") or r.get("status") for r in rows)
    record_x, for_x, against_x = (700, 860, 1040) if odds else (880, 1050, 1220)
    for start in range(0, len(rows), per_page):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        header(img, d, board, updated)
        d.rounded_rectangle((40, 116, 1240, 678), radius=8, fill=CARD, outline=RULE, width=2)
        d.text((60, 138), "STANDINGS", font=F_TAG, fill=RED, anchor="lm")
        for x, text in ((record_x, "W-L"), (for_x, "PTS FOR"), (against_x, "PTS AGAINST")):
            d.text((x, 138), text, font=F_TAG, fill=GREY, anchor="rm")
        if odds:
            d.text((1220, 138), "PLAYOFFS", font=F_TAG, fill=GREY, anchor="rm")
        d.line((42, 158, 1238, 158), fill=INK, width=2)
        for i, row in enumerate(rows[start:start + per_page]):
            y = 180 + i * 42
            mark_mine(d, board, row, (42, y - 20, 1238, y + 20))
            if i:
                last_in = start + i == spots  # the row above holds the last playoff spot
                d.line((60, y - 21, 1220, y - 21), fill=RED if last_in else RULE, width=3 if last_in else 1)
            d.text((80, y), str(start + i + 1), font=F_SUB, fill=GREY, anchor="mm")
            logo = team_logo(board, row, 34)
            img.paste(logo, (110 + (34 - logo.width) // 2, y - logo.height // 2), logo)
            name, f = fit_name(d, row["name"], 430 if odds else 560, 26)
            d.text((158, y), name, font=f, fill=INK, anchor="lm")
            record = "%d-%d" % (row["wins"], row["losses"]) + ("-%d" % row["ties"] if row["ties"] else "")
            d.text((record_x, y), record, font=F_SUB, fill=INK, anchor="rm")
            d.text((for_x, y), "%.1f" % row["pf"], font=F_SUB, fill=INK, anchor="rm")
            d.text((against_x, y), "%.1f" % row["pa"], font=F_SUB, fill=GREY, anchor="rm")
            if odds:
                _draw_outlook(d, 1220, y, row)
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
                mark_mine(d, board, side, (x + 2, y + 101, x + 588, y + 168) if row else (x + 2, y + 39, x + 588, y + 99),
                          (False, False, bool(row), bool(row)))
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


def _game_row(d, x, y, g):
    d.rounded_rectangle((x, y, x + 590, y + 52), radius=8, fill=CARD, outline=RULE, width=2)
    mid = y + 26
    status = g.get("status") or clock_text(time.localtime(g["kickoff"]))
    text, f = fit_name(d, status, 150, 24)
    d.text((x + 18, mid), text, font=f, fill=LIVE if g["state"] == "in" else GREY, anchor="lm")
    scored = g["state"] in ("in", "post") and not (g["away"]["score"] == g["home"]["score"] == "0" and g["state"] == "post")
    for side, at in (("away", 222), ("home", 368)):
        team, other = g[side], g["home" if side == "away" else "away"]
        lost = g["state"] == "post" and int(float(team["score"])) < int(float(other["score"]))
        ink = GREY if lost else INK  # a finished game greys out the loser
        d.text((x + at, mid), team["name"], font=F_NAME, fill=RED if team["red"] else ink, anchor="mm")
        if scored:
            d.text((x + at + (52 if side == "away" else -52), mid), team["score"], font=F_NAME, fill=ink, anchor="mm")
    d.text((x + 295, mid), "-" if scored else "at", font=F_TAG_R, fill=GREY, anchor="mm")
    if g["tv"]:
        d.rounded_rectangle((x + 456, y + 10, x + 576, y + 42), radius=6, fill=NAVY)
        tv, f = fit_name(d, g["tv"], 110, 19)
        d.text((x + 516, mid), tv, font=f, fill=WHITE, anchor="mm")


def game_day_pages(week, games, updated, logo=None, now=None):
    """The whole week's NFL games by day: final or live score, or the kickoff time, and the network."""
    today = time.localtime(now)[:3]
    board = {"name": "NFL Game Day", "week": week, "week_label": "Week %s" % week if week else "NFL", "league_logo": logo}
    pages, col, y, day = [], 2, 0, None
    for g in games:
        date = time.localtime(g["kickoff"])[:3]
        new_day = date != day
        if col > 1 or y + (24 if new_day else 0) + 52 > 684:
            col, y = (col + 1 if col < 1 else 0), 110
            if col == 0:
                img = Image.new("RGB", (W, H), BG)
                d = ImageDraw.Draw(img)
                header(img, d, board, updated)
                pages.append(img)
            new_day = True  # every column starts with its day
        x = 40 + col * 610
        if new_day:
            label = "TODAY" if date == today else time.strftime("%A", time.localtime(g["kickoff"])).upper()
            d.text((x + 4, y + 11), label, font=F_TAG, fill=RED, anchor="lm")
            y, day = y + 24, date
        _game_row(d, x, y, g)
        y += 57
    return pages
SILVER = (196, 200, 208)  # position badge: not played yet


def clock_text(t=None):
    """1:05 PM, for a time.struct_time or for now."""
    return (time.strftime("%I:%M %p", t) if t else time.strftime("%I:%M %p")).lstrip("0")


def kickoff_text(epoch):
    if not epoch:
        return ""
    t = time.localtime(epoch)
    return "%s %s" % (time.strftime("%a", t), clock_text(t))


def focus_page(board, sides, label, updated, games=None, show=True, shout=False):
    """One matchup with each starter's points for this week."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(img, d, board, updated)
    best = max(s["points"] for s in sides)
    for i, side in enumerate(sides):
        x = 40 + i * 610
        d.rounded_rectangle((x, 116, x + 590, 672), radius=8, fill=CARD, outline=RULE, width=2)
        mark_mine(d, board, side, (x + 2, 118, x + 588, 174), (True, True, False, False))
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
            state, kickoff, clock, _, red, tv = game_of(games, p.get("pro"))
            # the position badge shows game status: green playing, red finished, silver to come or bye
            badge = LIVE if state == "in" else DONE if state == "post" else SILVER if games else BG
            d.rounded_rectangle((x + 14, y - 13, x + 74, y + 13), radius=5, fill=badge)
            d.text((x + 44, y), p["slot"], font=F_TAG, fill=WHITE if badge in (LIVE, DONE) else INK, anchor="mm")
            under = (kickoff_text(kickoff) if state == "pre" else clock if state == "in"
                     else "BYE" if games and state is None else "")
            if tv and state in ("pre", "in"):
                under += "  |  " + tv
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
    pages, league = [], board
    for sides, label in matchups:
        board = consolation_board(league) if "CONSOLATION" in (label, sides[0].get("tier")) else league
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
