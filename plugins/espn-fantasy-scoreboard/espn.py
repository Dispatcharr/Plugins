"""Read-only calls to ESPN's undocumented fantasy API."""
import calendar
import json
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

FAN = "https://fan.api.espn.com/apis/v2/fans/%s?featureFlags=fantasy&displayEvents=true"
LEAGUE = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/%d/segments/0/leagues/%d"


NFL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"


AGENT = "Mozilla/5.0 (FantasyScoreboard)"


def _fetch(req):
    with urlopen(req, timeout=15) as r:
        return json.load(r)


def _events(url):
    """(week number, [(kickoff epoch or None, status, competition)]) from the public scoreboard. No cookies."""
    data = _fetch(Request(url, headers={"User-Agent": AGENT}))
    events = []
    for ev in data.get("events") or []:
        try:
            kickoff = calendar.timegm(time.strptime(ev["date"].replace("Z", ""), "%Y-%m-%dT%H:%M"))
        except (KeyError, ValueError):
            kickoff = None
        events += [(kickoff, ev.get("status") or {}, comp) for comp in ev.get("competitions") or []]
    return (data.get("week") or {}).get("number"), events


def _red_zone(comp):
    """The id of the team inside the 20 with the ball, or ""."""
    situation = comp.get("situation") or {}
    return str(situation.get("possession") or "") if situation.get("isRedZone") else ""


def tv_text(comp):
    """The network or two carrying a game, as ESPN lists them."""
    names = [n for b in comp.get("broadcasts") or [] for n in b.get("names") or []]
    return " / ".join(names[:2]) or comp.get("broadcast") or ""


def nfl_games(week=None):
    """{pro team id: (state, kickoff epoch, clock text, share of game left, in red zone, TV)}."""
    url = NFL + ("?seasontype=2&week=%d" % week if week and week <= 18 else "")
    games = {}
    for kickoff, status, comp in _events(url)[1]:
        state = (status.get("type") or {}).get("state")
        clock, left = game_clock(status) if state == "in" else ("", 0.0 if state == "post" else 1.0)
        tv, ball = tv_text(comp), _red_zone(comp)
        for c in comp.get("competitors") or []:
            team = str((c.get("team") or {}).get("id") or "")
            if team.isdigit():
                games[int(team)] = (state, kickoff, clock, left, state == "in" and team == ball, tv)
    return games


def nfl_schedule():
    """(week number, this week's games in kickoff order)."""
    week, events = _events(NFL)
    games = []
    for kickoff, status, comp in events:
        if kickoff is None:
            continue
        kind = status.get("type") or {}
        game = {"kickoff": kickoff, "state": kind.get("state"), "tv": tv_text(comp)}
        if game["state"] == "in":
            game["status"] = game_clock(status)[0]
        elif game["state"] == "post":
            game["status"] = kind.get("shortDetail") or "Final"
        elif kind.get("name") in ("STATUS_POSTPONED", "STATUS_CANCELED"):
            game["status"] = kind.get("shortDetail") or "Postponed"
        ball = _red_zone(comp)
        for c in comp.get("competitors") or []:
            team = c.get("team") or {}
            game["home" if c.get("homeAway") == "home" else "away"] = {
                "name": team.get("abbreviation") or "?", "score": str(c.get("score") or "0"),
                "red": game["state"] == "in" and str(team.get("id") or "") == ball}
        if "home" in game and "away" in game:
            games.append(game)
    games.sort(key=lambda g: g["kickoff"])
    return week, games


def game_clock(status):
    """("Q3 4:12", share of the game still to play) for a game in progress."""
    name = (status.get("type") or {}).get("name")
    period = int(status.get("period") or 0)
    seconds = float(status.get("clock") or 0)
    left = max(0.0, min(1.0, ((4 - period) * 900 + seconds) / 3600)) if 1 <= period <= 4 else 0.05
    quarter = "OT" if period > 4 else "Q%d" % period
    if name == "STATUS_HALFTIME":
        return "Halftime", left
    if name == "STATUS_END_PERIOD":
        return "End " + quarter, left
    return ("%s %s" % (quarter, status.get("displayClock") or "")).strip(), left


def season_now():
    t = time.localtime()
    return t.tm_year if t.tm_mon >= 8 else t.tm_year - 1


def clean_cookie(value):
    """A pasted cookie without quotes, spaces or line breaks, any of which would break the request header."""
    return "".join(str(value or "").split()).strip('"')


def clean_swid(swid):
    s = clean_cookie(swid).strip("{}")
    return "{%s}" % s if s else ""


def get_json(url, swid, s2):
    req = Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    # Unredirected, so the cookies never follow a redirect to another host.
    req.add_unredirected_header("Cookie", "SWID=%s; espn_s2=%s" % (clean_swid(swid), clean_cookie(s2)))
    return _fetch(req)


def find_leagues(swid, s2, season):
    """Fantasy football leagues where this account has a team, for one season."""
    data = get_json(FAN % quote(clean_swid(swid), safe=""), swid, s2)
    found = {}
    for pref in data.get("preferences") or []:
        entry = (pref.get("metaData") or {}).get("entry") or {}
        is_football = entry.get("abbrev") == "FFL" or entry.get("gameId") == 1
        if (pref.get("type") or {}).get("id") != 9 or not is_football or entry.get("seasonId") != season:
            continue
        for g in entry.get("groups") or []:
            if g.get("groupId"):
                found[int(g["groupId"])] = g.get("groupName") or "League %s" % g["groupId"]
    return found


SLOTS = {0: "QB", 2: "RB", 3: "RB/WR", 4: "WR", 5: "WR/TE", 6: "TE", 7: "OP", 16: "D/ST", 17: "K", 23: "FLEX"}
SLOT_ORDER = {s: i for i, s in enumerate((0, 7, 2, 3, 4, 5, 6, 23, 16, 17))}
BENCH, IR = 20, 21


def team_name(team):
    return team.get("name") or " ".join(x for x in (team.get("location"), team.get("nickname")) if x) or "Team %s" % team.get("id")


def league_info(swid, s2, season, league_id):
    """League name and its teams, for the settings page."""
    d = get_json((LEAGUE % (season, league_id)) + "?view=mSettings&view=mTeam", swid, s2)
    return {"name": (d.get("settings") or {}).get("name") or "League %d" % league_id,
            "teams": {str(t["id"]): team_name(t) for t in d.get("teams") or []}}


# ESPN stat ids: 4 passing, 25 rushing, 43 receiving, 63 fumble recovered, 101-104 returns, 93 blocked kick
PLAYER_TDS = (4, 25, 43, 63, 101, 102, 103, 104)


def touchdowns(player, slot):
    """How many touchdowns ESPN's actual (not projected) stats show for a player or defense."""
    total = 0.0
    for line in player.get("stats") or []:
        if line.get("statSourceId") != 0 or line.get("statSplitTypeId") != 1:
            continue
        stats = line.get("stats") or {}
        if slot == 16:  # D/ST: ESPN may give one total (105) or only the parts
            total += max(float(stats.get("105") or 0), sum(float(stats.get(str(i)) or 0) for i in (93, 101, 102, 103, 104)))
        else:
            total += sum(float(stats.get(str(i)) or 0) for i in PLAYER_TDS)
    return int(total)


def field_goals(player):
    """Made field goals: ESPN's total (83), or its distance groups (80, 77, 74) added up."""
    total = 0.0
    for line in player.get("stats") or []:
        if line.get("statSourceId") == 0 and line.get("statSplitTypeId") == 1:
            stats = line.get("stats") or {}
            total += max(float(stats.get("83") or 0), sum(float(stats.get(k) or 0) for k in ("80", "77", "74")))
    return int(total)


def projection(player):
    """ESPN's pregame projection for the week (statSourceId 1)."""
    lines = [line for line in player.get("stats") or []
             if line.get("statSourceId") == 1 and line.get("statSplitTypeId") == 1]
    if not lines:
        return 0.0
    return float(max(lines, key=lambda line: line.get("scoringPeriodId") or 0).get("appliedTotal") or 0)


def _players(side):
    """Starters in lineup order, plus the bench total, for this scoring week."""
    roster = side.get("rosterForCurrentScoringPeriod") or side.get("rosterForMatchupPeriod") or {}
    starters, bench = [], 0.0
    for entry in roster.get("entries") or []:
        pool = entry.get("playerPoolEntry") or {}
        slot, points = entry.get("lineupSlotId"), float(pool.get("appliedStatTotal") or 0)
        pro = (pool.get("player") or {}).get("proTeamId")
        if slot == BENCH:
            bench += points
        elif slot != IR:
            starters.append((SLOT_ORDER.get(slot, 99), SLOTS.get(slot, ""), (pool.get("player") or {}).get("fullName") or "?", points, pro, touchdowns(pool.get("player") or {}, slot),
                             field_goals(pool.get("player") or {}),
                             projection(pool.get("player") or {})))
    starters.sort(key=lambda p: p[0])
    return [{"slot": p[1], "name": p[2], "points": p[3], "pro": p[4], "tds": p[5], "fgs": p[6], "proj": p[7]} for p in starters], bench


def _side(side, teams):
    if not side:
        return None
    team = teams.get(side.get("teamId")) or {}
    points = side.get("totalPointsLive")
    if points is None:
        points = side.get("totalPoints") or 0
    players, bench = _players(side)
    return {"id": side.get("teamId"), "name": team_name(team) if team else "Team %s" % side.get("teamId"),
            "points": float(points), "players": players, "bench": bench,
            "logo": team.get("logo")}


def seed_order(size):
    """Seeds from top to bottom, with seed 2 at the very bottom: 1,8,4,5,3,6,2,7 for eight."""
    order = [1]
    while len(order) < size:
        n = len(order) * 2 + 1
        order = [s for seed in order for s in (seed, n - seed)]
    # flip the order of the games in the bottom half so the second seed's game is listed last
    half = len(order) // 2
    bottom = order[half:]
    return order[:half] + [s for i in range(len(bottom) - 2, -1, -2) for s in bottom[i:i + 2]]


def parse_bracket(d, teams, current):
    """Winners-bracket rounds, or None before the playoffs. Rounds not set yet come back empty."""
    winners = [m for m in d.get("schedule") or [] if m.get("playoffTierType") == "WINNERS_BRACKET"]
    if not winners or current < min(m.get("matchupPeriodId", 0) for m in winners):
        return None
    start = min(m.get("matchupPeriodId", 0) for m in winners)
    count = ((d.get("settings") or {}).get("scheduleSettings") or {}).get("playoffTeamCount")
    if not count:
        count = sum(bool(m.get(k)) for m in winners if m.get("matchupPeriodId") == start for k in ("home", "away"))
    total = max(1, (max(2, count) - 1).bit_length())
    # name rounds by counting back from the league's last week, so the final is always the Championship
    periods = ((d.get("settings") or {}).get("scheduleSettings") or {}).get("matchupPeriods") or {}
    final = max((int(k) for k in periods), default=0)
    if start <= final < start + 4:
        total = final - start + 1
    order = seed_order(2 ** total)

    def side(raw, m, key):
        out = _side(raw, teams)
        if out:
            out["seed"] = (teams.get(out["id"]) or {}).get("playoffSeed")
            out["won"] = m.get("winner") == key
            out["now"] = m.get("matchupPeriodId") == current
        return out

    def position(game):
        return min([order.index(s["seed"]) for s in game if s and s["seed"] in order] or [99])

    rounds = []
    for i in range(total):
        games = [[side(m.get("home"), m, "HOME"), side(m.get("away"), m, "AWAY")]
                 for m in winners if m.get("matchupPeriodId") == start + i]
        for game in games:
            if game[0] and game[0]["seed"] == 2:  # the second seed always takes the bottom line
                game.reverse()
        rounds.append(sorted(games, key=position))
    return rounds


def round_name(index, total):
    """A playoff round's name, counting back from the final. index starts at 0."""
    left = total - 1 - index
    return ("Championship", "Semifinals", "Quarterfinals")[left] if left < 3 else "Round %d" % (index + 1)


def week_label(d, current, rounds=None):
    """"Week 9" in the regular season, the round's name in the playoffs ("Playoff Week 2" if it cannot be told)."""
    starts = [m.get("matchupPeriodId", 0) for m in d.get("schedule") or []
              if m.get("playoffTierType") == "WINNERS_BRACKET"]
    if not starts or current < min(starts):
        return "Week %s" % current
    start = min(starts)
    if rounds and current - start < len(rounds):
        return round_name(current - start, len(rounds))
    # a playoff round can span two NFL weeks, so count NFL weeks where ESPN says which they are
    periods = ((d.get("settings") or {}).get("scheduleSettings") or {}).get("matchupPeriods") or {}
    first, now = periods.get(str(start)), periods.get(str(current))
    if first and now:
        week = max(min(d.get("scoringPeriodId") or max(now), max(now)), min(now))
        return "Playoff Week %d" % (week - min(first) + 1)
    return "Playoff Week %d" % (current - start + 1)


CLINCHED = ("PLAYOFFS", "DIVISION", "BYE", "PLAYOFFS_BYE", "DIVISION_BYE")
TOP_SEED = ("TOP_SEED", "TOP_SEED_BYE")


def playoff_outlook(team):
    """(chance of making the playoffs 0-1 or None, "top", "in", "out" or "") as ESPN works them out."""
    sim = team.get("currentSimulationResults") or {}
    try:
        chance = min(1.0, max(0.0, float(sim.get("playoffPct"))))
    except (TypeError, ValueError):
        chance = None
    flag = team.get("playoffClinchType") or sim.get("playoffClinchType")
    # a value ESPN adds later counts as nothing settled, never as clinched
    status = "top" if flag in TOP_SEED else "in" if flag in CLINCHED else "out" if flag == "ELIMINATED" else ""
    return chance, status


def playoff_spots(d):
    """How many teams make the playoffs, or None if ESPN does not say or every team does."""
    count = ((d.get("settings") or {}).get("scheduleSettings") or {}).get("playoffTeamCount")
    return count if count and count < len(d.get("teams") or []) else None


def parse_standings(d):
    """Teams in ESPN's seeding order, or by record and points scored when it gives no seed."""
    rows = []
    for t in d.get("teams") or []:
        r = (t.get("record") or {}).get("overall") or {}
        rows.append({"id": t.get("id"), "name": team_name(t), "logo": t.get("logo"), "seed": t.get("playoffSeed") or 0,
                     "wins": r.get("wins") or 0, "losses": r.get("losses") or 0, "ties": r.get("ties") or 0,
                     "pf": float(r.get("pointsFor") or 0), "pa": float(r.get("pointsAgainst") or 0)})
        rows[-1]["chance"], rows[-1]["status"] = playoff_outlook(t)
    rows.sort(key=lambda x: (x["seed"] or 999, -(x["wins"] + x["ties"] / 2.0), -x["pf"]))
    return rows


def parse_scoreboard(d, league_id):
    """Turn one league response into the current matchups."""
    teams = {t.get("id"): t for t in d.get("teams") or []}
    schedule = d.get("schedule") or []
    periods = [m.get("matchupPeriodId", 0) for m in schedule]
    current = (d.get("status") or {}).get("currentMatchupPeriod") or (max(periods) if periods else 0)
    if periods:
        current = min(current, max(periods))  # after the season ends, show the last week
    games, byes = [], []
    for m in schedule:
        if m.get("matchupPeriodId") != current:
            continue
        home, away = _side(m.get("home"), teams), _side(m.get("away"), teams)
        tier = m.get("playoffTierType") or "NONE"
        label = "" if tier == "NONE" else "PLAYOFFS" if tier == "WINNERS_BRACKET" else "CONSOLATION"
        if not (home and away):
            if home or away:
                byes.append(dict(home or away, tier=label))  # no opponent, but a focused team still gets a screen
            continue
        games.append({"home": home, "away": away, "label": label})
    games.sort(key=lambda g: {"PLAYOFFS": 0, "": 1, "CONSOLATION": 2}[g["label"]])
    bracket = parse_bracket(d, teams, current)
    return {"scoring_period": d.get("scoringPeriodId"), "id": league_id, "name": (d.get("settings") or {}).get("name") or "League %d" % league_id,
            "week": current, "games": games, "byes": byes,
            "week_label": week_label(d, current, bracket),
            "bracket": bracket,
            "standings": parse_standings(d), "playoff_spots": playoff_spots(d)}


def scoreboard(swid, s2, season, league_id):
    url = (LEAGUE % (season, league_id)) + "?view=mSettings&view=mTeam&view=mMatchupScore&view=mScoreboard&view=mBoxscore&view=mStandings"
    return parse_scoreboard(get_json(url, swid, s2), league_id)
