#!/usr/bin/env python3
"""A tiny flour-dusted kitchen robot proudly presents a lopsided sourdough loaf.

Pure standard library. Draws a 1024x1024 editorial-cartoon scene pixel by
pixel and encodes it as a PNG with a small hand-written encoder.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
INK = (74, 44, 32)          # warm dark-brown outline
WALL_TOP = (252, 238, 205)
WALL_BOT = (246, 214, 160)
GLOW = (255, 248, 220)
WOOD = (176, 118, 66)
WOOD_D = (146, 94, 50)
WOOD_L = (198, 142, 84)
MINT = (110, 200, 186)
MINT_D = (74, 160, 150)
CREAM = (255, 244, 214)
STEEL = (196, 208, 214)
STEEL_D = (140, 156, 166)
ORANGE = (244, 138, 60)
PINK = (248, 150, 150)
CRUST = (214, 138, 62)
CRUST_D = (166, 96, 38)
CRUST_L = (240, 178, 98)
SCORE = (250, 226, 170)
WHITE = (255, 255, 255)
FLOUR = (255, 252, 244)
RED = (222, 74, 66)
LEAF = (120, 178, 96)


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = col[0]
            self.px[i + 1] = col[1]
            self.px[i + 2] = col[2]

    def blend(self, x, y, col, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            inv = 1.0 - a
            self.px[i] = int(self.px[i] * inv + col[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * inv + col[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * inv + col[2] * a)

    def rect(self, x0, y0, x1, y1, col):
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        y0 = max(0, int(y0)); y1 = min(self.h - 1, int(y1))
        if x1 < x0 or y1 < y0:
            return
        row = bytes(col) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        if rx <= 0 or ry <= 0:
            return
        if abs(rot) < 1e-6:
            y0 = max(0, int(cy - ry)); y1 = min(self.h - 1, int(cy + ry))
            for y in range(y0, y1 + 1):
                t = (y - cy) / ry
                if t * t >= 1.0:
                    continue
                dx = rx * math.sqrt(1.0 - t * t)
                self.rect(cx - dx, y, cx + dx, y, col)
        else:
            r = max(rx, ry)
            y0 = max(0, int(cy - r)); y1 = min(self.h - 1, int(cy + r))
            x0 = max(0, int(cx - r)); x1 = min(self.w - 1, int(cx + r))
            c = math.cos(rot); s = math.sin(rot)
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    dx = x - cx; dy = y - cy
                    u = (dx * c + dy * s) / rx
                    v = (-dx * s + dy * c) / ry
                    if u * u + v * v <= 1.0:
                        self.set(x, y, col)

    def ellipse_blend(self, cx, cy, rx, ry, col, a):
        y0 = max(0, int(cy - ry)); y1 = min(self.h - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if t * t >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            for x in range(max(0, int(cx - dx)), min(self.w - 1, int(cx + dx)) + 1):
                self.blend(x, y, col, a)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, rx, ry, thick, col):
        self.ellipse(cx, cy, rx, ry, col)
        # caller overpaints the inside; this helper just draws the outer disc

    def polygon(self, pts, col):
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys))); y1 = min(self.h - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            yy = y + 0.5
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yy < y2p) or (y2p <= yy < y1p):
                    t = (yy - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.rect(xs[k], y, xs[k + 1], y, col)

    def line(self, x0, y0, x1, y1, thick, col):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist * 1.5))
        r = thick / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col)

    def poly_outline(self, pts, thick, col):
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            self.line(x0, y0, x1, y1, thick, col)

    def curve(self, pts, thick, col):
        """Smooth curve through points using Catmull-Rom sampling."""
        if len(pts) < 2:
            return
        ext = [pts[0]] + list(pts) + [pts[-1]]
        prev = None
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            for s in range(21):
                t = s / 20.0
                t2 = t * t; t3 = t2 * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                if prev is not None:
                    self.line(prev[0], prev[1], x, y, thick, col)
                prev = (x, y)

    def rounded_rect(self, x0, y0, x1, y1, r, col):
        self.rect(x0 + r, y0, x1 - r, y1, col)
        self.rect(x0, y0 + r, x1, y1 - r, col)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col)

    def rounded_outline(self, x0, y0, x1, y1, r, thick, col):
        self.rounded_rect(x0, y0, x1, y1, r, col)
        self.rounded_rect(x0 + thick, y0 + thick, x1 - thick, y1 - thick,
                          max(2, r - thick), col)

    def blob(self, cx, cy, rx, ry, col, wobble=0.12, seed=1, rot=0.0):
        pts = []
        steps = 40
        for i in range(steps):
            a = 2 * math.pi * i / steps
            w = 1.0 + wobble * math.sin(a * 3 + seed * 1.7) \
                + wobble * 0.6 * math.sin(a * 5 + seed * 0.9)
            x = cx + rx * w * math.cos(a)
            y = cy + ry * w * math.sin(a)
            if rot:
                dx, dy = x - cx, y - cy
                x = cx + dx * math.cos(rot) - dy * math.sin(rot)
                y = cy + dx * math.sin(rot) + dy * math.cos(rot)
            pts.append((x, y))
        self.polygon(pts, col)
        return pts


class Rng:
    """Tiny deterministic LCG so the picture is identical on every run."""

    def __init__(self, seed):
        self.s = seed & 0x7FFFFFFF

    def next(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF

    def range(self, lo, hi):
        return lo + self.next() * (hi - lo)


# --------------------------------------------------------------------------
# Tiny 5x7 bitmap font (only the glyphs the speech bubble needs)
# --------------------------------------------------------------------------
FONT = {
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "-": ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, x, y, scale, col):
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(cx + gx * scale, y + gy * scale,
                            cx + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, col)
        cx += 6 * scale
    return cx - x


# --------------------------------------------------------------------------
# Scene pieces
# --------------------------------------------------------------------------
def draw_background(cv):
    # Warm wall, gentle vertical gradient.
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        cv.rect(0, y, W - 1, y, col)
    # Soft spotlight behind the stars of the show.
    for r, a in ((430, 0.18), (350, 0.20), (270, 0.22)):
        cv.ellipse_blend(520, 480, r, r * 0.92, GLOW, a)
    # Wooden counter along the bottom.
    cv.rect(0, 790, W - 1, H - 1, WOOD)
    cv.rect(0, 790, W - 1, 806, WOOD_L)
    cv.line(0, 790, W - 1, 790, 6, INK)
    for x in range(60, W, 150):
        cv.line(x, 812, x - 26, H - 1, 5, WOOD_D)
    cv.line(0, 900, W - 1, 900, 4, WOOD_D)
    # A shelf with two jars, top right — kitchen, kept quiet.
    cv.rect(712, 150, 962, 166, WOOD)
    cv.line(712, 166, 962, 166, 5, INK)
    for jx, jc in ((748, (240, 200, 120)), (816, (214, 150, 110))):
        cv.rounded_rect(jx, 96, jx + 52, 150, 10, jc)
        cv.poly_outline([(jx + 4, 100), (jx + 48, 100), (jx + 48, 148), (jx + 4, 148)], 4, INK)
        cv.rect(jx + 6, 88, jx + 46, 98, WOOD_D)
    # Small potted herb on the shelf.
    cv.polygon([(900, 150), (946, 150), (938, 122), (908, 122)], (196, 110, 78))
    cv.poly_outline([(900, 150), (946, 150), (938, 122), (908, 122)], 4, INK)
    for dx, dy in ((-10, -14), (2, -22), (14, -12)):
        cv.line(923, 124, 923 + dx, 124 + dy, 5, LEAF)
        cv.circle(923 + dx, 124 + dy, 8, LEAF)
    # Hanging whisk and spoon, top left, drawn faint so they stay background.
    faint = (206, 172, 128)
    cv.line(120, 40, 120, 130, 6, faint)
    cv.ellipse(120, 168, 26, 40, faint)
    cv.ellipse(120, 168, 15, 29, (250, 228, 182))
    cv.line(196, 40, 196, 140, 6, faint)
    cv.ellipse(196, 168, 20, 30, faint)
    cv.ellipse(196, 168, 11, 21, (250, 228, 182))


def draw_floor_props(cv, rng):
    # Ground shadows.
    cv.ellipse_blend(430, 872, 190, 30, (120, 70, 30), 0.35)
    cv.ellipse_blend(150, 900, 120, 22, (120, 70, 30), 0.30)
    cv.ellipse_blend(850, 910, 130, 22, (120, 70, 30), 0.30)

    # Tipped flour sack, bottom left, with a spilled flour puddle.
    cv.ellipse(150, 905, 118, 20, FLOUR)
    cv.ellipse(96, 892, 52, 13, FLOUR)
    sack = [(72, 896), (64, 820), (78, 788), (112, 776), (166, 778),
            (198, 800), (210, 846), (212, 892)]
    cv.polygon(sack, (232, 204, 158))
    cv.poly_outline(sack, 6, INK)
    # Folded-over sack top with flour spilling from the fold.
    cv.polygon([(78, 788), (112, 776), (166, 778), (198, 800), (190, 820),
                (92, 816)], (214, 184, 134))
    cv.poly_outline([(78, 788), (112, 776), (166, 778), (198, 800),
                     (190, 820), (92, 816)], 4, INK)
    cv.ellipse(140, 852, 36, 24, FLOUR)  # flour label patch
    cv.curve([(118, 852), (140, 842), (162, 852)], 4, (196, 164, 116))
    for i in range(26):
        cv.circle(rng.range(50, 260), rng.range(880, 922), rng.range(2, 5), FLOUR)

    # Rolling pin, bottom right.
    cv.line(760, 892, 946, 862, 30, (222, 178, 120))
    cv.line(760, 892, 946, 862, 34, INK)
    cv.line(762, 891, 944, 861, 24, (222, 178, 120))
    cv.line(736, 896, 764, 890, 12, WOOD_D)
    cv.line(944, 862, 972, 856, 12, WOOD_D)

    # A small mixing bowl behind the robot's feet.
    cv.ellipse(700, 856, 74, 20, STEEL_D)
    cv.polygon([(632, 856), (768, 856), (742, 896), (658, 896)], STEEL)
    cv.poly_outline([(632, 856), (768, 856), (742, 896), (658, 896)], 5, INK)
    cv.ellipse(700, 856, 66, 15, FLOUR)


def draw_loaf(cv):
    """The hilariously lopsided sourdough: one heroic dome, one melted droop.

    The outline is drawn point by point so the joke reads instantly: the
    left half rears up like a proud mountain peak while the right half
    slumps and drips toward the tray.
    """
    raw = [
        (492, 556), (480, 492), (498, 424), (540, 368), (596, 340),
        (648, 352), (684, 388), (708, 436), (754, 472), (812, 492),
        (848, 508), (862, 532), (852, 556), (826, 572), (812, 600),
        (792, 576), (762, 584), (712, 582), (652, 588), (586, 586),
        (528, 576),
    ]
    cv.polygon(raw, CRUST)
    cv.poly_outline(raw, 9, INK)
    # Golden highlight hugging the heroic peak.
    cv.ellipse(588, 402, 96, 56, CRUST_L, rot=-0.30)
    cv.ellipse(572, 388, 52, 26, (248, 200, 128), rot=-0.30)
    # The slumped right side gets a paler, underbaked sheen.
    cv.ellipse(782, 516, 58, 30, (232, 168, 96), rot=0.35)
    # Darker baked base along the bottom.
    cv.curve([(512, 552), (620, 578), (730, 574), (812, 548)], 15, CRUST_D)
    # Sourdough scoring slashes marching down the peak, tilting with it.
    for pts in (
        [(532, 398), (580, 374), (632, 366)],
        [(548, 442), (600, 416), (656, 406)],
        [(570, 486), (622, 460), (678, 452)],
    ):
        cv.curve(pts, 13, SCORE)
        cv.curve([(x, y + 7) for x, y in pts], 5, CRUST_D)
    # A small score on the droopy end, sliding downhill.
    cv.curve([(726, 486), (766, 496), (800, 512)], 10, SCORE)
    # Little flour dusting on the crust.
    rng = Rng(77)
    for _ in range(36):
        cv.circle(rng.range(510, 830), rng.range(360, 560), rng.range(2, 4), FLOUR)
    # A crooked bake-off flag planted proudly in the peak.
    cv.line(612, 340, 596, 266, 6, INK)
    flag = [(596, 266), (666, 280), (600, 298)]
    cv.polygon(flag, RED)
    cv.poly_outline(flag, 4, INK)
    # Steam curls rising from the peak and the droop.
    for x0, ph, y0 in ((560, 0.0, 320), (680, 1.4, 340), (790, 2.6, 440)):
        pts = [(x0 + 16 * math.sin(ph + t * 2.4), y0 - t * 76) for t in (0, 0.35, 0.7, 1.0)]
        cv.curve(pts, 9, (255, 255, 255))


def draw_robot(cv, rng):
    # The robot stands left of centre and presents the tray out to its
    # right, waiter-style, so its proud face is never hidden by the loaf.
    bx = 352  # body centre x

    # Legs and shoes: one planted, one up on tiptoe with effort.
    cv.line(bx - 30, 748, bx - 40, 830, 30, INK)
    cv.line(bx - 30, 748, bx - 40, 830, 20, MINT_D)
    cv.line(bx + 34, 748, bx + 74, 814, 30, INK)
    cv.line(bx + 34, 748, bx + 74, 814, 20, MINT_D)
    # Planted shoe.
    cv.ellipse(bx - 52, 850, 46, 20, ORANGE)
    cv.poly_outline([(bx - 94, 850), (bx - 10, 850), (bx - 10, 862), (bx - 94, 862)], 5, INK)
    cv.ellipse(bx - 52, 844, 42, 15, ORANGE)
    # Tiptoe shoe.
    cv.ellipse(bx + 94, 830, 40, 17, ORANGE, rot=0.5)
    cv.ellipse(bx + 94, 824, 34, 12, ORANGE, rot=0.5)

    # Body: small and round, chest puffed with pride.
    cv.ellipse(bx, 668, 104, 102, INK)
    cv.ellipse(bx, 668, 96, 94, MINT)
    cv.ellipse(bx, 690, 62, 58, CREAM)           # belly panel
    cv.circle(bx, 664, 13, RED)                   # proud little heart-light
    cv.circle(bx - 5, 659, 4, WHITE)
    for yy in (706, 728):
        cv.line(bx - 34, yy, bx + 34, yy, 6, MINT_D)   # belly vents

    # Far arm thrown up in a ta-da flourish.
    cv.line(bx - 84, 622, bx - 150, 536, 34, INK)
    cv.line(bx - 84, 622, bx - 150, 536, 24, MINT_D)
    cv.circle(bx - 156, 528, 21, INK)
    cv.circle(bx - 156, 528, 15, STEEL)
    for dx, dy in ((-16, -18), (0, -24), (16, -18)):
        cv.line(bx - 156, 520, bx - 156 + dx, 520 + dy, 8, STEEL_D)

    # Near arm stretched out, balancing the tray like a waiter.
    cv.line(bx + 84, 636, 560, 596, 34, INK)
    cv.line(bx + 84, 636, 560, 596, 24, MINT_D)
    cv.circle(568, 594, 20, INK)
    cv.circle(568, 594, 14, STEEL)

    # Tray under the loaf, held out to the right.
    cv.ellipse(668, 604, 222, 28, INK)
    cv.ellipse(668, 600, 214, 24, STEEL)
    cv.ellipse(668, 596, 194, 17, (222, 232, 238))
    # The balancing hand grips the tray from below, fingers curled over it.
    cv.ellipse(566, 612, 22, 14, INK)
    cv.ellipse(566, 610, 16, 10, STEEL)
    for fx in (552, 564, 576):
        cv.line(fx, 606, fx, 592, 7, STEEL_D)
    # Short neck joining head to body.
    cv.rect(bx - 22, 548, bx + 22, 584, MINT_D)

    # Head: big, round and earnest.
    hx, hy = 356, 440
    cv.ellipse(hx, hy, 138, 122, INK)
    cv.ellipse(hx, hy, 130, 114, (238, 248, 246))
    # Ear dials.
    for ex in (hx - 136, hx + 136):
        cv.circle(ex, hy + 6, 24, INK)
        cv.circle(ex, hy + 6, 17, ORANGE)
        cv.circle(ex, hy + 6, 6, INK)
    # Face screen.
    cv.rounded_rect(hx - 102, hy - 78, hx + 102, hy + 84, 52, (52, 66, 78))
    cv.rounded_rect(hx - 94, hy - 70, hx + 94, hy + 76, 46, (66, 86, 100))
    # Eyes: huge and shining, glancing proudly toward the loaf.
    for ex in (hx - 46, hx + 46):
        cv.ellipse(ex, hy - 22, 24, 32, WHITE)
        cv.ellipse(ex + 8, hy - 30, 13, 18, (30, 36, 44))
        cv.circle(ex + 12, hy - 38, 5, WHITE)
        cv.circle(ex + 1, hy - 18, 3, WHITE)
    # Eyebrows arched high with delight.
    cv.curve([(hx - 76, hy - 60), (hx - 46, hy - 74), (hx - 16, hy - 60)], 7, (200, 226, 232))
    cv.curve([(hx + 16, hy - 60), (hx + 46, hy - 74), (hx + 76, hy - 60)], 7, (200, 226, 232))
    # A wide, beaming grin with a row of teeth.
    grin = [(hx - 40, hy + 22), (hx + 40, hy + 22), (hx + 32, hy + 48),
            (hx, hy + 58), (hx - 32, hy + 48)]
    cv.polygon(grin, (120, 52, 48))
    cv.poly_outline(grin, 4, WHITE)
    cv.rect(hx - 34, hy + 23, hx + 34, hy + 33, WHITE)
    cv.ellipse(hx, hy + 48, 17, 7, PINK)
    # Rosy cheeks.
    cv.ellipse_blend(hx - 78, hy + 26, 17, 11, PINK, 0.85)
    cv.ellipse_blend(hx + 78, hy + 26, 17, 11, PINK, 0.85)

    # Chef hat: three soft puffs over a band, tilted by the effort.
    for px, py, pr in ((hx - 62, hy - 148, 46), (hx, hy - 172, 54), (hx + 62, hy - 146, 44)):
        cv.circle(px, py, pr + 4, INK)
        cv.circle(px, py, pr, WHITE)
    cv.rect(hx - 96, hy - 150, hx + 96, hy - 96, WHITE)
    cv.rounded_rect(hx - 100, hy - 112, hx + 96, hy - 82, 14, WHITE)
    cv.poly_outline([(hx - 98, hy - 110), (hx + 94, hy - 110),
                     (hx + 94, hy - 84), (hx - 98, hy - 84)], 5, INK)
    cv.line(hx - 60, hy - 196, hx - 52, hy - 120, 5, (216, 224, 228))
    cv.line(hx + 44, hy - 200, hx + 40, hy - 120, 5, (216, 224, 228))

    # Flour dust all over: patches on hat, cheek, shoulder and belly.
    cv.ellipse(hx - 74, hy - 150, 26, 14, FLOUR, rot=0.4)
    cv.ellipse(hx + 58, hy - 128, 20, 10, FLOUR, rot=-0.3)
    cv.ellipse(hx - 96, hy + 52, 22, 13, FLOUR, rot=0.3)
    cv.ellipse(bx - 52, 618, 24, 13, FLOUR, rot=-0.4)
    cv.ellipse(bx + 40, 724, 20, 11, FLOUR, rot=0.2)
    cv.ellipse(568, 594, 12, 7, FLOUR)
    for _ in range(70):
        cv.circle(rng.range(hx - 130, hx + 130), rng.range(hy - 210, 760),
                  rng.range(1.5, 3.5), FLOUR)
    # A flour handprint on the belly.
    cv.ellipse(bx - 36, 716, 11, 13, FLOUR)
    for dx in (-9, -3, 3, 9):
        cv.circle(bx - 36 + dx, 700, 3.4, FLOUR)

    # One bead of effort-sweat flying off.
    cv.ellipse(hx - 150, hy - 96, 9, 13, (140, 200, 240))
    cv.ellipse(hx - 172, hy - 70, 6, 9, (140, 200, 240))


def draw_bubble(cv):
    # "TA-DA!" speech bubble, top left.
    cv.ellipse(196, 232, 138, 62, INK)
    cv.ellipse(196, 228, 130, 55, WHITE)
    tail = [(272, 272), (318, 300), (252, 282)]
    cv.polygon(tail, WHITE)
    cv.poly_outline(tail, 5, INK)
    cv.ellipse(196, 228, 122, 48, WHITE)
    draw_text(cv, "TA-DA!", 118, 208, 6, RED)


def render():
    cv = Canvas(W, H)
    rng = Rng(20261217)
    draw_background(cv)
    draw_floor_props(cv, rng)
    draw_robot(cv, rng)
    draw_loaf(cv)
    draw_bubble(cv)
    # A dusting of flour in the air around the action.
    for _ in range(90):
        cv.circle(rng.range(240, 900), rng.range(240, 820), rng.range(1.5, 3.2), FLOUR)
    return cv


# --------------------------------------------------------------------------
# Minimal PNG encoder (zlib + struct, filter 0 scanlines)
# --------------------------------------------------------------------------
def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw.extend(cv.px[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    cv = render()
    size = write_png(cv, out)
    print(f"wrote {out}: {size} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
