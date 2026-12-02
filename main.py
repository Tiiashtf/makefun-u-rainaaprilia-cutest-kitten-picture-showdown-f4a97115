#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown - procedural kitten in a teacup.

Pure standard library (Python 3.13). No network, no files read, no
randomness: the picture is drawn entirely from code and is byte-for-byte
deterministic. Writes one PNG to /output/entry.png (1024x1024, < 1 MiB).
"""

import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor (draw at 2048, downsample)
OUT_W = 1024
OUT_H = 1024
W = OUT_W * S
H = OUT_H * S


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def vgrad(self, top, bottom):
        """Vertical gradient background, C-speed row fills."""
        for y in range(self.h):
            t = y / (self.h - 1)
            c = tuple(int(round(lerp(top[i], bottom[i], t))) for i in range(3))
            row = bytes(c) * self.w
            self.buf[y * self.w * 3:(y + 1) * self.w * 3] = row

    def bg_at(self, y):
        """Background colour at row y (the vertical gradient)."""
        t = y / (self.h - 1)
        return tuple(int(round(lerp(BG_TOP[i], BG_BOT[i], t))) for i in range(3))

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = int(x0)
        x1 = int(x1)
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x1 <= x0:
            return
        row = y * self.w * 3
        self.buf[row + x0 * 3:row + x1 * 3] = bytes(rgb) * (x1 - x0)

    def ellipse(self, cx, cy, rx, ry, rgb):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(y, cx - dx, cx + dx, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def polygon(self, pts, rgb):
        pts = [(x * S, y * S) for (x, y) in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], rgb)

    def rect(self, x0, y0, x1, y1, rgb):
        x0, y0, x1, y1 = x0 * S, y0 * S, x1 * S, y1 * S
        for y in range(int(y0), int(y1)):
            self._span(y, x0, x1, rgb)

    def line(self, x0, y0, x1, y1, rgb, width=1):
        """Bresenham line with a square brush, width in output pixels."""
        x0, y0, x1, y1 = x0 * S, y0 * S, x1 * S, y1 * S
        w = max(1, int(width * S))
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = int(x0), int(y0)
        half = w // 2
        while True:
            for yy in range(y - half, y - half + w):
                self._span(yy, x - half, x - half + w, rgb)
            if x == int(x1) and y == int(y1):
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def soft_ellipse(self, cx, cy, rx, ry, rgb, alpha, feather=0.45):
        """Soft-edged ellipse blended over the background gradient.

        alpha: peak opacity (0..1). feather: fraction of the radius over
        which the edge fades to transparent.
        """
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        inner = 1.0 - feather
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if y < 0 or y >= self.h:
                continue
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            bg = self.bg_at(y)
            x0 = int(cx - dx)
            x1 = int(cx + dx)
            row = y * self.w * 3
            for x in range(max(0, x0), min(self.w, x1)):
                d = math.sqrt(((x - cx) / rx) ** 2 + dy * dy)
                if d >= 1:
                    continue
                a = alpha if d <= inner else alpha * (1 - (d - inner) / feather)
                base = row + x * 3
                for k in range(3):
                    self.buf[base + k] = int(round(
                        rgb[k] * a + self.buf[base + k] * (1 - a)))

    def downsample(self):
        out = bytearray(OUT_W * OUT_H * 3)
        src = self.buf
        for oy in range(OUT_H):
            y0 = oy * 2
            b0 = y0 * W * 3
            b1 = (y0 + 1) * W * 3
            orow = oy * OUT_W * 3
            for ox in range(OUT_W):
                i0 = b0 + ox * 6
                i1 = b1 + ox * 6
                out[orow + ox * 3] = (src[i0] + src[i0 + 3] +
                                       src[i1] + src[i1 + 3] + 2) // 4
                out[orow + ox * 3 + 1] = (src[i0 + 1] + src[i0 + 4] +
                                           src[i1 + 1] + src[i1 + 4] + 2) // 4
                out[orow + ox * 3 + 2] = (src[i0 + 2] + src[i0 + 5] +
                                           src[i1 + 2] + src[i1 + 5] + 2) // 4
        return bytes(out)


# ---- palette -------------------------------------------------------------
BG_TOP = (255, 232, 205)   # warm cream
BG_BOT = (255, 205, 160)   # warm peach
FUR = (247, 214, 164)      # cream ginger
FUR_DARK = (232, 178, 120)  # ginger patch
STRIPE = (214, 150, 90)
PINK_INNER = (242, 168, 160)
NOSE = (232, 122, 122)
EYE_DARK = (74, 48, 28)
CUP = (168, 200, 214)      # dusty blue teacup
CUP_LIGHT = (196, 220, 230)
RIM = (255, 248, 238)
TEA = (146, 104, 72)
HEART = (240, 150, 150)
WHISKER = (150, 110, 80)
BLUSH = (244, 170, 160)


def heart(cv, cx, cy, s, rgb):
    cv.circle(cx - s * 0.45, cy - s * 0.25, s * 0.5, rgb)
    cv.circle(cx + s * 0.45, cy - s * 0.25, s * 0.5, rgb)
    cv.polygon([(cx - s * 0.9, cy - s * 0.1), (cx + s * 0.9, cy - s * 0.1),
                (cx, cy + s * 0.95)], rgb)


def draw(cv):
    # background
    cv.vgrad(BG_TOP, BG_BOT)

    # soft bokeh dots, kept to the corners so the kitten stays the subject
    cv.soft_ellipse(120, 150, 46, 46, (255, 246, 228), 0.8)
    cv.soft_ellipse(905, 115, 34, 34, (255, 246, 228), 0.8)
    cv.soft_ellipse(925, 885, 52, 52, (255, 244, 224), 0.8)
    cv.soft_ellipse(85, 865, 30, 30, (255, 244, 224), 0.8)

    # soft shadow under the saucer
    cv.soft_ellipse(512, 882, 330, 34, (214, 150, 100), 0.35)

    # saucer
    cv.ellipse(512, 850, 330, 46, CUP)
    cv.ellipse(512, 846, 280, 34, CUP_LIGHT)

    # teacup handle (right side)
    cv.circle(742, 700, 58, CUP)
    cv.circle(742, 700, 34, (255, 216, 178))

    # teacup body: tapered sides, rounded bottom
    cv.polygon([(296, 600), (728, 600), (700, 800), (324, 800)], CUP)
    cv.ellipse(512, 800, 190, 30, CUP)

    # cup band + little hearts
    cv.polygon([(306, 648), (718, 648), (712, 668), (312, 668)], CUP_LIGHT)
    heart(cv, 400, 716, 16, HEART)
    heart(cv, 624, 716, 16, HEART)
    heart(cv, 512, 756, 14, HEART)

    # cup rim (opening) - kitten sits inside
    cv.ellipse(512, 600, 216, 34, RIM)
    cv.ellipse(512, 600, 190, 26, TEA)

    # ---- kitten ----------------------------------------------------------
    # ears (behind the head) - wide triangles, tip softened by a circle
    # centred just inside the tip so no ball sticks out
    cv.polygon([(372, 340), (338, 208), (478, 302)], FUR)
    cv.circle(356, 232, 26, FUR)
    cv.polygon([(382, 318), (352, 228), (448, 296)], PINK_INNER)
    cv.polygon([(652, 340), (686, 208), (546, 302)], FUR)
    cv.circle(668, 232, 26, FUR)
    cv.polygon([(642, 318), (672, 228), (576, 296)], PINK_INNER)

    # head
    cv.ellipse(512, 470, 185, 170, FUR)

    # ginger patch over the left ear / forehead
    cv.ellipse(405, 335, 55, 42, FUR_DARK)

    # forehead stripes
    cv.line(470, 322, 480, 356, STRIPE, 10)
    cv.line(512, 312, 512, 350, STRIPE, 10)
    cv.line(554, 322, 544, 356, STRIPE, 10)

    # blush
    cv.soft_ellipse(398, 542, 26, 22, BLUSH, 0.55)
    cv.soft_ellipse(626, 542, 26, 22, BLUSH, 0.55)

    # whiskers
    for (x0, y0, x1, y1) in ((398, 508, 296, 478), (398, 522, 292, 522),
                             (398, 536, 300, 556)):
        cv.line(x0, y0, x1, y1, WHISKER, 3)
    for (x0, y0, x1, y1) in ((626, 508, 728, 478), (626, 522, 732, 522),
                             (626, 536, 724, 556)):
        cv.line(x0, y0, x1, y1, WHISKER, 3)

    # big round eyes with a big melt-worthy highlight
    for ex in (445, 579):
        cv.circle(ex, 450, 38, (255, 255, 255))
        cv.circle(ex, 452, 32, EYE_DARK)
        cv.circle(ex - 11, 438, 11, (255, 255, 255))
        cv.circle(ex + 10, 462, 5, (255, 255, 255))

    # nose + mouth
    cv.polygon([(496, 514), (528, 514), (512, 534)], NOSE)
    cv.circle(512, 516, 7, NOSE)
    cv.line(512, 536, 500, 556, (120, 80, 60), 5)
    cv.line(500, 556, 484, 550, (120, 80, 60), 5)
    cv.line(512, 536, 524, 556, (120, 80, 60), 5)
    cv.line(524, 556, 540, 550, (120, 80, 60), 5)

    # paws draped over the front rim
    cv.ellipse(415, 625, 48, 28, FUR)
    cv.ellipse(609, 625, 48, 28, FUR)
    cv.line(400, 612, 400, 634, STRIPE, 4)
    cv.line(430, 612, 430, 634, STRIPE, 4)
    cv.line(594, 612, 594, 634, STRIPE, 4)
    cv.line(624, 612, 624, 634, STRIPE, 4)

    # tiny butterfly, top right - a small fresh moment, far from the kitten
    cv.ellipse(824, 240, 16, 22, (240, 170, 90))
    cv.ellipse(850, 240, 16, 22, (240, 170, 90))
    cv.ellipse(828, 266, 11, 14, (244, 190, 120))
    cv.ellipse(846, 266, 11, 14, (244, 190, 120))
    cv.line(837, 238, 837, 268, (120, 80, 60), 4)


def png_bytes(rgb, w, h):
    """Hand-rolled PNG encoder: 8-bit RGB, filter 0, zlib level 9."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    cv = Canvas(W, H)
    draw(cv)
    data = png_bytes(cv.downsample(), OUT_W, OUT_H)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {out}: {len(data)} bytes, {OUT_W}x{OUT_H}")


if __name__ == "__main__":
    main()
