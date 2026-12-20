#!/usr/bin/env python3
"""No Comment: a guilty cat, caught at the scene, drawn from scratch.

Stdlib only. Renders at 2x and box-downsamples for antialiasing, then
writes a 1024x1024 PNG to /output/entry.png (./entry.png if /output
is not available, e.g. a local run).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
px = bytearray(CW * CH * 3)

INK = (59, 35, 20)
CREAM = (255, 243, 214)
WALL = (255, 238, 199)
TILE = (191, 227, 221)
TILE_LINE = (143, 196, 188)
WOOD = (198, 134, 66)
WOOD_D = (164, 104, 46)
ORANGE = (245, 158, 66)
ORANGE_D = (217, 116, 36)
ORANGE_L = (255, 190, 110)
PINK = (244, 143, 160)
RED = (230, 57, 70)
RED_D = (178, 34, 48)
COFFEE = (91, 44, 20)
COFFEE_L = (140, 82, 42)
YELLOW = (255, 210, 63)
WHITE = (255, 252, 245)
SWEAT = (110, 193, 228)
TEAL = (23, 107, 102)


def _set(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        px[i:i + 3] = bytes(c)


def span(y, x0, x1, c, rows=S):
    a = max(0, int(round(x0 * S)))
    b = min(CW - 1, int(round(x1 * S)))
    if b < a:
        return
    row = bytes(c) * (b - a + 1)
    for yy in range(int(round(y * S)), int(round(y * S)) + rows):
        if 0 <= yy < CH:
            i = (yy * CW + a) * 3
            px[i:i + len(row)] = row


def poly(pts, c):
    """Scanline polygon fill; pts in 1024-space."""
    ys = [p[1] for p in pts]
    y0, y1 = int(math.floor(min(ys))), int(math.ceil(max(ys)))
    n = len(pts)
    for kk in range(y0 * S, y1 * S + 1):
        yy = kk / S
        y = yy + 0.5 / S
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i], xs[i + 1], c, rows=1)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(64):
        t = 2 * math.pi * i / 64
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    poly(pts, c)
    return pts


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def line(p, q, w, c):
    dx, dy = q[0] - p[0], q[1] - p[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d * w / 2, dx / d * w / 2
    poly([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
          (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)], c)
    circle(p[0], p[1], w / 2, c)
    circle(q[0], q[1], w / 2, c)


def path(pts, w, c, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        line(a, b, w, c)


def bez(p0, p1, p2, p3, w, c, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    path(pts, w, c)
    return pts


def blob(cx, cy, rx, ry, c, wob=0.16, seed=1.7, rot=0.0):
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(72):
        t = 2 * math.pi * i / 72
        r = 1 + wob * math.sin(3 * t + seed) + wob * 0.6 * math.sin(5 * t + seed * 2)
        x, y = rx * r * math.cos(t), ry * r * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    poly(pts, c)
    return pts


def rrect(x, y, w, h, r, c):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + w - r, y + h - r), (x + r, y + h - r)):
        circle(cx, cy, r, c)


def outline_ellipse(cx, cy, rx, ry, w, c, rot=0.0):
    ellipse(cx, cy, rx + w / 2, ry + w / 2, c, rot)
    return rx, ry


# --- tiny stroke font (unit box, y down) ---------------------------------
GLYPH = {
    "A": [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    "C": [[(.95, .18), (.55, 0), (.12, .22), (0, .5), (.12, .8), (.55, 1), (.95, .84)]],
    "E": [[(.9, 0), (0, 0), (0, 1), (.9, 1)], [(0, .5), (.72, .5)]],
    "I": [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    "K": [[(0, 0), (0, 1)], [(.9, 0), (.05, .55)], [(.3, .42), (.95, 1)]],
    "L": [[(0, 0), (0, 1), (.9, 1)]],
    "M": [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "O": [[(.5, 0), (.92, .14), (1, .5), (.92, .86), (.5, 1), (.08, .86), (0, .5), (.08, .14), (.5, 0)]],
    "R": [[(0, 1), (0, 0), (.68, 0), (.95, .22), (.68, .48), (0, .48)], [(.5, .48), (.98, 1)]],
    "S": [[(.92, .14), (.5, 0), (.1, .16), (.06, .42), (.5, .56), (.92, .66), (.9, .88), (.5, 1), (.08, .88)]],
    "T": [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    "W": [[(0, 0), (.22, 1), (.5, .3), (.78, 1), (1, 0)]],
    "Y": [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    ".": [[(.5, .92), (.52, .92)]],
    "1": [[(.25, .22), (.55, 0), (.55, 1)], [(.25, 1), (.85, 1)]],
    "2": [[(.08, .2), (.45, 0), (.9, .18), (.9, .45), (.05, 1), (.95, 1)]],
    "3": [[(.08, .12), (.55, 0), (.9, .2), (.6, .48), (.92, .68), (.6, 1), (.08, .9)]],
    " ": [],
}


def text(s, cx, cy, size, c, w=None, rot=0.0, spacing=0.72):
    w = w or size * 0.17
    total = size * spacing * len(s)
    x = cx - total / 2
    ca, sa = math.cos(rot), math.sin(rot)
    for ch in s:
        for stroke in GLYPH.get(ch, []):
            pts = []
            for gx, gy in stroke:
                lx = x + gx * size * 0.62
                ly = cy - size / 2 + gy * size
                dx, dy = lx - cx, ly - cy
                pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
            if len(pts) == 1:
                circle(pts[0][0], pts[0][1], w * 0.7, c)
            else:
                path(pts, w, c)
        x += size * spacing


def pawprint(cx, cy, scale, rot, c):
    ca, sa = math.cos(rot), math.sin(rot)

    def at(dx, dy):
        return cx + (dx * ca - dy * sa) * scale, cy + (dx * sa + dy * ca) * scale
    x, y = at(0, 8)
    ellipse(x, y, 17 * scale, 13 * scale, c, rot)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        x, y = at(dx, dy)
        ellipse(x, y, 7 * scale, 9 * scale, c, rot)


def evidence_tent(cx, cy, num):
    poly([(cx, cy - 58), (cx + 34, cy), (cx + 48, cy - 8), (cx + 14, cy - 62)],
         (232, 178, 32))
    poly([(cx - 34, cy), (cx, cy - 58), (cx + 34, cy)], YELLOW)
    path([(cx - 34, cy), (cx, cy - 58), (cx + 34, cy), (cx - 34, cy)], 5, INK)
    text(num, cx, cy - 19, 34, INK, w=6)


def draw():
    # room: wall, tile band, table
    rrect(-10, -10, 1044, 660, 1, WALL)
    rrect(-10, 470, 1044, 190, 1, TILE)
    for x in range(0, 1025, 128):
        line((x, 470), (x, 660), 4, TILE_LINE)
    line((-10, 565), (1034, 565), 4, TILE_LINE)
    line((-10, 470), (1034, 470), 7, TEAL)
    rrect(-10, 650, 1044, 384, 1, WOOD)
    line((-10, 650), (1034, 650), 10, WOOD_D)
    for y, off in ((730, 0), (815, 90), (900, 30)):
        line((-10, y), (1034, y), 5, WOOD_D)
        for x in range(off, 1025, 340):
            line((x, y), (x, y + 82), 4, WOOD_D)

    # crooked picture on the wall: knocked askew, like everything else
    cx, cy, rot = 845, 235, 0.14
    ca, sa = math.cos(rot), math.sin(rot)

    def rp(dx, dy):
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca
    poly([rp(-105, -80), rp(105, -80), rp(105, 80), rp(-105, 80)], TEAL)
    poly([rp(-88, -63), rp(88, -63), rp(88, 63), rp(-88, 63)], (214, 240, 244))
    x, y = rp(38, -28)
    circle(x, y, 24, YELLOW)
    poly([rp(-88, 63), rp(-30, -8), rp(18, 63)], (120, 190, 130))
    poly([rp(-8, 63), rp(45, 2), rp(88, 63)], (86, 160, 104))

    # coffee puddle first: it is the whole case for the prosecution
    blob(745, 845, 215, 52, COFFEE, wob=0.13, seed=0.6)
    blob(700, 838, 150, 34, COFFEE_L, wob=0.18, seed=2.4)
    blob(560, 868, 80, 24, COFFEE, wob=0.2, seed=4.1)
    for x, y, r in ((512, 830, 9), (905, 812, 11), (948, 858, 8),
                    (640, 800, 7), (855, 895, 9), (985, 820, 6)):
        circle(x, y, r, COFFEE)
    # pawprints leading away from the scene, straight to the suspect
    pawprint(612, 838, 0.85, -1.25, COFFEE)
    pawprint(540, 872, 0.8, -1.05, COFFEE)
    pawprint(472, 845, 0.75, -1.35, COFFEE)

    # tail, puffed up, curling round the left with a coffee droplet on it
    bez((225, 800), (95, 790), (70, 620), (150, 540), 74, INK)
    bez((225, 800), (95, 790), (70, 620), (150, 540), 58, ORANGE)
    for t, (x, y) in enumerate(((112, 700), (105, 628), (132, 565))):
        line((x - 24, y + 8), (x + 22, y - 10), 15, ORANGE_D)
    circle(150, 528, 13, COFFEE)
    bez((150, 535), (148, 552), (150, 560), (150, 574), 7, COFFEE)

    # body: sitting bolt upright, the posture of the innocent
    ellipse(398, 712, 238, 262, INK)
    ellipse(398, 712, 226, 250, ORANGE)
    ellipse(398, 762, 138, 178, CREAM)          # belly
    # coffee splatter on the belly: the suspect is wearing the evidence
    for x, y, r in ((462, 700, 15), (492, 742, 9), (438, 748, 7),
                    (478, 676, 6), (420, 712, 5)):
        circle(x, y, r, COFFEE)
    for dx in (-185, 185):                       # haunches
        ellipse(398 + dx, 815, 86, 105, INK)
        ellipse(398 + dx, 815, 75, 94, ORANGE)
    for dx in (-150, 150):                       # hind paws
        ellipse(398 + dx, 902, 82, 40, INK)
        ellipse(398 + dx, 902, 72, 31, ORANGE_L)
        for t in (-26, 0, 26):
            line((398 + dx + t, 884), (398 + dx + t, 904), 5, INK)
    for x, y, r in ((255, 640, .5), (545, 655, -.5), (240, 740, .7), (560, 745, -.7)):
        line((x - 34 * math.cos(r), y - 34 * math.sin(r)),
             (x + 34 * math.cos(r), y + 34 * math.sin(r)), 17, ORANGE_D)

    # right arm, still touching the mug. Nobody told it to let go.
    bez((545, 650), (645, 655), (700, 672), (735, 695), 86, INK)
    bez((545, 650), (645, 655), (700, 672), (735, 695), 68, ORANGE)
    line((630, 648), (648, 688), 15, ORANGE_D)

    # ears, flattened sideways and drooping: aeroplane ears, full guilt
    poly([(286, 246), (66, 352), (182, 478), (292, 424)], INK)
    poly([(278, 266), (94, 356), (190, 454), (282, 406)], ORANGE)
    poly([(260, 302), (138, 364), (200, 428), (264, 390)], PINK)
    poly([(512, 246), (732, 352), (616, 478), (506, 424)], INK)
    poly([(520, 266), (704, 356), (608, 454), (516, 406)], ORANGE)
    poly([(538, 302), (660, 364), (598, 428), (534, 390)], PINK)

    # head
    ellipse(399, 388, 238, 202, INK)
    ellipse(399, 388, 226, 190, ORANGE)
    ellipse(270, 470, 92, 72, ORANGE_L)          # cheeks
    ellipse(528, 470, 92, 72, ORANGE_L)
    for dx, dy in ((-70, -168), (0, -178), (70, -168)):   # forehead stripes
        line((399 + dx, 388 + dy), (399 + dx * 0.8, 388 + dy + 52), 17, ORANGE_D)
    ellipse(399, 492, 118, 78, CREAM)            # muzzle

    # eyes: enormous, and looking anywhere but at the mug
    for ex in (312, 486):
        ellipse(ex, 392, 66, 76, INK)
        ellipse(ex, 392, 57, 67, WHITE)
        circle(ex - 30, 362, 27, INK)            # pupils fled up-left
        circle(ex - 39, 352, 9, WHITE)
        bez((ex - 58, 348), (ex - 20, 318), (ex + 30, 314), (ex + 58, 344),
            11, INK)                             # upper lids
    # brows, raised in the middle: the universal guilty semaphore
    bez((252, 292), (292, 262), (338, 258), (368, 284), 13, INK)
    bez((546, 292), (506, 262), (460, 258), (430, 284), 13, INK)

    # nose and a mouth doing a very bad job of whistling
    poly([(374, 462), (424, 462), (399, 492)], INK)
    poly([(380, 466), (418, 466), (399, 488)], PINK)
    pts = [(399 + i * 9 - 54, 522 + 9 * math.sin(i * 1.7)) for i in range(13)]
    path(pts, 8, INK)
    poly([(428, 516), (444, 516), (436, 542)], WHITE)   # one nervous fang
    path([(428, 516), (436, 542), (444, 516)], 4, INK)
    for sx in (-1, 1):                           # drooping whiskers
        for i, dy in enumerate((-16, 6, 28)):
            bez((399 + sx * 92, 486 + dy), (399 + sx * 180, 478 + dy * 1.6),
                (399 + sx * 250, 500 + dy * 2.2), (399 + sx * 292, 540 + dy * 2.6),
                5, INK)
    ellipse(252, 500, 34, 19, PINK)              # caught-red-cheeked
    ellipse(546, 500, 34, 19, PINK)

    # sweat: the body confesses what the mouth will not
    for x, y, r, rot in ((150, 252, 20, -.5), (104, 470, 16, -.9),
                         (650, 252, 20, .5), (696, 470, 16, .9), (399, 162, 17, 0)):
        ellipse(x, y, r * .62, r, SWEAT, rot)
        circle(x - r * .2, y - r * .3, r * .22, WHITE)

    # left paw raised to the camera: talk to the paw
    bez((268, 640), (190, 600), (158, 540), (162, 478), 88, INK)
    bez((268, 640), (190, 600), (158, 540), (162, 478), 70, ORANGE)
    ellipse(166, 432, 76, 88, INK)
    ellipse(166, 432, 65, 77, ORANGE_L)
    ellipse(166, 462, 34, 28, PINK)              # main pad
    for dx, dy in ((-42, 398), (-15, 382), (15, 382), (42, 398)):
        ellipse(166 + dx, dy, 15, 19, PINK)      # toe beans

    # the mug, knocked clean over: mouth toward the cat, base to the
    # right, handle looped up off its side, coffee still pouring out
    bez((818, 688), (800, 606), (896, 596), (902, 682), 34, INK)
    bez((818, 688), (800, 606), (896, 596), (902, 682), 19, RED)
    poly([(676, 692), (888, 656), (916, 798), (700, 838)], INK)
    poly([(688, 700), (880, 666), (904, 790), (708, 826)], RED)
    poly([(696, 756), (896, 720), (904, 762), (702, 800)], WHITE)
    ellipse(896, 728, 30, 72, INK, rot=-0.1)     # the mug's base
    ellipse(896, 728, 21, 62, RED_D, rot=-0.1)
    ellipse(690, 764, 46, 74, INK, rot=0.1)      # open mouth, facing us
    ellipse(690, 764, 37, 65, WHITE, rot=0.1)
    ellipse(692, 776, 29, 53, COFFEE, rot=0.1)
    # last of the coffee dribbling from the lip into the puddle
    bez((668, 812), (656, 838), (660, 852), (668, 866), 13, COFFEE)
    circle(668, 872, 10, COFFEE)
    # the incriminating paw, draped over the top of the mug, dripping
    ellipse(748, 700, 56, 42, INK, rot=0.25)
    ellipse(748, 700, 46, 33, ORANGE, rot=0.25)
    for dx in (-26, 0, 26):
        line((748 + dx, 676), (748 + dx + 6, 698), 5, INK)
    circle(724, 744, 11, COFFEE)
    bez((724, 750), (722, 770), (724, 782), (724, 796), 8, COFFEE)
    # one steam curl off the puddle's far edge: it went over seconds ago
    bez((952, 800), (932, 764), (970, 736), (952, 700), 10, WHITE)
    bez((952, 800), (932, 764), (970, 736), (952, 700), 4, TILE_LINE)

    # pawprints in front, leading from the puddle to the suspect
    pawprint(604, 878, 0.85, -1.2, COFFEE)
    pawprint(452, 902, 0.7, -1.0, COFFEE)
    # evidence markers: 1 the mug, 2 the pawprint, 3 the suspect
    evidence_tent(946, 892, "1")
    evidence_tent(668, 930, "2")
    evidence_tent(92, 922, "3")

    # crime-scene tape across the top
    poly([(-20, 66), (1044, 6), (1044, 78), (-20, 138)], YELLOW)
    path([(-20, 66), (1044, 6)], 6, INK)
    path([(-20, 138), (1044, 78)], 6, INK)
    text("CRIME SCENE", 262, 82, 46, INK, rot=-0.056)
    text("CRIME SCENE", 762, 54, 46, INK, rot=-0.056)

    # the statement, in full
    rrect(212, 922, 600, 84, 42, INK)
    text("NO COMMENT.", 512, 965, 62, CREAM)


def save(path):
    out = bytearray()
    for y in range(H):
        out.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            n = S * S
            out += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(out), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    try:
        os.makedirs("/output", exist_ok=True)
        save("/output/entry.png")
    except OSError:
        save("entry.png")


if __name__ == "__main__":
    main()
