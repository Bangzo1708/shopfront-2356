#!/usr/bin/env python3
"""CAT LOAF BAKERY - a shopfront that is itself a giant cat-shaped loaf.

Pure standard library: the PNG is written by hand with struct + zlib,
and every shape is rasterised into a plain RGB byte buffer.
Canvas is exactly 600x800 (portrait).
"""

import math
import os
import struct
import zlib

W, H = 600, 800

# ---------------------------------------------------------------- palette
INK = (58, 32, 24)          # warm dark brown outline
CREAM = (255, 243, 214)
PAPER = (255, 250, 235)
LOAF = (244, 164, 76)       # baked orange crust
LOAF_LIGHT = (255, 196, 110)
LOAF_DARK = (214, 122, 48)
TABBY = (196, 102, 40)
PINK = (244, 130, 150)
PINK_SOFT = (255, 183, 197)
TEAL = (18, 105, 110)
TEAL_DARK = (12, 74, 84)
TEAL_LIGHT = (46, 148, 150)
RED = (214, 64, 64)
RED_DARK = (168, 42, 52)
GOLD = (255, 205, 84)
WARM_GLASS = (255, 222, 150)
WARM_GLASS_2 = (255, 190, 105)
BREAD = (222, 150, 72)
BREAD_DARK = (176, 104, 44)
GREEN = (74, 150, 82)
GREEN_DARK = (46, 112, 62)
PAVE = (112, 104, 118)
PAVE_LIGHT = (140, 132, 146)
PAVE_DARK = (84, 78, 94)

buf = bytearray(W * H * 3)


# ---------------------------------------------------------------- raster
def px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = color


def blend_px(x, y, color, alpha):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = int(buf[i] * (1 - alpha) + color[0] * alpha)
        buf[i + 1] = int(buf[i + 1] * (1 - alpha) + color[1] * alpha)
        buf[i + 2] = int(buf[i + 2] * (1 - alpha) + color[2] * alpha)


def rect(x0, y0, x1, y1, color):
    x0, x1 = max(0, x0), min(W - 1, x1)
    y0, y1 = max(0, y0), min(H - 1, y1)
    row = bytes(color) * (x1 - x0 + 1)
    for y in range(y0, y1 + 1):
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row


def lerp(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))


def v_gradient(x0, y0, x1, y1, top, bottom):
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        rect(x0, y, x1, y, lerp(top, bottom, (y - y0) / span))


def ellipse(cx, cy, rx, ry, color):
    for y in range(cy - ry, cy + ry + 1):
        if ry == 0:
            continue
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        rect(cx - dx, y, cx + dx, y, color)


def ellipse_blend(cx, cy, rx, ry, color, alpha):
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        for x in range(cx - dx, cx + dx + 1):
            blend_px(x, y, color, alpha)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def ring(cx, cy, r, thick, color):
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            d = math.hypot(x - cx, y - cy)
            if r - thick <= d <= r:
                px(x, y, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for y in range(min(ys), max(ys) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if y1 == y2:
                continue
            if min(y1, y2) <= y < max(y1, y2):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(int(math.ceil(nodes[i])), y, int(nodes[i + 1]), y, color)


def line(x0, y0, x1, y1, thick, color):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    r = thick // 2
    for s in range(steps + 1):
        x = int(x0 + (x1 - x0) * s / steps)
        y = int(y0 + (y1 - y0) * s / steps)
        ellipse(x, y, r, r, color)


def curve(points, thick, color):
    """Smooth Catmull-Rom-ish stroke through control points."""
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(41):
            t = s / 40
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            ellipse(int(x), int(y), thick // 2, thick // 2, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    ellipse(x0 + r, y0 + r, r, r, color)
    ellipse(x1 - r, y0 + r, r, r, color)
    ellipse(x0 + r, y1 - r, r, r, color)
    ellipse(x1 - r, y1 - r, r, r, color)


def rounded_top(x0, y0, x1, y1, r, color):
    """Rectangle with a domed top (the loaf silhouette)."""
    rect(x0, y0 + r, x1, y1, color)
    rect(x0 + r, y0, x1 - r, y0 + r, color)
    ellipse(x0 + r, y0 + r, r, r, color)
    ellipse(x1 - r, y0 + r, r, r, color)


def heart(cx, cy, size, color):
    circle(cx - size // 2, cy - size // 4, size // 2, color)
    circle(cx + size // 2, cy - size // 4, size // 2, color)
    polygon([(cx - size, cy - size // 8), (cx + size, cy - size // 8),
             (cx, cy + size)], color)


# ---------------------------------------------------------------- bitmap font
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00000"] * 7,
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(s, cx, y, scale, color, bold=True):
    x = cx - text_width(s, scale) // 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, y + gy * scale,
                         x + gx * scale + scale - 1 + (1 if bold else 0),
                         y + gy * scale + scale - 1, color)
        x += 6 * scale


# ---------------------------------------------------------------- scene pieces
def sky():
    stops = [(24, 28, 74), (74, 52, 112), (196, 84, 104), (255, 150, 96)]
    for y in range(0, 700):
        t = y / 699 * (len(stops) - 1)
        i = min(int(t), len(stops) - 2)
        rect(0, y, W - 1, y, lerp(stops[i], stops[i + 1], t - i))
    # deterministic stars
    seed = 1234567
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % W
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 300
        r = 1 + (seed >> 7) % 2
        if y < 260:
            circle(x, y, r, (255, 240, 200))
    # crescent moon, top left
    circle(66, 70, 30, (255, 236, 180))
    circle(84, 58, 26, (38, 36, 88))


def distant_roofs():
    dark = (52, 42, 84)
    polygon([(0, 700), (0, 560), (34, 520), (70, 560), (70, 700)], dark)
    polygon([(530, 700), (530, 545), (565, 505), (600, 545), (600, 700)], dark)
    for x, y in [(22, 600), (44, 635), (548, 590), (572, 628)]:
        rect(x, y, x + 11, y + 15, GOLD)


def pavement():
    rect(0, 692, W - 1, H - 1, PAVE)
    rect(0, 692, W - 1, 700, PAVE_LIGHT)
    rect(0, 700, W - 1, 706, PAVE_DARK)
    # slab joints fanning out for a hint of perspective
    for i, x in enumerate(range(-60, 700, 95)):
        line(300 + (x - 300) // 2, 706, x, 799, 3, PAVE_DARK)
    line(0, 742, 599, 742, 3, PAVE_DARK)
    line(0, 776, 599, 776, 3, PAVE_DARK)
    # warm pool of light spilling from the shop
    ellipse_blend(300, 736, 215, 34, (255, 190, 110), 0.30)
    ellipse_blend(300, 712, 150, 20, (255, 210, 140), 0.35)


def tail_and_steam():
    # the cat's tail curls up the right side like a chimney; drawn after
    # the body so it reads as a tail hugging the building, not a sliver
    path = [(516, 652), (562, 566), (556, 476), (522, 420), (538, 356)]
    curve(path, 38, INK)
    curve(path, 27, LOAF)
    for cx, cy in [(556, 522), (544, 450), (528, 394)]:
        line(cx - 12, cy + 6, cx + 12, cy - 6, 8, TABBY)
    circle(538, 350, 16, LOAF_LIGHT)
    # heart-shaped steam from the tail tip
    heart(538, 304, 16, (255, 214, 224))
    heart(508, 256, 12, (255, 196, 212))
    heart(542, 214, 9, (255, 224, 232))


def loaf_building():
    # ears first (behind the dome)
    for flip in (0, 1):
        if flip == 0:
            outer = [(108, 238), (128, 108), (228, 196)]
            inner = [(134, 212), (146, 142), (200, 192)]
        else:
            outer = [(492, 238), (472, 108), (372, 196)]
            inner = [(466, 212), (454, 142), (400, 192)]
        polygon(outer, INK)
        cx = sum(p[0] for p in outer) // 3
        cy = sum(p[1] for p in outer) // 3
        shrunk = [(cx + (x - cx) * 88 // 100, cy + (y - cy) * 88 // 100)
                  for x, y in outer]
        polygon(shrunk, LOAF)
        polygon(inner, PINK_SOFT)
    # body: dark outline shell, then crust, then a soft top highlight
    rounded_top(64, 168, 536, 696, 120, INK)
    rounded_top(74, 178, 526, 696, 112, LOAF)
    ellipse_blend(300, 250, 190, 62, LOAF_LIGHT, 0.55)
    ellipse_blend(300, 660, 220, 44, LOAF_DARK, 0.35)
    # tabby stripes on the forehead and flanks
    for x in (238, 300, 362):
        curve([(x, 196), (x - 4, 226), (x, 252)], 13, TABBY)
    for y in (470, 540, 610):
        curve([(82, y), (104, y + 10), (122, y + 26)], 11, TABBY)
        curve([(518, y), (496, y + 10), (478, y + 26)], 11, TABBY)
    # scored slashes like a real loaf, low on each side
    for cx, cy in [(150, 650), (450, 650)]:
        line(cx - 26, cy + 8, cx + 26, cy - 10, 9, CREAM)


def sign_board():
    # hanging teal board with a cream rim, paw prints at both ends
    rounded_rect(86, 258, 514, 332, 26, INK)
    rounded_rect(94, 266, 506, 324, 20, TEAL_DARK)
    rounded_rect(102, 274, 498, 316, 15, TEAL)
    draw_text("CAT LOAF BAKERY", 300, 282, 4, CREAM)
    # small paw prints tucked clear of the lettering at both ends
    for cx in (116, 484):
        ellipse(cx, 302, 7, 6, GOLD)
        for dx, dy in [(-8, -7), (-3, -10), (3, -10), (8, -7)]:
            circle(cx + dx, 302 + dy, 3, GOLD)


def cat_face():
    # happy closed eyes
    for cx in (205, 395):
        curve([(cx - 34, 382), (cx - 16, 364), (cx + 2, 362),
               (cx + 20, 366), (cx + 34, 382)], 11, INK)
    # cream muzzle, pink nose, little w mouth
    ellipse(300, 398, 62, 36, CREAM)
    polygon([(284, 384), (316, 384), (300, 402)], PINK)
    curve([(300, 402), (292, 414), (278, 414), (270, 404)], 6, INK)
    curve([(300, 402), (308, 414), (322, 414), (330, 404)], 6, INK)
    # blush cheeks
    ellipse_blend(152, 404, 30, 17, PINK, 0.65)
    ellipse_blend(448, 404, 30, 17, PINK, 0.65)
    # whiskers
    for side in (-1, 1):
        for dy, tilt in [(-12, -16), (2, 0), (16, 16)]:
            line(300 + side * 66, 396 + dy,
                 300 + side * 148, 396 + dy + tilt, 5, PAPER)


def awning():
    x0, x1, y0, y1 = 104, 496, 438, 486
    stripe = (x1 - x0) // 8
    for i in range(8):
        color = RED if i % 2 == 0 else CREAM
        polygon([(x0 + i * stripe, y0), (x0 + (i + 1) * stripe, y0),
                 (x0 + (i + 1) * stripe + 6, y1),
                 (x0 + i * stripe - 6, y1)], color)
        ellipse(x0 + i * stripe + stripe // 2, y1, stripe // 2 + 4, 13, color)
    rect(x0 - 4, y0 - 8, x1 + 4, y0 + 2, INK)
    # string of warm bulbs under the awning lip
    for i in range(9):
        cx = 128 + i * 43
        line(cx, 492, cx, 502, 3, INK)
        circle(cx, 509, 7, GOLD)
        circle(cx - 2, 506, 2, PAPER)


def croissant(cx, cy, s):
    ellipse(cx, cy, 25 * s // 10, 16 * s // 10, BREAD_DARK)
    ellipse(cx, cy, 22 * s // 10, 13 * s // 10, BREAD)
    ellipse(cx - 20 * s // 10, cy + 4 * s // 10, 9 * s // 10, 8 * s // 10, BREAD_DARK)
    ellipse(cx + 20 * s // 10, cy + 4 * s // 10, 9 * s // 10, 8 * s // 10, BREAD_DARK)
    ellipse(cx, cy - 4 * s // 10, 12 * s // 10, 8 * s // 10, LOAF_LIGHT)
    line(cx - 8 * s // 10, cy - 9 * s // 10, cx - 6 * s // 10, cy + 6 * s // 10, 3, BREAD_DARK)
    line(cx + 8 * s // 10, cy - 9 * s // 10, cx + 6 * s // 10, cy + 6 * s // 10, 3, BREAD_DARK)


def loaf_mini(cx, cy, s):
    rounded_top(cx - 27 * s // 10, cy - 19 * s // 10,
                cx + 27 * s // 10, cy + 14 * s // 10, 16 * s // 10, BREAD_DARK)
    rounded_top(cx - 24 * s // 10, cy - 16 * s // 10,
                cx + 24 * s // 10, cy + 12 * s // 10, 14 * s // 10, BREAD)
    for dx in (-12, 0, 12):
        line(cx + dx * s // 10 - 5, cy - 8 * s // 10,
             cx + dx * s // 10 + 5, cy - 14 * s // 10, 3, CREAM)


def cupcake(cx, cy, s, frosting):
    polygon([(cx - 14 * s // 10, cy), (cx + 14 * s // 10, cy),
             (cx + 10 * s // 10, cy + 18 * s // 10),
             (cx - 10 * s // 10, cy + 18 * s // 10)], TEAL_LIGHT)
    ellipse(cx, cy - 6 * s // 10, 16 * s // 10, 11 * s // 10, frosting)
    ellipse(cx, cy - 14 * s // 10, 10 * s // 10, 8 * s // 10, frosting)
    circle(cx, cy - 22 * s // 10, 5 * s // 10, RED)


def display_window(x0, x1, kind):
    y0, y1 = 522, 652
    rounded_rect(x0 - 6, y0 - 6, x1 + 6, y1 + 6, 18, INK)
    v_gradient(x0, y0, x1, y1, WARM_GLASS, WARM_GLASS_2)
    # shelves
    for sy in (578, 626):
        rect(x0 + 6, sy, x1 - 6, sy + 6, BREAD_DARK)
    cx = (x0 + x1) // 2
    if kind == "bread":
        croissant(cx - 34, 556, 10)
        loaf_mini(cx + 36, 556, 10)
        loaf_mini(cx - 36, 606, 10)
        croissant(cx + 34, 604, 10)
    else:
        cupcake(cx - 36, 548, 10, PINK)
        cupcake(cx + 36, 548, 10, CREAM)
        croissant(cx - 34, 604, 10)
        cupcake(cx + 36, 596, 10, (150, 210, 170))
    # glass shine
    for i in range(26):
        blend_px(x0 + 14 + i, y0 + 12 + i * 3, PAPER, 0.5)
        blend_px(x0 + 22 + i, y0 + 12 + i * 3, PAPER, 0.35)
    # window cross frame
    rect(cx - 3, y0, cx + 3, y1, TEAL_DARK)


def door():
    # arched teal door in the middle, big number 9 on a cream plaque
    rounded_top(248, 508, 352, 696, 52, INK)
    rounded_top(256, 516, 344, 696, 44, TEAL)
    rounded_top(266, 526, 334, 696, 36, TEAL_LIGHT)
    # round window with a paw
    circle(300, 562, 27, INK)
    circle(300, 562, 22, WARM_GLASS)
    ellipse(300, 568, 10, 8, TEAL_DARK)
    for dx, dy in [(-13, -8), (-5, -13), (5, -13), (13, -8)]:
        circle(300 + dx, 562 + dy, 4, TEAL_DARK)
    # number plaque - large and unmissable
    rounded_rect(272, 600, 328, 664, 14, INK)
    rounded_rect(277, 605, 323, 659, 10, CREAM)
    draw_text("9", 300, 612, 7, RED_DARK)
    circle(336, 640, 6, GOLD)          # knob
    rect(240, 696, 360, 706, PAVE_DARK)  # step


def plant_pot(cx, cy):
    polygon([(cx - 22, cy), (cx + 22, cy), (cx + 15, cy + 34),
             (cx - 15, cy + 34)], RED_DARK)
    rect(cx - 24, cy - 8, cx + 24, cy + 2, RED)
    for dx, dy, r in [(-16, -22, 15), (0, -32, 18), (16, -22, 15),
                      (-8, -14, 13), (9, -15, 13)]:
        circle(cx + dx, cy + dy, r, GREEN)
    for dx, dy in [(-14, -30), (4, -42), (16, -24)]:
        circle(cx + dx, cy + dy, 5, PINK)


def street_lamp(cx):
    rect(cx - 4, 556, cx + 4, 706, INK)
    rect(cx - 12, 700, cx + 12, 710, INK)
    ellipse_blend(cx, 536, 34, 34, GOLD, 0.35)
    circle(cx, 536, 17, INK)
    circle(cx, 536, 12, (255, 232, 160))
    polygon([(cx - 20, 524), (cx + 20, 524), (cx, 500)], TEAL_DARK)


def menu_board():
    # A-board on the pavement, right of the door
    polygon([(432, 700), (530, 700), (542, 784), (420, 784)], INK)
    polygon([(440, 708), (522, 708), (532, 776), (430, 776)], TEAL_DARK)
    draw_text("FRESH", 481, 722, 3, CREAM)
    draw_text("BREAD", 481, 750, 3, GOLD)


def draw():
    sky()
    distant_roofs()
    loaf_building()
    tail_and_steam()
    sign_board()
    cat_face()
    awning()
    display_window(118, 232, "bread")
    display_window(368, 482, "cake")
    door()
    pavement()
    street_lamp(46)
    plant_pot(96, 700)
    plant_pot(404, 700)
    menu_board()
    # soft shadow under the whole loaf
    ellipse_blend(300, 706, 235, 16, (30, 24, 40), 0.35)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
