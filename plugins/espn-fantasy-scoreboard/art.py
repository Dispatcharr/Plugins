"""Stand-in pictures, drawn here, for leagues and teams without a usable logo."""
import colorsys
import hashlib
import math
from functools import lru_cache

from PIL import Image, ImageDraw

S = 400  # drawn large, then shrunk for smooth edges
YELLOW, LEATHER, WHITE, MASK = (250, 204, 21), (146, 72, 32), (245, 247, 250), (176, 186, 200)


def _shrink(img, size):
    return img.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=8)
def goalposts(size):
    """A football going through yellow goalposts."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for box in ((52, 20, 82, 275), (318, 20, 348, 275), (52, 247, 348, 277), (185, 262, 215, 392)):
        d.rounded_rectangle(box, radius=10, fill=YELLOW)
    ball = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    b = ImageDraw.Draw(ball)
    # a football is two arcs meeting in points
    top = [(95 + 2.1 * i, 200 - 66 * math.sin(math.pi * i / 100)) for i in range(101)]
    b.polygon(top + [(x, 400 - y) for x, y in reversed(top)], fill=LEATHER)
    b.line((150, 200, 250, 200), fill=WHITE, width=11)
    for x in (165, 188, 211, 234):
        b.line((x, 180, x, 220), fill=WHITE, width=10)
    ball = ball.rotate(28, center=(200, 200), resample=Image.BICUBIC)
    ball = ball.transform(ball.size, Image.AFFINE, (1, 0, 0, 0, 1, 72), resample=Image.BICUBIC)  # up, above the bar
    img.alpha_composite(ball)
    return _shrink(img, size)


@lru_cache(maxsize=256)
def helmet(key, size):
    """A side-view helmet whose colors and emblem are picked from the team, so they stay put."""
    h = hashlib.sha256(key.encode()).digest()
    league, _, team = key.partition(":")
    # step round the color wheel by team number so teams in one league look different
    hue = (hashlib.sha256(league.encode()).digest()[0] / 256 + int(team if team.isdigit() else h[0]) * 0.618) % 1

    def color(turn, light, sat):
        return tuple(int(c * 255) for c in colorsys.hls_to_rgb((hue + turn) % 1, light, sat))

    shell, accent = color(0, 0.47, 0.75), (WHITE, YELLOW, color(0.5, 0.62, 0.9))[h[1] % 3]
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((20, 30, 340, 350), fill=shell)
    d.arc((48, 34, 312, 320), 180, 320, fill=accent, width=26)  # stripe over the top
    d.pieslice((150, 140, 420, 400), 300, 80, fill=(0, 0, 0, 0))  # face opening
    d.polygon([(285, 195), (400, 195), (400, 400), (200, 400), (200, 300)], fill=(0, 0, 0, 0))
    d.ellipse((150, 215, 215, 280), fill=shell)  # jaw
    d.ellipse((168, 232, 196, 260), fill=(10, 18, 32))  # ear hole
    for line in (((258, 215), (384, 232)), ((236, 268), (384, 268)), ((372, 226), (372, 322)),
                 ((195, 275), (262, 332), (380, 320))):
        d.line(line, fill=MASK, width=22, joint="curve")

    cx, cy, r = 150, 150, 62

    def ring(points, radii):
        return [(cx + radii[i % len(radii)] * math.sin(2 * math.pi * i / points),
                 cy - radii[i % len(radii)] * math.cos(2 * math.pi * i / points)) for i in range(points)]

    emblem = (int(team) if team.isdigit() else h[2]) % 5
    if emblem == 0:
        d.polygon(ring(10, (r + 8, r * 0.45)), fill=accent)  # star
    elif emblem == 1:
        d.polygon([(168, 82), (105, 165), (145, 165), (122, 226), (200, 132), (157, 132), (190, 82)], fill=accent)
    elif emblem == 2:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=accent, width=20)
        d.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=accent)
    elif emblem == 3:
        d.polygon(ring(4, (r + 8, r - 12)), fill=accent)  # diamond
    else:
        for dx in (0, 46):
            d.line((95 + dx, 95, 150 + dx, 150, 95 + dx, 205), fill=accent, width=24, joint="curve")
    return _shrink(img, size)
