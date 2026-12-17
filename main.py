#!/usr/bin/env python3
"""Night Shift Operator: a retro-futuristic mission patch.

A cream robot operator with a glowing visor floats in front of a
crescent moon inside a stitched circular patch, an orange orbit
ring and its little satellite swinging past, NIGHT SHIFT above
and OPERATOR on the banner below.  Bold flat colour, hard
silhouettes, nothing that needs a font file or an image library:
shapes are filled scanline by scanline at twice final size,
box-downsampled to 1024x1024 and written as a PNG with zlib.
The lettering is a hand-drawn 5x7 bitmap alphabet.  Same bytes
every run; output goes to $MAKEFUN_OUTPUT_DIR/entry.png, else
/output/entry.png.
"""

import math
import os
import struct
import zlib
from pathlib import Path

SS = 2
SIZE = 1024
W = SIZE * SS
BUF = bytearray(W * W * 3)


def C(hexcode):
    h = hexcode.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


INK = C("#14213d")
NAVY = C("#16294f")
DEEP = C("#0d1830")
CREAM = C("#f6ead2")
PAPER = C("#fff7e6")
ORANGE = C("#f07830")
RED = C("#d64541")
TEAL = C("#1f8a8c")
CYAN = C("#8fe8f2")
GOLD = C("#f2b33d")
STEEL = C("#c9d4e3")


def span(y, x0, x1, colour):
    y = int(round(y * SS))
    if y < 0 or y >= W:
        return
    a = max(0, int(round(x0 * SS)))
    b = min(W - 1, int(round(x1 * SS)))
    if b < a:
        return
    for dy in range(SS):
        row = (y + dy) * W * 3
        if row < len(BUF):
            BUF[row + a * 3: row + (b + 1) * 3] = (
                bytes(colour) * (b - a + 1))


def rect(x, y, w, h, colour):
    for yy in range(int(y), int(y + h)):
        span(yy, x, x + w, colour)


def ellipse(cx, cy, rx, ry, colour):
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, cx - dx, cx + dx, colour)


def rrect(x, y, w, h, r, colour):
    rect(x + r, y, w - 2 * r, h, colour)
    rect(x, y + r, w, h - 2 * r, colour)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, colour)


def poly(points, colour):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        hits = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                hits.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            span(yy, hits[i], hits[i + 1], colour)


def disc(cx, cy, r, colour):
    ellipse(cx, cy, r, r, colour)


def capsule(p, q, width, colour):
    dist = math.hypot(q[0] - p[0], q[1] - p[1])
    steps = max(2, int(dist / max(2.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        disc(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t,
             width / 2, colour)


def curve(p, ctrl, q, width, colour):
    prev = p
    for i in range(1, 33):
        t = i / 32
        x = (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * ctrl[0] + t * t * q[0]
        y = (1 - t) ** 2 * p[1] + 2 * (1 - t) * t * ctrl[1] + t * t * q[1]
        capsule(prev, (x, y), width, colour)
        prev = (x, y)


def sparkle(cx, cy, r, colour):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
          (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
          (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
          (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], colour)


FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    ":": "00000 00100 00100 00000 00100 00100 00000",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def text(cx, y, s, px, colour, tracking=1.35):
    width = len(s) * 5 * px * tracking - px * (tracking - 1) * 5
    x = cx - width / 2
    for ch in s:
        rows = FONT[ch].split()
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "1":
                    rect(x + c * px, y + r * px, px + 0.6, px + 0.6, colour)
        x += 5 * px * tracking
    return width


def backdrop():
    for yy in range(SIZE):
        t = yy / SIZE
        colour = tuple(int(DEEP[i] + (NAVY[i] - DEEP[i]) * t)
                       for i in range(3))
        span(yy, 0, SIZE, colour)
    for gx in range(48, SIZE, 64):
        for gy in range(48, SIZE, 64):
            disc(gx, gy, 2.2, C("#27406e"))


def patch_base():
    disc(512, 512, 462, INK)
    disc(512, 512, 452, CREAM)
    disc(512, 512, 424, RED)
    disc(512, 512, 398, NAVY)
    # Stitching: short cream dashes riding the red ring.
    for i in range(72):
        a = i * math.tau / 72
        p = (512 + 411 * math.cos(a), 512 + 411 * math.sin(a))
        q = (512 + 411 * math.cos(a + 0.045),
             512 + 411 * math.sin(a + 0.045))
        capsule(p, q, 5, CREAM)


def sky():
    # Crescent moon, low and left, behind the operator.
    disc(356, 430, 196, GOLD)
    disc(438, 386, 176, NAVY)
    disc(300, 512, 17, C("#e09a2b"))
    disc(268, 428, 11, C("#e09a2b"))
    stars = [(250, 250, 15), (742, 238, 18), (812, 392, 13),
             (690, 168, 11), (318, 168, 12), (842, 560, 12),
             (196, 606, 12), (770, 664, 10), (238, 712, 10)]
    for cx, cy, r in stars:
        sparkle(cx, cy, r, CREAM)
    for cx, cy in [(620, 300), (828, 470), (214, 470), (700, 590),
                   (420, 210), (596, 180), (286, 330), (760, 320)]:
        disc(cx, cy, 4.5, CYAN)


def orbit(back):
    # A tilted orange orbit; the far half is drawn before the
    # operator and the near half after, so it wraps around him.
    for i in range(181):
        t = i / 180 * math.tau
        if back and math.sin(t) > 0:
            continue
        if not back and math.sin(t) <= 0:
            continue
        x = 512 + 330 * math.cos(t)
        y = 540 + 118 * math.sin(t) - 54 * math.cos(t)
        disc(x, y, 9, ORANGE)
        disc(x, y, 4, GOLD)


def satellite():
    # Parked on the orbit at upper right, panels out.
    cx, cy = 806, 402
    poly([(cx - 74, cy - 30), (cx - 28, cy - 16), (cx - 28, cy + 16),
          (cx - 74, cy + 30)], TEAL)
    poly([(cx + 28, cy - 16), (cx + 74, cy - 30), (cx + 74, cy + 30),
          (cx + 28, cy + 16)], TEAL)
    for dx in (-58, -42, 42, 58):
        capsule((cx + dx, cy - 22), (cx + dx, cy + 22), 4, CYAN)
    rrect(cx - 30, cy - 34, 60, 68, 12, CREAM)
    disc(cx, cy, 15, RED)
    disc(cx - 5, cy - 5, 5, PAPER)
    capsule((cx, cy - 34), (cx + 18, cy - 66), 6, STEEL)
    disc(cx + 20, cy - 69, 8, GOLD)


def operator():
    # Shoulders and chest unit first, head over them.
    poly([(352, 792), (392, 660), (632, 660), (672, 792)], TEAL)
    poly([(438, 792), (462, 686), (562, 686), (586, 792)], NAVY)
    disc(512, 724, 24, GOLD)
    disc(512, 724, 13, ORANGE)
    for dx in (-72, 72):
        disc(512 + dx, 716, 11, CYAN)
    # Neck ring and ear pods.
    rrect(462, 624, 100, 52, 18, ORANGE)
    rrect(330, 452, 46, 112, 20, ORANGE)
    rrect(648, 452, 46, 112, 20, ORANGE)
    disc(353, 508, 13, GOLD)
    disc(671, 508, 13, GOLD)
    # Head: cream dome with an ink outline and a forehead stripe.
    rrect(362, 306, 300, 344, 118, INK)
    rrect(374, 318, 276, 320, 108, CREAM)
    capsule((448, 352), (576, 352), 17, RED)
    # Antenna with its red night beacon.
    capsule((512, 318), (512, 238), 13, STEEL)
    disc(512, 222, 27, INK)
    disc(512, 222, 21, RED)
    disc(504, 214, 7, PAPER)
    sparkle(512, 222, 44, GOLD)
    disc(512, 222, 19, RED)
    disc(505, 215, 6, PAPER)
    # Visor: deep navy glass, two cyan eyes, one calm mouth line.
    rrect(402, 404, 220, 158, 72, INK)
    rrect(414, 416, 196, 134, 62, DEEP)
    ellipse(470, 478, 24, 31, CYAN)
    ellipse(554, 478, 24, 31, CYAN)
    disc(462, 466, 8, PAPER)
    disc(546, 466, 8, PAPER)
    capsule((486, 528), (538, 528), 10, CYAN)
    disc(438, 566, 15, C("#f4a261"))
    disc(586, 566, 15, C("#f4a261"))
    # Chin vents, because a night operator hums quietly.
    for dx in (-36, 0, 36):
        capsule((512 + dx, 592), (512 + dx, 618), 9, STEEL)


def banner():
    # Ribbon tails, then the orange banner across the patch foot.
    poly([(196, 782), (292, 806), (292, 884), (196, 906),
          (238, 844)], RED)
    poly([(828, 782), (732, 806), (732, 884), (828, 906),
          (786, 844)], RED)
    rrect(268, 786, 488, 108, 20, INK)
    rrect(280, 796, 464, 88, 16, ORANGE)
    text(512, 818, "OPERATOR", 8.6, INK)
    sparkle(512, 928, 13, GOLD)


def arc_text(s, radius, px, colour):
    # Upright letters riding the patch's top arc, ink shadow first,
    # so the title hugs the ring the way sewn patches do.
    spread = math.radians(104)
    for i, ch in enumerate(s):
        if ch == " ":
            continue
        a = -spread / 2 + spread * i / (len(s) - 1)
        cx = 512 + radius * math.sin(a)
        cy = 512 - radius * math.cos(a)
        for dx, dy, col in ((3, 4, INK), (0, 0, colour)):
            rows = FONT[ch].split()
            for r, row in enumerate(rows):
                for c, bit in enumerate(row):
                    if bit == "1":
                        rect(cx - 2.5 * px + c * px + dx,
                             cy - 3.5 * px + r * px + dy,
                             px + 0.6, px + 0.6, col)


def draw():
    backdrop()
    patch_base()
    sky()
    orbit(back=True)
    satellite()
    operator()
    orbit(back=False)
    arc_text("NIGHT SHIFT", 338, 7.6, CREAM)
    banner()


def save_png(path):
    raw = bytearray()
    for yy in range(SIZE):
        raw.append(0)
        for xx in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((yy * SS + dy) * W + xx * SS) * 3
                for dx in range(SS):
                    at = base + dx * 3
                    acc[0] += BUF[at]
                    acc[1] += BUF[at + 1]
                    acc[2] += BUF[at + 2]
            raw += bytes((acc[0] // 4, acc[1] // 4, acc[2] // 4))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE,
                                        8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def main():
    draw()
    folder = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    folder.mkdir(parents=True, exist_ok=True)
    save_png(folder / "entry.png")


if __name__ == "__main__":
    main()
