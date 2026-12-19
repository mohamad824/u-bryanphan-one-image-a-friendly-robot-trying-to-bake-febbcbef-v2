#!/usr/bin/env python3
"""A tiny flour-dusted kitchen robot proudly presents a lopsided sourdough.

The picture is painted procedurally with only the Python standard library:
signed-distance shapes are blended into an RGB buffer with analytic
anti-aliasing, then the buffer is encoded as a 1024x1024 PNG by hand.
"""

import math
import os
import random
import struct
import sys
import zlib

W = H = 1024
buf = bytearray(W * H * 3)

# Warm kitchen palette.  The teal robot and coral shoes are the cool/warm
# accents that keep the golden loaf readable against the cream wall.
INK = (74, 42, 32)
CREAM = (255, 243, 214)
PAPER = (255, 250, 235)
PEACH = (247, 178, 103)
TEAL = (31, 122, 128)
TEAL_DARK = (18, 82, 92)
TEAL_LIGHT = (92, 184, 183)
FACE = (24, 58, 66)
CORAL = (232, 93, 76)
CORAL_DARK = (190, 62, 52)
MUSTARD = (240, 178, 63)
WOOD = (154, 92, 52)
WOOD_DARK = (112, 62, 36)
WOOD_LIGHT = (196, 132, 76)
CRUST = (146, 74, 28)
CRUST_DARK = (105, 48, 20)
GOLD = (222, 143, 54)
GOLD_LIGHT = (246, 190, 96)
DOUGH = (250, 222, 165)
FLOUR = (255, 252, 244)
BLUSH = (244, 138, 122)
OVEN_GLOW = (255, 145, 48)


def clamp01(v):
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def blend(x, y, color, alpha):
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    buf[i] = int(buf[i] * inv + color[0] * alpha + 0.5)
    buf[i + 1] = int(buf[i + 1] * inv + color[1] * alpha + 0.5)
    buf[i + 2] = int(buf[i + 2] * inv + color[2] * alpha + 0.5)


def paint(bbox, distance, color, alpha=1.0):
    """Fill where a signed distance is negative, feathering the edge."""
    x0, y0, x1, y1 = bbox
    x0 = max(0, int(math.floor(x0)))
    y0 = max(0, int(math.floor(y0)))
    x1 = min(W - 1, int(math.ceil(x1)))
    y1 = min(H - 1, int(math.ceil(y1)))
    cr, cg, cb = color
    solid = alpha >= 1.0
    for y in range(y0, y1 + 1):
        row = y * W * 3
        for x in range(x0, x1 + 1):
            d = distance(x + 0.5, y + 0.5)
            if d >= 0.75:
                continue
            i = row + x * 3
            if solid and d <= -0.5:
                buf[i] = cr
                buf[i + 1] = cg
                buf[i + 2] = cb
            else:
                a = clamp01(0.5 - d) * alpha
                inv = 1.0 - a
                buf[i] = int(buf[i] * inv + cr * a + 0.5)
                buf[i + 1] = int(buf[i + 1] * inv + cg * a + 0.5)
                buf[i + 2] = int(buf[i + 2] * inv + cb * a + 0.5)


def fill_interval(y, xl, xr, color, alpha=1.0):
    """Fill one scanline interval, anti-aliasing only its two edge pixels."""
    if y < 0 or y >= H or xr <= xl:
        return
    cr, cg, cb = color
    row = y * W * 3
    if alpha >= 1.0:
        a = max(0, int(math.ceil(xl)))
        b = min(W - 1, int(math.floor(xr - 1.0)))
        if b >= a:
            buf[row + a * 3:row + (b + 1) * 3] = bytes(color) * (b - a + 1)
        for x in (int(math.floor(xl)), int(math.floor(xr))):
            if 0 <= x < W and not a <= x <= b:
                cov = min(1.0, x + 1.0 - xl, xr - x)
                if cov > 0.0:
                    blend(x, y, color, cov)
    else:
        a = max(0, int(math.floor(xl)))
        b = min(W - 1, int(math.floor(xr)))
        inv = 1.0 - alpha
        for x in range(a, b + 1):
            cov = min(1.0, x + 1.0 - xl, xr - x)
            if cov <= 0.0:
                continue
            i = row + x * 3
            if cov >= 1.0:
                buf[i] = int(buf[i] * inv + cr * alpha + 0.5)
                buf[i + 1] = int(buf[i + 1] * inv + cg * alpha + 0.5)
                buf[i + 2] = int(buf[i + 2] * inv + cb * alpha + 0.5)
            else:
                blend(x, y, color, cov * alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    # Scanline form: each row solves the rotated ellipse quadratic for its
    # x-interval, so even the huge loaf blobs cost one row at a time.
    cosr = math.cos(rot)
    sinr = math.sin(rot)
    qa = (cosr / rx) ** 2 + (sinr / ry) ** 2
    qb = 2.0 * cosr * sinr * (1.0 / rx ** 2 - 1.0 / ry ** 2)
    qc = (sinr / rx) ** 2 + (cosr / ry) ** 2
    reach = math.hypot(rx, ry) + 1
    y0 = max(0, int(math.floor(cy - reach)))
    y1 = min(H - 1, int(math.ceil(cy + reach)))
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        b = qb * dy
        disc = b * b - 4.0 * qa * (qc * dy * dy - 1.0)
        if disc < 0.0:
            continue
        root = math.sqrt(disc)
        fill_interval(y, cx + (-b - root) / (2.0 * qa),
                      cx + (-b + root) / (2.0 * qa), color, alpha)


def outlined_ellipse(cx, cy, rx, ry, color, line=8, alpha=1.0, rot=0.0):
    ellipse(cx, cy, rx + line, ry + line, INK, alpha, rot)
    ellipse(cx, cy, rx, ry, color, alpha, rot)


def rrect(cx, cy, hw, hh, radius, color, alpha=1.0, rot=0.0):
    if rot == 0.0:
        # Scanline form for the common axis-aligned case (window, body, head).
        y0 = max(0, int(math.floor(cy - hh)))
        y1 = min(H - 1, int(math.ceil(cy + hh)))
        for y in range(y0, y1 + 1):
            dy = abs(y + 0.5 - cy)
            if dy > hh:
                continue
            if dy <= hh - radius:
                half = hw
            else:
                half = (hw - radius) + math.sqrt(
                    max(0.0, radius * radius - (dy - (hh - radius)) ** 2))
            fill_interval(y, cx - half, cx + half, color, alpha)
        return
    reach = math.hypot(hw, hh) + 2
    cosr = math.cos(rot)
    sinr = math.sin(rot)

    def dist(x, y):
        dx = x - cx
        dy = y - cy
        u = abs(dx * cosr + dy * sinr) - (hw - radius)
        v = abs(-dx * sinr + dy * cosr) - (hh - radius)
        ox = max(u, 0.0)
        oy = max(v, 0.0)
        return math.hypot(ox, oy) + min(max(u, v), 0.0) - radius

    paint((cx - reach, cy - reach, cx + reach, cy + reach), dist, color, alpha)


def outlined_rrect(cx, cy, hw, hh, radius, color, line=8, alpha=1.0, rot=0.0):
    rrect(cx, cy, hw + line, hh + line, radius + line, INK, alpha, rot)
    rrect(cx, cy, hw, hh, radius, color, alpha, rot)


def capsule(x1, y1, x2, y2, width, color, alpha=1.0):
    r = width / 2.0
    dx = x2 - x1
    dy = y2 - y1
    length2 = dx * dx + dy * dy or 1.0

    def dist(x, y):
        t = clamp01(((x - x1) * dx + (y - y1) * dy) / length2)
        return math.hypot(x - (x1 + dx * t), y - (y1 + dy * t)) - r

    paint((min(x1, x2) - r - 2, min(y1, y2) - r - 2,
           max(x1, x2) + r + 2, max(y1, y2) + r + 2), dist, color, alpha)


def outlined_capsule(x1, y1, x2, y2, width, color, line=7, alpha=1.0):
    capsule(x1, y1, x2, y2, width + 2 * line, INK, alpha)
    capsule(x1, y1, x2, y2, width, color, alpha)


def polygon(points, color, alpha=1.0):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    edges = list(zip(points, points[1:] + points[:1]))
    if (max(xs) - min(xs)) * (max(ys) - min(ys)) > 50000:
        # Big flat shapes (the counter) fill scanline by scanline.
        for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys))) + 1):
            yc = y + 0.5
            hits = []
            for (ax, ay), (bx, by) in edges:
                if (ay > yc) != (by > yc):
                    hits.append((bx - ax) * (yc - ay) / (by - ay) + ax)
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                fill_interval(y, hits[i], hits[i + 1], color, alpha)
        return

    def dist(x, y):
        inside = False
        best = 1e18
        for (ax, ay), (bx, by) in edges:
            if (ay > y) != (by > y):
                if x < (bx - ax) * (y - ay) / (by - ay) + ax:
                    inside = not inside
            dx = bx - ax
            dy = by - ay
            t = clamp01(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0))
            best = min(best, math.hypot(x - (ax + dx * t), y - (ay + dy * t)))
        return -best if inside else best

    paint((min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2), dist, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=1.0, steps=26):
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        s = 1.0 - t
        point = (
            s ** 3 * p0[0] + 3 * s * s * t * p1[0] + 3 * s * t * t * p2[0] + t ** 3 * p3[0],
            s ** 3 * p0[1] + 3 * s * s * t * p1[1] + 3 * s * t * t * p2[1] + t ** 3 * p3[1],
        )
        capsule(prev[0], prev[1], point[0], point[1], width, color, alpha)
        prev = point


def arc(cx, cy, rx, ry, start, end, width, color, alpha=1.0, steps=34):
    prev = None
    for i in range(steps + 1):
        a = start + (end - start) * i / steps
        point = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev is not None:
            capsule(prev[0], prev[1], point[0], point[1], width, color, alpha)
        prev = point


def soft_shadow(cx, cy, rx, ry, strength=0.30):
    for i in range(8, 0, -1):
        t = i / 8.0
        ellipse(cx, cy, rx * (0.55 + 0.45 * t), ry * (0.55 + 0.45 * t),
                (92, 45, 28), strength / 8.0)


def flour_splotch(cx, cy, size, alpha=0.92, seed=1):
    rng = random.Random(seed)
    for _ in range(7):
        ellipse(cx + rng.uniform(-size, size) * 0.75,
                cy + rng.uniform(-size, size) * 0.42,
                size * rng.uniform(0.28, 0.62),
                size * rng.uniform(0.16, 0.34),
                FLOUR, alpha * rng.uniform(0.55, 1.0), rng.uniform(-0.5, 0.5))


def sparkle(cx, cy, size, color=MUSTARD, alpha=0.95):
    polygon([(cx, cy - size), (cx + size * 0.22, cy - size * 0.22),
             (cx + size, cy), (cx + size * 0.22, cy + size * 0.22),
             (cx, cy + size), (cx - size * 0.22, cy + size * 0.22),
             (cx - size, cy), (cx - size * 0.22, cy - size * 0.22)], color, alpha)


# ---------------------------------------------------------------- background

def paint_background():
    # Vertical warm gradient plus a soft halo behind the loaf and a gentle
    # vignette, all in one pass.
    top = (255, 231, 188)
    bottom = (244, 164, 96)
    dx2 = [(x - 512) ** 2 for x in range(W)]
    for y in range(H):
        t = y / (H - 1)
        br = top[0] + (bottom[0] - top[0]) * t
        bg = top[1] + (bottom[1] - top[1]) * t
        bb = top[2] + (bottom[2] - top[2]) * t
        halo_dy2 = (y - 390) ** 2
        edge_dy2 = (y - 512) ** 2
        row = y * W * 3
        for x in range(W):
            halo = 1.0 - (dx2[x] + halo_dy2) / 313600.0
            if halo < 0.0:
                halo = 0.0
            edge = (dx2[x] + edge_dy2) / 577600.0
            lift = halo * halo * 26.0
            if edge > 0.52:
                lift -= (edge - 0.52) * 40.0
            i = row + x * 3
            buf[i] = max(0, min(255, int(br + lift)))
            buf[i + 1] = max(0, min(255, int(bg + lift * 0.82)))
            buf[i + 2] = max(0, min(255, int(bb + lift * 0.55)))

    # A tall arched kitchen window frames the hero like a stage backdrop.
    ellipse(512, 330, 372, 330, WOOD_DARK)
    rrect(512, 560, 372, 330, 40, WOOD_DARK)
    ellipse(512, 330, 348, 306, (255, 240, 201))
    rrect(512, 560, 348, 306, 34, (255, 240, 201))
    ellipse(512, 330, 348, 306, (255, 214, 150), 0.35)
    # Window mullions, kept faint so they never fight the silhouette.
    capsule(512, 42, 512, 858, 10, WOOD, 0.34)
    capsule(176, 360, 848, 360, 10, WOOD, 0.26)
    capsule(196, 620, 828, 620, 8, WOOD, 0.18)
    # Morning sun and two sleepy hills through the glass.
    ellipse(742, 168, 62, 62, MUSTARD, 0.75)
    ellipse(742, 168, 88, 88, MUSTARD, 0.18)
    ellipse(300, 850, 330, 150, (238, 183, 116), 0.55)
    ellipse(740, 870, 360, 170, (232, 166, 102), 0.50)

    # Bunting in the top corners: celebration, but out of the loaf's way.
    for side in (-1, 1):
        x0 = 512 + side * 512
        x1 = 512 + side * 205
        bezier((x0, 18), (512 + side * 430, 92), (512 + side * 300, 92),
               (x1, 34), 5, INK, 0.65)
        colors = [CORAL, TEAL, MUSTARD, CORAL, TEAL]
        for k in range(5):
            t = 0.10 + k * 0.19
            cx = x0 + (x1 - x0) * t
            cy = 30 + 58 * math.sin(t * math.pi)
            polygon([(cx - 27, cy), (cx + 27, cy - 4), (cx + side * 3, cy + 52)],
                    colors[k], 0.95)


def paint_oven():
    """A small glowing oven at stage right: where the loaf just came from."""
    soft_shadow(902, 862, 112, 24, 0.34)
    # Chimney pipe with a curl of smoke: unmistakably an oven, not a fridge.
    outlined_capsule(946, 540, 946, 452, 34, (122, 90, 78), 7)
    ellipse(946, 446, 30, 14, INK)
    ellipse(946, 444, 23, 10, (74, 52, 46))
    bezier((946, 436), (922, 408), (962, 388), (940, 356), 10, FLOUR, 0.5)
    outlined_rrect(902, 682, 92, 176, 42, (96, 72, 66), 8)
    rrect(902, 682, 78, 162, 36, (122, 90, 78))
    # Arched firebox with a breathing orange glow.
    ellipse(902, 648, 58, 74, INK)
    rrect(902, 700, 58, 58, 18, INK)
    ellipse(902, 656, 48, 62, (74, 34, 22))
    rrect(902, 702, 48, 48, 14, (74, 34, 22))
    for r, a in ((46, 0.20), (36, 0.28), (26, 0.38)):
        ellipse(902, 690, r, r * 0.78, OVEN_GLOW, a)
    # Flames and a spare mini loaf silhouetted inside.
    for dx, hgt, col in ((-28, 44, CORAL), (-8, 62, OVEN_GLOW),
                         (14, 52, MUSTARD), (32, 36, CORAL)):
        polygon([(902 + dx - 13, 742), (902 + dx, 742 - hgt), (902 + dx + 13, 742)], col, 0.92)
    ellipse(902, 738, 42, 20, (70, 36, 20), 0.9)
    capsule(856, 724, 948, 724, 5, (205, 190, 175), 0.8)  # oven rack
    # Knobs, handle and little feet.
    capsule(838, 552, 966, 552, 13, INK)
    capsule(838, 552, 966, 552, 7, (205, 190, 175))
    for dx in (-46, 0, 46):
        ellipse(902 + dx, 522, 15, 15, INK)
        ellipse(902 + dx, 522, 10, 10, MUSTARD)
        capsule(902 + dx, 522, 902 + dx + 7, 516, 4, INK)
    for dx in (-58, 58):
        rrect(902 + dx, 866, 16, 14, 6, INK)


def paint_flour_sack():
    """Flour sack at stage left, already raided."""
    soft_shadow(142, 864, 104, 22, 0.32)
    polygon([(62, 858), (76, 716), (104, 682), (184, 682), (212, 716), (224, 858)], INK)
    polygon([(72, 852), (85, 720), (110, 692), (178, 692), (202, 720), (214, 852)],
            (238, 214, 175))
    ellipse(144, 700, 58, 24, INK)
    ellipse(144, 696, 52, 20, FLOUR)
    flour_splotch(144, 690, 34, 0.95, seed=11)
    # Rolled cuff and a wheat emblem on the belly.
    capsule(88, 730, 202, 730, 20, (214, 182, 132))
    capsule(88, 730, 202, 730, 6, (238, 214, 175), 0.8)
    ellipse(144, 796, 44, 44, CORAL, 0.92)
    ellipse(144, 796, 36, 36, CREAM)
    capsule(144, 828, 144, 766, 6, GOLD)
    for k in range(4):
        y = 778 + k * 13
        ellipse(130, y, 15, 7, GOLD, 1.0, -0.65)
        ellipse(158, y, 15, 7, GOLD, 1.0, 0.65)
    flour_splotch(112, 842, 30, 0.8, seed=12)
    flour_splotch(196, 856, 24, 0.75, seed=13)


def paint_counter():
    polygon([(0, 862), (1024, 862), (1024, 1024), (0, 1024)], WOOD)
    polygon([(0, 862), (1024, 862), (1024, 884), (0, 884)], WOOD_LIGHT)
    capsule(0, 862, 1024, 862, 7, INK, 0.75)
    for y in (922, 972):
        capsule(0, y, 1024, y, 5, WOOD_DARK, 0.55)
    rng = random.Random(23)
    for _ in range(26):
        y = rng.uniform(892, 1012)
        x = rng.uniform(20, 900)
        bezier((x, y), (x + 45, y - 4), (x + 95, y + 4), (x + 140, y),
               3, WOOD_DARK, 0.28, steps=18)
    # A dusting of flour where the work happened.
    flour_splotch(470, 884, 78, 0.30, seed=31)
    flour_splotch(250, 910, 44, 0.26, seed=32)
    flour_splotch(730, 902, 48, 0.24, seed=33)
    # Rolling pin resting at the right, still floury.
    outlined_capsule(688, 928, 884, 884, 34, (226, 184, 128), 6)
    outlined_capsule(652, 936, 696, 926, 16, CORAL, 5)
    outlined_capsule(880, 885, 924, 875, 16, CORAL, 5)
    flour_splotch(790, 902, 30, 0.42, seed=34)
    # Two eggs and a pat of butter waiting for tomorrow.
    outlined_ellipse(268, 930, 30, 38, PAPER, 6, rot=-0.25)
    outlined_ellipse(322, 938, 28, 35, (250, 232, 205), 6, rot=0.3)
    outlined_rrect(120, 948, 52, 26, 10, (250, 211, 92), 6, rot=-0.06)
    rrect(120, 938, 52, 12, 8, (255, 232, 150), 0.9, -0.06)


# ------------------------------------------------------------------- the loaf

def loaf_blob(grow, color, alpha=1.0):
    """The lopsided silhouette: tall proud dome, drooping right cheek."""
    ellipse(402, 188, 176 + grow, 152 + grow, color, alpha, -0.16)
    ellipse(548, 232, 252 + grow, 146 + grow, color, alpha, -0.05)
    ellipse(736, 296, 148 + grow, 112 + grow, color, alpha, 0.34)
    ellipse(610, 322, 238 + grow, 72 + grow, color, alpha, 0.03)
    ellipse(300, 288, 104 + grow, 94 + grow, color, alpha, 0.22)


def paint_loaf():
    # Wobble arcs: this tower of dough is barely balanced.
    arc(512, 238, 392, 218, math.pi * 1.08, math.pi * 1.38, 9, INK, 0.55)
    arc(512, 238, 428, 248, math.pi * 1.13, math.pi * 1.34, 8, INK, 0.38)
    arc(512, 238, 392, 218, -0.34, -0.05, 9, INK, 0.55)
    arc(512, 238, 428, 248, -0.29, -0.09, 8, INK, 0.38)

    loaf_blob(11, INK)
    loaf_blob(0, CRUST)
    # Golden body inset from the dark crust, lighter toward the crown.
    ellipse(410, 192, 158, 136, GOLD, 1.0, -0.16)
    ellipse(548, 234, 232, 128, GOLD, 1.0, -0.05)
    ellipse(728, 298, 130, 96, GOLD, 1.0, 0.34)
    ellipse(430, 160, 150, 96, GOLD_LIGHT, 0.85, -0.18)
    ellipse(590, 208, 190, 92, GOLD_LIGHT, 0.55, -0.06)
    # Toasted shading low on the belly and under the droop.
    ellipse(560, 338, 230, 48, CRUST, 0.55)
    ellipse(748, 354, 104, 48, CRUST_DARK, 0.45, 0.3)
    ellipse(330, 326, 84, 48, CRUST, 0.45, 0.2)

    # The famous ear: one flap of crust flops over like a beret.  Only its
    # top edge is outlined, so it grows out of the loaf instead of sitting
    # on it like a second, smaller loaf.
    ellipse(684, 124, 132, 42, GOLD_LIGHT, 1.0, -0.38)
    ellipse(660, 114, 88, 24, DOUGH, 0.9, -0.38)
    bezier((566, 162), (646, 96), (752, 76), (806, 104), 8, INK, 0.85)
    bezier((592, 168), (676, 122), (762, 108), (798, 128), 6, CRUST, 0.7)

    # Sourdough scoring: three slim cream slashes that wander as it leans.
    for pts, width in (
        (((322, 158), (410, 112), (500, 118), (556, 162)), 19),
        (((372, 242), (466, 204), (562, 210), (632, 254)), 17),
        (((656, 306), (726, 276), (792, 288), (830, 328)), 15),
    ):
        shadow = tuple((p[0], p[1] + 7) for p in pts)
        bezier(*shadow, width, CRUST_DARK, 0.7)
        bezier(*pts, width, DOUGH, 0.95)
        bezier(*pts, 5, PAPER, 0.7)

    # A faint spiral score on the tall dome, the baker's signature.
    for r in (52, 36, 21):
        arc(402, 208, r, r * 0.78, 0.4, 5.6, 6, DOUGH, 0.45)
    ellipse(402, 208, 8, 6, DOUGH, 0.55)

    # Blisters, flour dust and a drip of dough escaping at the seam.
    rng = random.Random(41)
    for _ in range(90):
        a = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.uniform(0, 1))
        x = 540 + math.cos(a) * rr * 300
        y = 242 + math.sin(a) * rr * 132
        ellipse(x, y, rng.uniform(3, 9), rng.uniform(2, 6),
                CRUST_DARK if rng.random() < 0.55 else GOLD_LIGHT,
                rng.uniform(0.25, 0.6), rng.uniform(0, 3))
    flour_splotch(356, 118, 58, 0.8, seed=42)
    flour_splotch(620, 150, 46, 0.65, seed=43)
    flour_splotch(782, 348, 40, 0.6, seed=44)
    ellipse(826, 392, 30, 46, INK, 1.0, 0.25)
    ellipse(826, 390, 22, 38, GOLD, 1.0, 0.25)
    ellipse(818, 376, 10, 18, GOLD_LIGHT, 0.9, 0.25)

    # Steam curls, still warm from the oven.
    for x, flip in ((286, 1), (512, -1), (742, 1)):
        bezier((x, 96), (x + 34 * flip, 62), (x - 30 * flip, 38),
               (x + 8 * flip, 12), 11, FLOUR, 0.55)
        bezier((x, 96), (x + 34 * flip, 62), (x - 30 * flip, 38),
               (x + 8 * flip, 12), 5, PAPER, 0.75)


def paint_tray():
    # The tray tilts with the loaf; the robot compensates heroically.
    soft_shadow(512, 442, 300, 26, 0.22)
    polygon([(196, 392), (828, 356), (856, 386), (230, 428)], INK)
    polygon([(212, 394), (820, 360), (838, 380), (238, 416)], (176, 196, 198))
    polygon([(212, 394), (820, 360), (826, 370), (226, 406)], (226, 238, 238))
    ellipse(212, 402, 26, 13, INK, 1.0, -0.1)
    ellipse(838, 372, 26, 13, INK, 1.0, -0.1)
    flour_splotch(330, 398, 40, 0.7, seed=51)
    flour_splotch(700, 372, 36, 0.65, seed=52)


# ------------------------------------------------------------------ the robot

def paint_robot():
    cx = 470

    # Stool first: tiny robot, tall ambitions.
    soft_shadow(cx, 880, 190, 26, 0.36)
    for dx, tilt in ((-92, -14), (92, 14)):
        outlined_capsule(cx + dx, 812, cx + dx + tilt, 876, 26, WOOD_DARK, 6)
    outlined_capsule(cx - 96, 848, cx + 96, 848, 16, WOOD, 5)
    outlined_ellipse(cx, 806, 148, 30, WOOD_LIGHT, 8)
    ellipse(cx, 798, 128, 20, (222, 168, 104))
    flour_splotch(cx - 70, 800, 36, 0.6, seed=61)

    # Legs braced, one toe pointed like a dancer taking a bow.
    outlined_capsule(cx - 52, 724, cx - 74, 788, 40, TEAL_DARK, 7)
    outlined_capsule(cx + 54, 724, cx + 96, 782, 40, TEAL_DARK, 7)
    outlined_ellipse(cx - 86, 796, 52, 24, CORAL, 8, rot=-0.08)
    ellipse(cx - 104, 788, 30, 12, (246, 138, 118), 0.9, -0.08)
    outlined_ellipse(cx + 122, 788, 52, 24, CORAL, 8, rot=0.28)
    ellipse(cx + 106, 778, 30, 12, (246, 138, 118), 0.9, 0.28)
    capsule(cx - 128, 806, cx - 44, 810, 10, CORAL_DARK)
    capsule(cx + 84, 806, cx + 164, 780, 10, CORAL_DARK)

    # Long stretchy arms reaching the tilting tray, elbows locked.
    outlined_capsule(cx - 96, 648, 330, 520, 46, TEAL, 8)
    outlined_capsule(330, 520, 252, 414, 42, TEAL, 8)
    outlined_capsule(cx + 96, 648, 646, 506, 46, TEAL, 8)
    outlined_capsule(646, 506, 766, 392, 42, TEAL, 8)
    for x, y in ((330, 520), (646, 506)):
        ellipse(x, y, 30, 30, INK)
        ellipse(x, y, 22, 22, MUSTARD)
        ellipse(x - 6, y - 7, 8, 8, (255, 224, 150))
    # Shoulder bolts.
    for x in (cx - 104, cx + 104):
        ellipse(x, 646, 34, 34, INK)
        ellipse(x, 646, 26, 26, TEAL_LIGHT)
        ellipse(x - 7, 638, 9, 9, PAPER, 0.9)

    # Body: a rounded teal drum leaning back under the load.
    outlined_rrect(cx, 672, 118, 104, 58, TEAL, 9)
    ellipse(cx - 58, 624, 62, 76, TEAL_LIGHT, 0.55, 0.25)
    ellipse(cx + 76, 716, 52, 72, TEAL_DARK, 0.5, 0.2)
    # Apron with straps, a pocket, and one proud flour handprint.
    polygon([(cx - 82, 622), (cx + 82, 622), (cx + 96, 764), (cx - 96, 764)], INK)
    polygon([(cx - 74, 628), (cx + 74, 628), (cx + 87, 756), (cx - 87, 756)], PAPER)
    capsule(cx - 62, 628, cx - 30, 578, 15, CORAL)
    capsule(cx + 62, 628, cx + 30, 578, 15, CORAL)
    capsule(cx - 76, 646, cx + 76, 646, 7, (238, 214, 175))
    outlined_rrect(cx + 38, 716, 34, 28, 10, (250, 232, 205), 5)
    capsule(cx + 40, 706, cx + 58, 692, 11, WOOD)  # spoon handle peeking out
    ellipse(cx + 63, 681, 14, 19, INK, 1.0, 0.4)
    ellipse(cx + 63, 680, 10, 15, WOOD_LIGHT, 1.0, 0.4)
    # Heart stitched on the apron bib.
    ellipse(cx - 16, 676, 17, 15, CORAL, 1.0, -0.4)
    ellipse(cx + 16, 676, 17, 15, CORAL, 1.0, 0.4)
    polygon([(cx - 30, 682), (cx + 30, 682), (cx, 716)], CORAL)
    # Flour handprint: palm plus four fingers, evidence of hard work.
    ellipse(cx - 46, 724, 17, 20, FLOUR, 0.95, 0.2)
    for dx, dy in ((-20, -24), (-7, -30), (7, -29), (19, -21)):
        capsule(cx - 46 + dx * 0.4, 716, cx - 46 + dx, 724 + dy, 10, FLOUR, 0.95)
    flour_splotch(cx + 58, 756, 30, 0.85, seed=62)
    flour_splotch(cx - 84, 650, 26, 0.8, seed=63)
    # Belly gauge: pride at maximum.
    ellipse(cx, 598, 30, 30, INK)
    ellipse(cx, 598, 23, 23, CREAM)
    arc(cx, 598, 16, 16, math.pi * 0.95, math.pi * 2.05, 5, TEAL, 0.9)
    capsule(cx, 598, cx + 14, 586, 5, CORAL)
    ellipse(cx, 598, 5, 5, INK)

    # Neck ring.
    outlined_rrect(cx, 566, 46, 20, 12, MUSTARD, 7)

    # Head: big enamel dome, face screen glowing with effort and joy.
    outlined_rrect(cx, 472, 148, 118, 74, (250, 238, 218), 10)
    ellipse(cx - 82, 404, 74, 48, PAPER, 0.85, -0.35)
    ellipse(cx + 104, 532, 48, 62, (238, 204, 164), 0.65, 0.25)
    outlined_rrect(cx, 482, 108, 84, 54, FACE, 7)
    ellipse(cx - 58, 424, 72, 34, TEAL_LIGHT, 0.28, -0.3)
    # Ear dials, one dusted white.
    for x, col in ((cx - 156, CORAL), (cx + 156, MUSTARD)):
        ellipse(x, 486, 34, 42, INK)
        ellipse(x, 486, 26, 34, col)
        ellipse(x, 486, 12, 16, INK)
        ellipse(x - 4, 480, 5, 6, PAPER, 0.9)
    flour_splotch(cx - 156, 462, 24, 0.9, seed=64)

    # Eyes looking up at the loaf: huge, glossy, utterly earnest.
    for ex in (cx - 52, cx + 52):
        ellipse(ex, 462, 37, 46, PAPER)
        ellipse(ex + 4, 448, 24, 32, (32, 38, 46))
        ellipse(ex + 10, 436, 10, 13, PAPER)
        ellipse(ex - 4, 458, 5, 7, PAPER, 0.95)
        arc(ex, 462, 38, 47, math.pi * 1.12, math.pi * 1.88, 8, INK, 0.9)
    # Raised brows and a tiny determined nose light.
    arc(cx - 54, 408, 34, 18, math.pi * 1.15, math.pi * 1.85, 9, INK)
    arc(cx + 54, 408, 34, 18, math.pi * 1.15, math.pi * 1.85, 9, INK)
    ellipse(cx, 492, 9, 9, MUSTARD)
    ellipse(cx - 3, 489, 3, 3, PAPER)
    # Open proud grin with one buck tooth.
    ellipse(cx, 528, 46, 34, INK)
    ellipse(cx, 532, 38, 27, (128, 44, 42))
    ellipse(cx, 546, 26, 13, (238, 120, 110))
    rrect(cx - 11, 512, 12, 13, 4, PAPER)
    capsule(cx - 11, 500, cx - 11, 524, 4, INK, 0.55)
    # Rosy cheeks, one smeared with flour.
    ellipse(cx - 92, 522, 27, 17, BLUSH, 0.85, -0.2)
    ellipse(cx + 92, 522, 27, 17, BLUSH, 0.85, 0.2)
    flour_splotch(cx + 96, 514, 26, 0.9, seed=65)
    flour_splotch(cx - 108, 428, 30, 0.85, seed=66)
    flour_splotch(cx + 118, 416, 24, 0.8, seed=67)

    # Oven mitts gripping the tray ends, fingers curled over the rim.
    for mx, my, flip in ((252, 404, -1), (766, 382, 1)):
        ellipse(mx, my, 46, 40, INK, 1.0, 0.3 * flip)
        ellipse(mx, my, 38, 32, CORAL, 1.0, 0.3 * flip)
        ellipse(mx - 12 * flip, my - 14, 20, 14, (246, 138, 118), 0.9, 0.3 * flip)
        for k in range(3):
            fx = mx + flip * (18 + k * 4)
            fy = my - 26 + k * 17
            capsule(fx, fy + 16, fx + flip * 22, fy, 17, INK)
            capsule(fx, fy + 16, fx + flip * 22, fy, 11, CORAL)
        capsule(mx - 30 * flip, my + 26, mx + 26 * flip, my + 34, 14, PAPER)
        flour_splotch(mx, my - 8, 24, 0.85, seed=70 + (1 if flip > 0 else 0))


def paint_hat():
    """Chef hat knocked askew by the tray, drawn over the loaf's lower left
    so the baker cue survives the loaf towering above the robot."""
    hat_x, hat_y = 302, 404
    puffs = ((-52, 8, 46), (-6, -32, 56), (44, -6, 44), (4, 16, 50))
    for dx, dy, r in puffs:
        ellipse(hat_x + dx, hat_y + dy, r + 8, r * 0.82 + 8, INK, 1.0, -0.22)
    for dx, dy, r in puffs:
        ellipse(hat_x + dx, hat_y + dy, r, r * 0.82, PAPER, 1.0, -0.22)
    ellipse(hat_x - 22, hat_y - 32, 38, 23, FLOUR, 0.95, -0.3)
    ellipse(hat_x + 34, hat_y + 14, 32, 20, (238, 220, 196), 0.9, -0.2)
    outlined_rrect(hat_x + 8, hat_y + 52, 72, 22, 13, PAPER, 7, rot=-0.16)
    capsule(hat_x - 52, hat_y + 44, hat_x + 66, hat_y + 28, 6, (232, 206, 176))
    flour_splotch(hat_x - 40, hat_y - 10, 27, 0.9, seed=68)


# --------------------------------------------------------------- speech bubble

GLYPHS = {
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
}


def paint_speech():
    # A small triumphant "TA-DA!" — the whole comic idea in two syllables.
    polygon([(206, 158), (272, 222), (176, 188)], INK)
    polygon([(202, 152), (258, 210), (174, 182)], PAPER)
    outlined_rrect(142, 104, 128, 52, 42, PAPER, 8, rot=-0.04)
    word = "TA-DA!"
    cell = 6.5
    width = len(word) * 6 * cell - cell
    x = 142 - width / 2
    y = 104 - 3.5 * cell
    for ch in word:
        glyph = GLYPHS[ch]
        for row, line in enumerate(glyph):
            for col, mark in enumerate(line):
                if mark == "#":
                    rrect(x + col * cell + cell / 2, y + row * cell + cell / 2,
                          cell * 0.46, cell * 0.46, 3, CORAL_DARK)
        x += 6 * cell


def paint_air():
    # Flour motes and celebration sparkles drifting in the warm light.
    rng = random.Random(83)
    for _ in range(70):
        x = rng.uniform(40, 984)
        y = rng.uniform(60, 840)
        ellipse(x, y, rng.uniform(2, 5), rng.uniform(2, 5), FLOUR,
                rng.uniform(0.25, 0.7))
    for x, y, s in ((150, 300, 26), (884, 250, 30), (820, 452, 20),
                    (196, 520, 20), (640, 84, 22), (330, 640, 16)):
        sparkle(x, y, s, MUSTARD, 0.95)
        sparkle(x, y, s * 0.45, PAPER, 0.95)
    # A puff of flour escaping where the tray meets the hat.
    flour_splotch(300, 360, 44, 0.75, seed=84)
    flour_splotch(730, 420, 38, 0.6, seed=85)


# --------------------------------------------------------------------- output

def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    paint_background()
    paint_oven()
    paint_flour_sack()
    paint_counter()
    paint_robot()      # arms and mitts first; tray and loaf settle over them
    paint_tray()
    paint_loaf()
    paint_hat()
    paint_speech()
    paint_air()
    # Re-grip: fingers over the tray rim read better drawn last.
    for mx, my, flip in ((252, 404, -1), (766, 382, 1)):
        for k in range(3):
            fx = mx + flip * (18 + k * 4)
            fy = my - 26 + k * 17
            capsule(fx, fy + 16, fx + flip * 22, fy, 17, INK)
            capsule(fx, fy + 16, fx + flip * 22, fy, 11, CORAL)
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    write_png(out)


if __name__ == "__main__":
    main()
