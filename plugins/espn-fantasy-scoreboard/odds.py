"""Chance of winning, estimated from the points so far and what is still projected."""
import json
import math
import os

SPREAD = 0.6  # how far a player's week typically lands from the projection, as a share of it
FLOOR = 4.0   # even a player projected for little can swing a few points


def chance(mine, theirs):
    """mine/theirs are (projected total, variance). Returns my chance of winning, 0-100."""
    margin, variance = mine[0] - theirs[0], mine[1] + theirs[1]
    if variance <= 0:  # nothing left to play
        return 100 if margin > 0 else 0 if margin < 0 else 50
    pct = 50 * (1 + math.erf(margin / math.sqrt(2 * variance)))
    return int(min(99, max(1, round(pct))))  # never certain while someone can still score


class History:
    """Each matchup's chances through the week, kept on disk so a restart keeps them."""

    def __init__(self, path):
        self.path = path
        try:
            with open(path) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}

    def add(self, key, when, pct):
        points = self.data.setdefault(key, [])
        if points and points[-1][1] == pct:
            return points
        points.append([int(when), pct])
        if len(points) > 1500:  # thin the older half
            del points[1:750:2]
        for old in [k for k, v in self.data.items() if when - v[-1][0] > 8 * 86400]:
            del self.data[old]
        with open(self.path + ".tmp", "w") as f:
            json.dump(self.data, f)
        os.replace(self.path + ".tmp", self.path)
        return points
