"""Program listings for the channel, as a small XMLTV file Dispatcharr imports like any other guide."""
import time
from xml.sax.saxutils import escape

GUIDE_ID = "fantasy-scoreboard"
GAME_SECONDS = int(3.5 * 3600)
FILLER_SECONDS = 4 * 3600  # length of a listing when nothing is being played
DAYS = 7


def _matchups(games):
    return ", ".join("%s at %s" % (g["away"]["name"], g["home"]["name"]) for g in games)


def _when(epoch):
    t = time.localtime(epoch)
    return "%s %d:%02d %s" % (time.strftime("%a", t), (t.tm_hour % 12) or 12, t.tm_min, "PM" if t.tm_hour >= 12 else "AM")


def windows(games):
    """[[start, end, games]] with overlapping games merged into one stretch of live football."""
    merged = []
    for g in sorted(games, key=lambda g: g["kickoff"]):
        start, end = g["kickoff"], g["kickoff"] + GAME_SECONDS
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
            merged[-1][2].append(g)
        else:
            merged.append([start, end, [g]])
    return merged


def listings(week, games, now):
    """[(start, end, title, description)] covering yesterday through the next week, with no gaps."""
    title = "Week %s Fantasy Scores" % week if week else "Fantasy Scores"
    live = windows([g for g in games if g.get("status") not in ("Postponed", "Canceled")])
    at = (int(now) // 86400 - 1) * 86400
    end = at + (DAYS + 2) * 86400
    out = []
    while at < end:
        current = next((w for w in live if w[0] <= at < w[1]), None)
        if current:
            out.append((at, current[1], "LIVE: " + title, "Games: " + _matchups(current[2])))
            at = current[1]
            continue
        upcoming = next((w for w in live if w[0] > at), None)
        stop = min((at // FILLER_SECONDS + 1) * FILLER_SECONDS, upcoming[0] if upcoming else end, end)
        note = "Your leagues' matchups and scores."
        if upcoming:
            note += " Next kickoff %s: %s." % (_when(upcoming[0]), _matchups(upcoming[2]))
        out.append((at, stop, title, note))
        at = stop
    return out


def xmltv(week, games, now, name):
    def stamp(epoch):
        return time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(epoch))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<tv>",
             '<channel id="%s"><display-name>%s</display-name></channel>' % (GUIDE_ID, escape(name))]
    for start, stop, title, note in listings(week, games, now):
        lines.append('<programme start="%s" stop="%s" channel="%s"><title>%s</title><desc>%s</desc>'
                     "<category>Sports</category></programme>"
                     % (stamp(start), stamp(stop), GUIDE_ID, escape(title), escape(note)))
    lines.append("</tv>\n")
    return "\n".join(lines)
