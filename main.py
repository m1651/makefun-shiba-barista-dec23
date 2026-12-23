#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

Draws one original 1024x1024 picture of a focused Shiba Inu barista
pouring latte art into a ceramic cup, using only the Python standard
library.  The scene is rendered into an RGB pixel buffer at twice the
final resolution (for smooth edges), down-sampled, and encoded as a
PNG by hand with zlib + struct.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor while drawing

# ---------------------------------------------------------------- palette
INK = (74, 44, 26)          # warm dark-brown outline
CREAM = (255, 243, 220)
PAPER = (255, 250, 238)
ORANGE = (232, 145, 58)     # shiba coat
ORANGE_D = (201, 110, 38)
ORANGE_L = (246, 178, 96)
FUR_CREAM = (255, 236, 205)
PINK = (244, 165, 150)
BLUSH = (247, 183, 154)
TEAL = (38, 132, 128)       # apron
TEAL_D = (27, 99, 98)
TEAL_L = (84, 170, 162)
RED = (205, 72, 58)         # cup / scarf
RED_D = (165, 50, 42)
WOOD = (146, 92, 54)
WOOD_D = (112, 66, 38)
WOOD_L = (186, 130, 82)
COFFEE = (122, 72, 38)
COFFEE_D = (92, 50, 26)
MILK = (255, 248, 232)
STEEL = (196, 206, 214)
STEEL_D = (138, 152, 164)
STEEL_L = (232, 238, 242)
DARK = (52, 40, 34)
WHITE = (255, 255, 255)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB buffer drawn in logical 1024-space, stored supersampled."""

    def __init__(self):
        self.w = SIZE * SS
        self.h = SIZE * SS
        self.buf = bytearray(self.w * self.h * 3)

    def _hline(self, x0, x1, y, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            buf = self.buf
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                buf[i] = round(buf[i] * (1 - a) + r * a)
                buf[i + 1] = round(buf[i + 1] * (1 - a) + g * a)
                buf[i + 2] = round(buf[i + 2] * (1 - a) + b * a)

    def rect(self, x, y, w, h, color, alpha=255):
        x0, y0 = round(x * SS), round(y * SS)
        x1, y1 = round((x + w) * SS) - 1, round((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._hline(x0, x1, yy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = math.floor(cy - ry), math.ceil(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._hline(round(cx - dx), round(cx + dx), yy, color, alpha)

    def polygon(self, points, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y0, y1 = math.floor(min(ys)), math.ceil(max(ys))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1e = pts[i]
                x2, y2e = pts[(i + 1) % n]
                if (y1e <= yy < y2e) or (y2e <= yy < y1e):
                    xs.append(x1 + (yy - y1e) * (x2 - x1) / (y2e - y1e))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._hline(round(xs[i]), round(xs[i + 1]), yy, color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(2.0, width * 0.3)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         r, r, color, alpha)

    def polyline(self, points, width, color, alpha=255, close=False):
        seq = list(points) + ([points[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color, alpha)

    def outlined_ellipse(self, cx, cy, rx, ry, color, outline=INK, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, color)

    def outlined_polygon(self, points, color, outline=INK, ow=5):
        self.polygon(points, color)
        self.polyline(points, ow * 2, outline, close=True)

    def rounded_rect(self, x, y, w, h, r, color, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color, alpha)

    def outlined_rounded_rect(self, x, y, w, h, r, color, outline=INK, ow=5):
        self.rounded_rect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
        self.rounded_rect(x, y, w, h, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def heart(self, cx, cy, size, color, alpha=255):
        pts = []
        for i in range(61):
            t = 2 * math.pi * i / 60
            hx = 16 * math.sin(t) ** 3
            hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
                  - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + hx * size / 16.0, cy - hy * size / 16.0))
        self.polygon(pts, color, alpha)

    def downsample(self):
        """Box-average the supersampled buffer to SIZE x SIZE RGB bytes."""
        out = bytearray(SIZE * SIZE * 3)
        src, w = self.buf, self.w
        for y in range(SIZE):
            row0 = (2 * y) * w * 3
            row1 = (2 * y + 1) * w * 3
            dst = y * SIZE * 3
            for x in range(SIZE):
                i0 = row0 + 6 * x
                i1 = row1 + 6 * x
                j = dst + 3 * x
                out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
                out[j + 1] = (src[i0 + 1] + src[i0 + 4]
                              + src[i1 + 1] + src[i1 + 4]) >> 2
                out[j + 2] = (src[i0 + 2] + src[i0 + 5]
                              + src[i1 + 2] + src[i1 + 5]) >> 2
        return bytes(out)


# ------------------------------------------------------------- tiny font
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    " ": ("00000",) * 7,
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
}


def draw_text(c, x, y, text, scale, color):
    cx = x
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    c.rect(cx + col_i * scale, y + row_i * scale,
                           scale, scale, color)
        cx += 6 * scale
    return cx - x


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ---------------------------------------------------------------- scene
def draw_background(c):
    # warm gradient wall
    top, bottom = (250, 226, 188), (240, 196, 152)
    for y in range(SIZE):
        c.rect(0, y, SIZE, 1, lerp(top, bottom, y / SIZE))
    # subtle wall panels
    for x in range(64, SIZE, 128):
        c.rect(x, 0, 3, 850, (232, 190, 150))
    # bunting across the top
    cols = [RED, TEAL_L, (244, 180, 84), PINK, TEAL]
    for i in range(9):
        x = 30 + i * 112
        sag = 26 * math.sin(math.pi * (i + 0.5) / 9)
        c.polygon([(x, 6 + sag * 0.4), (x + 74, 6 + sag * 0.4),
                   (x + 37, 66 + sag)], cols[i % len(cols)])
    c.arc(512, -330, 620, 380, math.radians(28), math.radians(152),
          4, INK)

    # arched window, upper left
    c.outlined_rounded_rect(52, 118, 196, 300, 90, (196, 226, 228), ow=6)
    c.ellipse(150, 205, 52, 52, (255, 214, 120))          # sun
    c.ellipse(105, 300, 62, 30, WHITE)
    c.ellipse(185, 322, 70, 34, WHITE)
    c.rect(146, 118, 8, 300, INK)
    c.rect(52, 262, 196, 8, INK)
    # little plant on the sill
    c.polygon([(112, 418), (188, 418), (176, 462), (124, 462)], RED)
    c.polyline([(112, 418), (188, 418), (176, 462), (124, 462)], 6, INK,
               close=True)
    for dx, dy, r in ((-26, -34, 24), (0, -52, 28), (28, -32, 24)):
        c.ellipse(150 + dx, 418 + dy, r, r * 0.8, (92, 158, 96))

    # chalk menu board, upper right
    c.outlined_rounded_rect(772, 104, 212, 286, 14, (58, 66, 64), ow=7)
    c.rect(772, 104, 212, 10, WOOD_L)
    draw_text(c, 878 - text_width("MENU", 5) / 2, 132, "MENU", 5, CREAM)
    c.line(812, 182, 944, 182, 4, CREAM)
    rows = [("LATTE", TEAL_L), ("MOCHA", PINK), ("PAW", (244, 180, 84))]
    for i, (word, col) in enumerate(rows):
        y = 206 + i * 56
        c.ellipse(816, y + 12, 9, 9, col)
        draw_text(c, 838, y, word, 4, CREAM)
        c.line(838, y + 38, 938 - i * 18, y + 38, 3, (150, 160, 156))

    # hanging lamps
    for lx in (330, 690):
        c.line(lx, 0, lx, 92, 5, INK)
        c.ellipse(lx, 150, 86, 62, (255, 220, 150), alpha=90)
        c.polygon([(lx - 56, 138), (lx + 56, 138), (lx + 24, 88),
                   (lx - 24, 88)], TEAL_D)
        c.polyline([(lx - 56, 138), (lx + 56, 138), (lx + 24, 88),
                    (lx - 24, 88)], 7, INK, close=True)
        c.ellipse(lx, 146, 20, 15, (255, 224, 140))
        c.ellipse(lx, 146, 20, 15, INK, alpha=0)

    # shelf with jars behind the counter, left
    c.rect(48, 560, 220, 14, WOOD_D)
    for i, (jx, col) in enumerate(((70, COFFEE), (138, (214, 160, 92)),
                                   (204, TEAL_L))):
        c.outlined_rounded_rect(jx, 492, 52, 68, 10, col, ow=4)
        c.rect(jx + 4, 478, 44, 16, WOOD)
        c.ellipse(jx + 26, 528, 13, 17, CREAM)


def draw_shiba_body(c):
    # curled shiba tail peeking out on the left, tucked behind the torso
    c.outlined_ellipse(246, 664, 46, 70, ORANGE, ow=6)
    c.ellipse(254, 664, 28, 50, FUR_CREAM)
    c.arc(252, 664, 17, 33, math.radians(-90), math.radians(200), 7, ORANGE_D)
    # torso: cream shirt, then teal apron
    c.outlined_polygon([(238, 900), (262, 640), (340, 566), (560, 566),
                        (640, 646), (662, 900)], PAPER, ow=6)
    # apron bib + skirt
    c.outlined_polygon([(330, 900), (346, 648), (386, 596), (516, 596),
                        (556, 648), (572, 900)], TEAL, ow=6)
    c.polygon([(386, 596), (516, 596), (556, 648), (346, 648)], TEAL_L)
    # apron straps over shoulders
    c.line(386, 600, 356, 520, 26, TEAL_D)
    c.line(516, 600, 546, 520, 26, TEAL_D)
    # waist tie + pocket with paw print
    c.rect(338, 748, 226, 20, TEAL_D)
    c.outlined_rounded_rect(402, 776, 100, 72, 12, TEAL_D, ow=4)
    c.ellipse(452, 822, 17, 13, CREAM)
    for dx in (-24, -8, 8, 24):
        c.ellipse(452 + dx, 802 - abs(dx) // 6, 7, 9, CREAM)
    # name tag
    c.outlined_rounded_rect(486, 660, 58, 34, 8, CREAM, ow=3)
    c.heart(515, 678, 11, RED)
    # red neckerchief
    c.outlined_polygon([(392, 540), (512, 540), (452, 632)], RED, ow=5)
    c.ellipse(452, 548, 20, 16, RED_D)


def draw_shiba_head(c):
    hx, hy = 452, 372
    # ears (behind head)
    for sgn in (-1, 1):
        ex = hx + sgn * 168
        ear = [(ex - sgn * 78, hy - 96), (ex + sgn * 26, hy - 268),
               (ex + sgn * 96, hy - 78)]
        c.outlined_polygon(ear, ORANGE, ow=7)
        inner = [(ex - sgn * 34, hy - 112), (ex + sgn * 24, hy - 216),
                 (ex + sgn * 58, hy - 104)]
        c.polygon(inner, PINK)
    # head
    c.outlined_ellipse(hx, hy, 238, 212, ORANGE, ow=7)
    # lighter forehead blaze
    c.ellipse(hx, hy - 118, 118, 82, ORANGE_L)
    # cream cheeks + muzzle (classic shiba urajiro)
    c.ellipse(hx - 128, hy + 92, 104, 92, FUR_CREAM)
    c.ellipse(hx + 128, hy + 92, 104, 92, FUR_CREAM)
    c.ellipse(hx, hy + 108, 128, 96, FUR_CREAM)
    # cheek fluff points
    for sgn in (-1, 1):
        c.polygon([(hx + sgn * 226, hy + 30), (hx + sgn * 268, hy + 96),
                   (hx + sgn * 204, hy + 104)], ORANGE)
        c.polyline([(hx + sgn * 226, hy + 30), (hx + sgn * 268, hy + 96),
                    (hx + sgn * 204, hy + 104)], 6, INK)
    # teal bandana cap between the ears
    c.arc(hx, hy - 30, 200, 182, math.radians(198), math.radians(342),
          46, TEAL)
    c.arc(hx, hy - 30, 228, 210, math.radians(202), math.radians(338),
          7, INK)
    c.arc(hx, hy - 30, 164, 146, math.radians(200), math.radians(340),
          6, TEAL_D)
    for dx in (-110, -38, 38, 110):                     # bandana dots
        c.ellipse(hx + dx, hy - 196 + abs(dx) // 3, 9, 9, CREAM)
    # knot + tails on the right
    c.outlined_ellipse(hx + 196, hy - 128, 24, 20, TEAL_D, ow=4)
    c.outlined_polygon([(hx + 208, hy - 118), (hx + 262, hy - 84),
                        (hx + 220, hy - 52)], TEAL, ow=4)

    # determined brows, angled down toward the middle
    c.line(hx - 138, hy - 62, hx - 58, hy - 34, 17, INK)
    c.line(hx + 138, hy - 62, hx + 58, hy - 34, 17, INK)
    # eyes looking down-right at the cup: white sclera, iris low-right
    for sgn in (-1, 1):
        ex, ey = hx + sgn * 96, hy + 6
        c.outlined_ellipse(ex, ey, 32, 38, WHITE, ow=4)
        c.ellipse(ex + 12, ey + 14, 19, 23, DARK)            # iris low-right
        c.ellipse(ex + 6, ey + 4, 7, 9, WHITE)               # highlight
        c.ellipse(ex + 20, ey + 26, 4, 5, WHITE)
        c.arc(ex, ey - 4, 32, 38, math.radians(195), math.radians(345),
              8, INK)                                        # upper lid
    # blush
    c.ellipse(hx - 168, hy + 74, 38, 20, BLUSH, alpha=170)
    c.ellipse(hx + 168, hy + 74, 38, 20, BLUSH, alpha=170)
    # nose + focused little mouth
    c.outlined_ellipse(hx + 6, hy + 84, 34, 24, DARK, ow=3)
    c.ellipse(hx - 6, hy + 76, 11, 7, (120, 104, 98))
    c.line(hx + 6, hy + 106, hx + 6, hy + 124, 7, INK)
    c.arc(hx - 16, hy + 118, 22, 16, math.radians(15), math.radians(150),
          7, INK)
    c.arc(hx + 30, hy + 118, 22, 16, math.radians(30), math.radians(165),
          7, INK)
    # one bead of effort-sweat flying off (the sprint!)
    drop = [(hx + 268, hy - 198), (hx + 292, hy - 152), (hx + 244, hy - 152)]
    c.outlined_polygon(drop, (140, 205, 235), ow=4)
    c.ellipse(hx + 268, hy - 156, 24, 20, (140, 205, 235))
    c.ellipse(hx + 260, hy - 162, 6, 8, WHITE)


def draw_counter(c):
    # counter top surface + front
    c.polygon([(0, 848), (1024, 848), (1024, 892), (0, 892)],
              (208, 158, 104))
    c.line(0, 848, 1024, 848, 7, INK)
    for x in range(120, 1024, 170):
        c.line(x, 856, x - 14, 886, 4, WOOD_L)
    c.rect(0, 892, 1024, 132, WOOD)
    c.line(0, 892, 1024, 892, 6, WOOD_D)
    for x in range(84, 1024, 168):
        c.rect(x, 906, 5, 104, WOOD_D)
    # paw-print sign on the counter front
    c.outlined_rounded_rect(392, 922, 240, 78, 16, CREAM, ow=5)
    c.ellipse(452, 972, 20, 15, RED)
    for dx in (-28, -10, 10, 28):
        c.ellipse(452 + dx, 948 - abs(dx) // 7, 8, 10, RED)
    draw_text(c, 492, 944, "CAFE", 5, INK)


def draw_croissant_and_beans(c):
    # plate with croissant, left of the cup
    c.ellipse(168, 896, 118, 26, INK)
    c.ellipse(168, 890, 118, 26, PAPER)
    c.ellipse(168, 888, 88, 18, (238, 224, 198))
    # crescent: fat middle segments, tapered tips curling forward
    for dx, dy, r in ((-72, 16, 22), (-44, 2, 34), (-12, -6, 42),
                      (22, -4, 40), (54, 6, 32), (80, 20, 20)):
        c.outlined_ellipse(168 + dx, 858 + dy, r, r * 0.74,
                           (222, 158, 82), ow=4)
    for dx, dy in ((-44, 0), (-12, -8), (22, -6), (54, 4)):
        c.arc(168 + dx, 852 + dy, 15, 24, math.radians(-75),
              math.radians(75), 5, (176, 110, 52))
    c.ellipse(156, 836, 26, 10, (240, 190, 120))        # buttery shine
    # scattered coffee beans
    for bx, by, ang in ((330, 884, 0.5), (366, 902, -0.4), (610, 906, 0.9),
                        (884, 900, -0.7), (922, 880, 0.3)):
        c.ellipse(bx, by, 17, 12, COFFEE_D)
        c.line(bx - 12 * math.cos(ang), by - 12 * math.sin(ang),
               bx + 12 * math.cos(ang), by + 12 * math.sin(ang),
               4, (60, 34, 18))


def draw_cup(c):
    cx, top = 756, 796
    # saucer
    c.ellipse(cx, 918, 168, 34, INK)
    c.ellipse(cx, 912, 168, 34, PAPER)
    c.ellipse(cx, 910, 118, 23, (238, 224, 198))
    # handle (right)
    c.arc(cx + 128, 852, 52, 44, math.radians(-78), math.radians(78),
          30, INK)
    c.arc(cx + 128, 852, 52, 44, math.radians(-78), math.radians(78),
          19, RED)
    # cup body
    body = [(cx - 138, top), (cx + 138, top), (cx + 104, 892),
            (cx - 104, 892)]
    c.outlined_polygon(body, RED, ow=6)
    c.ellipse(cx, 892, 104, 20, RED)
    c.arc(cx, 892, 104, 20, math.radians(0), math.radians(180), 6, INK)
    # shading + highlight + paw stamp on the cup
    c.polygon([(cx + 62, top + 6), (cx + 132, top + 6), (cx + 100, 888),
               (cx + 56, 888)], RED_D)
    c.line(cx - 104, top + 26, cx - 86, 868, 16, (232, 130, 112))
    c.ellipse(cx - 38, 874, 17, 12, CREAM)
    for dx in (-24, -8, 8, 24):
        c.ellipse(cx - 38 + dx, 854 - abs(dx) // 7, 7, 9, CREAM)
    # rim + coffee surface with latte art
    c.outlined_ellipse(cx, top, 142, 42, PAPER, ow=6)
    c.ellipse(cx, top, 126, 34, COFFEE)
    c.ellipse(cx, top - 3, 104, 26, COFFEE_D, alpha=120)
    # cream heart, slightly squashed by perspective
    pts = []
    for i in range(61):
        t = 2 * math.pi * i / 60
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * 3.0, top + 2 - hy * 1.9))
    c.polygon(pts, MILK)
    # two small cream leaves under the heart, tulip-style
    for sgn in (-1, 1):
        c.arc(cx + sgn * 58, top + 14, 26, 10,
              math.radians(195), math.radians(345), 6, MILK)
    c.ellipse(cx, top + 26, 7, 4, MILK)


def draw_pitcher_and_stream(c):
    # milk stream first (pitcher spout overlaps its top)
    stream = [(748, 648), (768, 648), (766, 788), (746, 788)]
    c.polygon(stream, MILK)
    c.polyline([(750, 652), (748, 786)], 4, (226, 205, 175))
    c.polyline([(766, 652), (764, 786)], 4, (226, 205, 175))
    c.ellipse(756, 792, 26, 8, MILK)                    # splash
    c.ellipse(730, 786, 8, 5, MILK)
    c.ellipse(784, 784, 7, 5, MILK)

    # big tilted stainless jug: handle high-left, spout low-right,
    # tipped far over so the pour reads at a glance
    body = [(606, 538), (716, 574), (764, 644), (720, 728),
            (624, 714), (586, 618)]
    c.outlined_polygon(body, STEEL, ow=6)
    c.polygon([(606, 538), (662, 556), (652, 718), (624, 714),
               (586, 618)], STEEL_L)                    # lit side
    c.polygon([(716, 574), (764, 644), (720, 728), (682, 722),
               (694, 596)], STEEL_D)                    # shaded side
    c.line(626, 580, 616, 682, 13, WHITE)               # steel shine
    # open top: dark steel rim with a smaller milk surface inside
    top_pts = [(606, 538), (716, 574), (700, 604), (598, 570)]
    c.outlined_polygon(top_pts, STEEL_D, ow=5)
    c.polygon([(620, 550), (700, 578), (690, 596), (612, 570)], MILK)
    # pointed spout lip aimed down at the cup, stream leaves its tip
    c.outlined_polygon([(712, 596), (786, 638), (758, 662), (700, 640)],
                       STEEL_D, ow=4)
    c.polygon([(730, 614), (776, 640), (754, 654)], STEEL_L)
    # handle arc on the left, gripped by the paw
    c.arc(598, 600, 44, 54, math.radians(92), math.radians(272), 27, INK)
    c.arc(598, 600, 44, 54, math.radians(92), math.radians(272), 16, STEEL_D)


def draw_arms(c):
    # left arm resting on the counter, white sleeve cuff at the shoulder
    c.line(300, 660, 238, 800, 74, INK)
    c.line(300, 660, 238, 800, 60, ORANGE)
    c.line(300, 654, 286, 694, 62, PAPER)
    c.line(262, 688, 292, 700, 5, INK)
    c.outlined_ellipse(232, 828, 56, 40, FUR_CREAM, ow=6)
    for dx in (-28, 0, 28):
        c.line(232 + dx, 806, 232 + dx, 830, 6, INK)
    # right arm reaching out to the pitcher handle
    c.line(596, 664, 566, 618, 76, INK)
    c.line(596, 664, 566, 618, 62, ORANGE)
    # paw gripping the handle (drawn after pitcher in main flow order
    # is impossible here, so the grip paw is added by draw_grip_paw)


def draw_grip_paw(c):
    c.outlined_ellipse(568, 606, 44, 40, FUR_CREAM, ow=6)
    for dy in (-20, 0, 20):
        c.line(590, 606 + dy, 610, 606 + dy, 6, INK)
    c.ellipse(554, 630, 14, 11, PINK)                   # paw pad peek


def draw_steam(c):
    # two wisps either side of the stream, never crossing it
    for sx, phase in ((668, 0.0), (848, 2.4)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((sx + 15 * math.sin(phase + t * 5.2),
                        742 - t * 104))
        c.polyline(pts, 9, WHITE, alpha=150)


def draw_scene(c):
    draw_background(c)
    draw_shiba_body(c)
    draw_shiba_head(c)
    draw_arms(c)
    draw_counter(c)
    draw_croissant_and_beans(c)
    draw_cup(c)
    draw_pitcher_and_stream(c)
    draw_grip_paw(c)
    draw_steam(c)
    # soft warm vignette corners
    for cx, cy in ((0, 0), (SIZE, 0), (0, SIZE), (SIZE, SIZE)):
        c.ellipse(cx, cy, 340, 340, (150, 90, 50), alpha=26)


# ------------------------------------------------------------------- PNG
def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                                    # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    canvas = Canvas()
    draw_scene(canvas)
    rgb = canvas.downsample()
    if os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        os.makedirs("output", exist_ok=True)
        out = os.path.join("output", "entry.png")
    write_png(out, rgb)
    print("wrote", out)


if __name__ == "__main__":
    main()
