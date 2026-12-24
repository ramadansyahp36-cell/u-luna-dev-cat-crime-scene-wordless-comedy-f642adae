#!/usr/bin/env python3
"""Entry for the make.fun bounty "Cat Crime Scene: Wordless Comedy".

Draws one square 1024x1024 PNG with no words at all: a grey tabby sits
bolt upright and proud beside a terracotta flowerpot that has clearly
just been knocked onto its side - soil fanned across the floorboards,
one daisy bent double, a single soil paw-print on the cat's raised
front paw. The cat stares past the viewer, chin up, as if the pot had
fallen out of respect. Stdlib-only signed-distance rasterizer, offline
and byte-for-byte deterministic.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = H = 1024
MAX_BYTES = 1_048_576


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _blend(self, x, y, rgb, alpha):
        if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
            return
        i = (y * W + x) * 3
        a = min(1.0, alpha)
        self.px[i] = int(self.px[i] * (1 - a) + rgb[0] * a)
        self.px[i + 1] = int(self.px[i + 1] * (1 - a) + rgb[1] * a)
        self.px[i + 2] = int(self.px[i + 2] * (1 - a) + rgb[2] * a)

    def gradient(self, top, bottom, y0=0, y1=H):
        for y in range(y0, y1):
            t = (y - y0) / max(1, y1 - y0 - 1)
            row = bytes((
                int(top[0] + (bottom[0] - top[0]) * t),
                int(top[1] + (bottom[1] - top[1]) * t),
                int(top[2] + (bottom[2] - top[2]) * t),
            )) * W
            self.px[y * W * 3:(y + 1) * W * 3] = row

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0, soft=1.6, rot=0.0):
        r = max(rx, ry) + soft + 2
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(max(0, int(cy - r)), min(H, int(cy + r) + 1)):
            for x in range(max(0, int(cx - r)), min(W, int(cx + r) + 1)):
                dx, dy = x - cx, y - cy
                u = (dx * cosr + dy * sinr) / rx
                v = (-dx * sinr + dy * cosr) / ry
                d = math.sqrt(u * u + v * v)
                edge = (1.0 - d) * min(rx, ry)
                self._blend(x, y, rgb, alpha * max(0.0, min(1.0, edge / soft + 0.5)))

    def capsule(self, x0, y0, x1, y1, width, rgb, alpha=1.0, soft=1.6):
        pad = width + soft + 2
        lo_x, hi_x = int(min(x0, x1) - pad), int(max(x0, x1) + pad)
        lo_y, hi_y = int(min(y0, y1) - pad), int(max(y0, y1) + pad)
        vx, vy = x1 - x0, y1 - y0
        vv = vx * vx + vy * vy or 1.0
        for y in range(max(0, lo_y), min(H, hi_y + 1)):
            for x in range(max(0, lo_x), min(W, hi_x + 1)):
                t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / vv))
                d = math.hypot(x - (x0 + t * vx), y - (y0 + t * vy))
                self._blend(x, y, rgb,
                            alpha * max(0.0, min(1.0, (width - d) / soft + 0.5)))

    def polygon(self, pts, rgb, alpha=1.0):
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                for x in range(max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)):
                    self._blend(x, y, rgb, alpha)

    def ring(self, cx, cy, rx, ry, width, rgb, alpha=1.0):
        r = max(rx, ry) + width + 2
        for y in range(max(0, int(cy - r)), min(H, int(cy + r) + 1)):
            for x in range(max(0, int(cx - r)), min(W, int(cx + r) + 1)):
                u, v = (x - cx) / rx, (y - cy) / ry
                d = abs(math.sqrt(u * u + v * v) - 1.0) * min(rx, ry)
                self._blend(x, y, rgb,
                            alpha * max(0.0, min(1.0, (width - d) / 1.6 + 0.5)))

    def png(self):
        raw = b"".join(b"\x00" + bytes(self.px[y * W * 3:(y + 1) * W * 3])
                       for y in range(H))

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9))
                + chunk(b"IEND", b""))


# Palette
WALL_TOP, WALL_BOT = (246, 231, 205), (233, 205, 168)
FLOOR_TOP, FLOOR_BOT = (176, 124, 78), (140, 92, 54)
FUR, FUR_DARK, FUR_LIGHT = (148, 152, 160), (104, 108, 118), (196, 199, 205)
CREAM, PINK, NOSE = (240, 238, 232), (232, 160, 168), (198, 110, 118)
EYE, PUPIL = (96, 160, 92), (28, 30, 32)
TERRA, TERRA_DARK, TERRA_LIGHT = (188, 96, 62), (146, 68, 42), (214, 128, 88)
SOIL, SOIL_DARK = (92, 64, 42), (66, 44, 28)
LEAF, LEAF_DARK = (86, 148, 78), (58, 112, 54)
PETAL, CENTRE = (250, 248, 240), (240, 184, 64)
SHADOW = (90, 60, 36)


def draw():
    c = Canvas()
    # Room: warm wall, skirting, floorboards.
    c.gradient(WALL_TOP, WALL_BOT, 0, 660)
    c.gradient(FLOOR_TOP, FLOOR_BOT, 660, H)
    c.polygon([(0, 640), (W, 640), (W, 664), (0, 664)], (250, 242, 224))
    for i, y in enumerate(range(712, H, 64)):
        c.capsule(0, y, W, y + (10 if i % 2 else -6), 2.5, (116, 76, 44), 0.55)
    for x in range(90, W, 230):
        c.capsule(x, 664, x - 46, H, 2.0, (116, 76, 44), 0.35)
    # Window light patch on the wall, left.
    c.polygon([(70, 90), (330, 60), (390, 470), (120, 510)], (255, 246, 214), 0.35)
    # A picture frame, knocked crooked by the same "accident".
    c.polygon([(700, 120), (920, 84), (946, 300), (726, 340)], (120, 82, 50))
    c.polygon([(722, 140), (902, 108), (922, 282), (744, 318)], (214, 228, 226))
    c.ellipse(822, 205, 52, 52, (244, 196, 92))
    c.polygon([(744, 318), (820, 238), (872, 290), (922, 282)], (128, 168, 120))

    # Ground shadows.
    c.ellipse(400, 905, 265, 46, SHADOW, 0.35)
    c.ellipse(770, 880, 215, 40, SHADOW, 0.35)

    # ---- The crime: terracotta pot on its side, mouth facing viewer-left.
    # Soil fan spilling from the mouth toward the cat.
    for (cx, cy, rx, ry, col, a) in [
            (700, 908, 150, 36, SOIL, 0.95), (612, 928, 96, 26, SOIL_DARK, 0.9),
            (790, 884, 96, 24, SOIL, 0.9), (548, 902, 52, 16, SOIL, 0.85),
            (856, 922, 76, 20, SOIL_DARK, 0.85), (668, 872, 70, 18, SOIL, 0.85)]:
        c.ellipse(cx, cy, rx, ry, col, a)
    for (x, y, r) in [(620, 896, 8), (700, 934, 7), (772, 902, 9), (566, 922, 6),
                      (828, 896, 6), (660, 880, 6), (740, 942, 7), (520, 884, 5)]:
        c.ellipse(x, y, r, r * 0.7, SOIL_DARK, 0.9)
    # Soil paw-print trail leading from the pot straight to the suspect.
    for (px, py, s) in [(640, 952, 1.0), (566, 962, 0.9), (496, 950, 0.85)]:
        c.ellipse(px, py, 15 * s, 11 * s, SOIL_DARK, 0.85)
        for (dx, dy) in [(-17, -11), (-6, -16), (6, -15), (16, -9)]:
            c.ellipse(px + dx * s, py + dy * s, 5.5 * s, 7 * s, SOIL_DARK, 0.85)
    # Pot body: tapered trapezoid lying down, rim ellipse at the mouth.
    c.polygon([(668, 742), (884, 778), (884, 884), (668, 902)], TERRA)
    c.polygon([(668, 742), (884, 778), (884, 812), (668, 786)], TERRA_LIGHT, 0.75)
    c.polygon([(668, 862), (884, 848), (884, 884), (668, 902)], TERRA_DARK, 0.8)
    c.ellipse(884, 831, 26, 54, TERRA_DARK)            # base end
    c.ellipse(884, 831, 15, 38, TERRA)
    c.ellipse(668, 822, 34, 84, TERRA_LIGHT)           # rim
    c.ellipse(662, 822, 26, 72, TERRA_DARK)
    c.ellipse(658, 822, 19, 60, SOIL_DARK)             # soil still inside
    c.ellipse(652, 800, 10, 26, SOIL)
    # Crack lines on the pot.
    c.capsule(760, 770, 742, 820, 2.2, TERRA_DARK, 0.8)
    c.capsule(742, 820, 772, 856, 2.2, TERRA_DARK, 0.8)
    # The daisy, flopped out of the mouth and draped over the pot.
    c.capsule(664, 792, 706, 712, 6, LEAF_DARK)
    c.capsule(706, 712, 756, 690, 5, LEAF)
    for (cx, cy, rot) in [(688, 730, -0.9), (724, 700, -0.3), (668, 764, -1.2)]:
        c.ellipse(cx, cy, 32, 13, LEAF, 1.0, 1.6, rot)
    for k in range(8):
        ang = k * math.pi / 4 + 0.3
        c.ellipse(782 + 32 * math.cos(ang), 688 + 32 * math.sin(ang),
                  26, 12, PETAL, 1.0, 1.6, ang)
    c.ellipse(782, 688, 18, 18, CENTRE)
    c.ellipse(782, 688, 10, 10, (214, 150, 40))
    c.ellipse(612, 972, 20, 8, PETAL, 0.95, 1.6, 0.4)  # fallen petals
    c.ellipse(880, 956, 16, 7, PETAL, 0.9, 1.6, -0.5)

    # ---- The suspect: grey tabby, sitting proud, chin up.
    # Tail curled around the front, tip resting near the soil.
    c.capsule(238, 862, 300, 916, 30, FUR_DARK)
    c.capsule(300, 916, 452, 922, 28, FUR)
    c.capsule(452, 922, 540, 900, 24, FUR)
    for x in (330, 392, 452):
        c.capsule(x, 898, x + 6, 940, 7, FUR_DARK, 0.75)
    c.ellipse(548, 898, 26, 20, FUR_LIGHT)             # tail tip
    # Haunches and upright body.
    c.ellipse(268, 800, 92, 118, FUR)
    c.ellipse(512, 800, 88, 112, FUR)
    c.ellipse(392, 690, 152, 218, FUR)
    c.ellipse(392, 726, 104, 168, FUR_LIGHT)           # chest bib
    c.ellipse(392, 770, 78, 120, CREAM)
    # Tabby stripes on the shoulders.
    for (x0, y0, x1, y1) in [(282, 560, 318, 612), (262, 626, 300, 668),
                             (502, 560, 466, 612), (522, 626, 484, 668)]:
        c.capsule(x0, y0, x1, y1, 9, FUR_DARK, 0.65)
    # Front legs: one planted, one raised mid-"I was just stretching".
    c.capsule(338, 760, 332, 896, 30, FUR)
    c.ellipse(330, 902, 42, 20, FUR_LIGHT)
    for dx in (-18, 0, 18):
        c.capsule(330 + dx, 890, 330 + dx, 910, 2.4, FUR_DARK, 0.7)
    c.capsule(452, 742, 528, 806, 29, FUR)             # raised leg
    c.ellipse(544, 818, 40, 30, FUR_LIGHT, 1.0, 1.6, 0.5)
    # Soil paw-print stamped on the raised paw: the evidence.
    c.ellipse(548, 826, 13, 10, SOIL_DARK, 0.95)
    for (dx, dy) in [(-16, -12), (-5, -17), (7, -16), (16, -9)]:
        c.ellipse(548 + dx, 826 + dy, 5.5, 7, SOIL_DARK, 0.95)
    # Head, held high.
    c.polygon([(292, 372), (268, 238), (368, 300)], FUR)      # left ear
    c.polygon([(492, 372), (516, 238), (416, 300)], FUR)      # right ear
    c.polygon([(300, 348), (288, 272), (348, 312)], PINK)
    c.polygon([(484, 348), (496, 272), (436, 312)], PINK)
    c.ellipse(392, 420, 148, 128, FUR)
    c.ellipse(392, 486, 96, 66, FUR_LIGHT)             # muzzle
    # Forehead tabby M.
    for (x0, y0, x1, y1) in [(348, 318, 356, 366), (392, 310, 392, 362),
                             (436, 318, 428, 366)]:
        c.capsule(x0, y0, x1, y1, 8, FUR_DARK, 0.7)
    for (x0, y0, x1, y1) in [(272, 430, 322, 442), (512, 430, 462, 442),
                             (282, 478, 326, 480), (502, 478, 458, 480)]:
        c.capsule(x0, y0, x1, y1, 7, FUR_DARK, 0.55)   # cheek stripes
    # Eyes: huge, green, looking pointedly away from the pot.
    for cx in (330, 454):
        c.ellipse(cx, 424, 34, 38, (250, 250, 246))
        c.ellipse(cx - 13, 420, 24, 30, EYE)
        c.ellipse(cx - 15, 420, 7, 22, PUPIL)
        c.ellipse(cx - 22, 406, 7, 7, (255, 255, 255))
    # Brows raised in innocence.
    c.capsule(296, 372, 360, 360, 6, FUR_DARK, 0.8)
    c.capsule(424, 360, 488, 372, 6, FUR_DARK, 0.8)
    # Nose and a small, unbothered mouth.
    c.polygon([(376, 478), (408, 478), (392, 496)], NOSE)
    c.capsule(392, 496, 392, 508, 3.5, FUR_DARK, 0.8)
    c.capsule(392, 508, 372, 520, 3.5, FUR_DARK, 0.8)
    c.capsule(392, 508, 412, 520, 3.5, FUR_DARK, 0.8)
    # Whiskers.
    for (x0, y0, x1, y1) in [(330, 482, 216, 462), (330, 498, 222, 504),
                             (454, 482, 568, 462), (454, 498, 562, 504)]:
        c.capsule(x0, y0, x1, y1, 2.6, (252, 250, 244), 0.9)
    # One speck of soil on the chin. Case closed.
    c.ellipse(428, 536, 7, 5, SOIL_DARK, 0.9)
    c.ellipse(414, 546, 4, 3, SOIL, 0.9)
    return c


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
    data = draw().png()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert len(data) > 8, "PNG must not be empty"
    assert data[-8:-4] == b"IEND" or b"IEND" in data[-12:], "PNG must end with IEND"
    assert len(data) <= MAX_BYTES, f"PNG is {len(data)} bytes, over the 1 MiB gate"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (1024, 1024), f"PNG is {width}x{height}"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    with open(out, "rb") as fh:
        assert fh.read() == data, "read-back mismatch"
    print(f"wrote {len(data)} bytes ({width}x{height} PNG) to {out}")
    print("sha256", hashlib.sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
