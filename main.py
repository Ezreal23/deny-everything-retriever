#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

One 1024x1024 editorial-cartoon frame: a golden retriever sits
proudly upright in the burst centre cushion of a teal sofa, chest
out and chin up, eyes sliding sideways with smug innocence while
white stuffing drifts over the arms, the floor and its own head.
Pure-stdlib rasterizer (shapes at 2x supersampling, box-downsampled,
PNG via zlib+struct).  Deterministic: fixed seed, no network, no
external assets.  Honors MAKEFUN_OUTPUT_DIR (default /output).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

# limited punchy palette
WALL_T = (253, 232, 196)
WALL_B = (246, 205, 158)
FLOOR = (176, 112, 66)
FLOOR_D = (138, 84, 46)
RUG = (214, 92, 74)
RUG_D = (178, 68, 56)
TEAL = (38, 140, 148)
TEAL_D = (24, 102, 112)
TEAL_L = (86, 182, 184)
TEAL_XL = (128, 210, 206)
GOLD = (238, 170, 72)
GOLD_D = (205, 128, 42)
GOLD_L = (252, 205, 116)
CREAM = (255, 240, 205)
FLUFF = (255, 253, 248)
FLUFF_S = (216, 226, 232)
INK = (52, 38, 34)
NOSE = (62, 42, 40)
PINK = (244, 150, 128)
RED = (216, 76, 62)


def _blend(x, y, rgb, a):
    i = (y * SW + x) * 3
    if a >= 1.0:
        buf[i], buf[i + 1], buf[i + 2] = rgb
    elif a > 0.0:
        buf[i] = int(buf[i] * (1 - a) + rgb[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + rgb[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + rgb[2] * a)


def _bbox(x0, y0, x1, y1):
    return (max(0, int(math.floor(x0 * SS))), max(0, int(math.floor(y0 * SS))),
            min(SW - 1, int(math.ceil(x1 * SS))), min(SH - 1, int(math.ceil(y1 * SS))))


def rect(x0, y0, x1, y1, rgb, a=1.0):
    ax, ay, bx, by = _bbox(x0, y0, x1, y1)
    if a >= 1.0:
        row = bytes(rgb) * (bx - ax + 1)
        for y in range(ay, by + 1):
            i = (y * SW + ax) * 3
            buf[i:i + len(row)] = row
    else:
        for y in range(ay, by + 1):
            for x in range(ax, bx + 1):
                _blend(x, y, rgb, a)


def vgrad(x0, y0, x1, y1, top, bot):
    ax, ay, bx, by = _bbox(x0, y0, x1, y1)
    for y in range(ay, by + 1):
        t = (y - ay) / max(1, by - ay)
        rgb = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        row = bytes(rgb) * (bx - ax + 1)
        i = (y * SW + ax) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, rgb, rot=0.0, a=1.0):
    r = max(rx, ry)
    ax, ay, bx, by = _bbox(cx - r, cy - r, cx + r, cy + r)
    c, s = math.cos(rot), math.sin(rot)
    if a >= 1.0:
        # solve ((px*c+py*s)/rx)^2 + ((-px*s+py*c)/ry)^2 <= 1 per row
        A = (c / rx) ** 2 + (s / ry) ** 2
        row = bytes(rgb)
        for y in range(ay, by + 1):
            py = (y + 0.5) / SS - cy
            B = 2 * py * c * s * (1 / rx ** 2 - 1 / ry ** 2)
            C = (py * s / rx) ** 2 + (py * c / ry) ** 2 - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = max(ax, int(math.ceil((cx + (-B - sq) / (2 * A)) * SS - 0.5)))
            x1 = min(bx, int(math.floor((cx + (-B + sq) / (2 * A)) * SS - 0.5)))
            if x1 < x0:
                continue
            i = (y * SW + x0) * 3
            buf[i:i + (x1 - x0 + 1) * 3] = row * (x1 - x0 + 1)
        return
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS - cy
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS - cx
            u = (px * c + py * s) / rx
            v = (-px * s + py * c) / ry
            if u * u + v * v <= 1.0:
                _blend(x, y, rgb, a)


def circle(cx, cy, r, rgb, a=1.0):
    ellipse(cx, cy, r, r, rgb, a=a)


def oellipse(cx, cy, rx, ry, rgb, rot=0.0, ow=7.0, a=1.0):
    """Ellipse with a bold ink outline."""
    ellipse(cx, cy, rx + ow, ry + ow, INK, rot=rot)
    ellipse(cx, cy, rx, ry, rgb, rot=rot, a=a)


def rrect(cx, cy, hw, hh, rad, rgb, rot=0.0, a=1.0):
    r = math.hypot(hw, hh)
    ax, ay, bx, by = _bbox(cx - r, cy - r, cx + r, cy + r)
    c, s = math.cos(rot), math.sin(rot)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS - cy
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS - cx
            u = abs(px * c + py * s) - (hw - rad)
            v = abs(-px * s + py * c) - (hh - rad)
            if math.hypot(max(u, 0.0), max(v, 0.0)) + min(max(u, v), 0.0) <= rad:
                if a >= 1.0:
                    i = (y * SW + x) * 3
                    buf[i], buf[i + 1], buf[i + 2] = rgb
                else:
                    _blend(x, y, rgb, a)


def orrect(cx, cy, hw, hh, rad, rgb, rot=0.0, ow=7.0):
    rrect(cx, cy, hw + ow, hh + ow, rad + ow, INK, rot=rot)
    rrect(cx, cy, hw, hh, rad, rgb, rot=rot)


def capsule(x0, y0, x1, y1, rad, rgb, a=1.0):
    ax, ay, bx, by = _bbox(min(x0, x1) - rad, min(y0, y1) - rad,
                           max(x0, x1) + rad, max(y0, y1) + rad)
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1.0
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
            if math.hypot(px - (x0 + t * dx), py - (y0 + t * dy)) <= rad:
                if a >= 1.0:
                    i = (y * SW + x) * 3
                    buf[i], buf[i + 1], buf[i + 2] = rgb
                else:
                    _blend(x, y, rgb, a)


def ocapsule(x0, y0, x1, y1, rad, rgb, ow=6.0):
    capsule(x0, y0, x1, y1, rad + ow, INK)
    capsule(x0, y0, x1, y1, rad, rgb)


def poly(pts, rgb, a=1.0):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax, ay, bx, by = _bbox(min(xs), min(ys), max(xs), max(ys))
    n = len(pts)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS
            inside = False
            j = n - 1
            for i in range(n):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                _blend(x, y, rgb, a)


def opoly(pts, rgb, ow=6.0):
    poly(pts, rgb)
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        capsule(x0, y0, x1, y1, ow / 2, INK)


def arc(cx, cy, rx, ry, thick, a0, a1, rgb, a=1.0):
    r = max(rx, ry) + thick
    ax, ay, bx, by = _bbox(cx - r, cy - r, cx + r, cy + r)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS - cy
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS - cx
            d = math.hypot(px / rx, py / ry)
            if abs(d - 1.0) * min(rx, ry) <= thick:
                ang = math.atan2(py / ry, px / rx)
                if a0 <= ang <= a1:
                    _blend(x, y, rgb, a)


class Rng:
    def __init__(self, seed):
        self.s = seed

    def next(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF

    def rng(self, lo, hi):
        return lo + self.next() * (hi - lo)


def puff(cx, cy, r, seed_off=0):
    """One cloud of cushion stuffing: shaded base, white lobes, ink hint."""
    lobes = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.16, 0.7),
             (-0.3, -0.42, 0.62), (0.34, -0.4, 0.6), (0, 0.34, 0.72)]
    for dx, dy, s in lobes:
        circle(cx + dx * r, cy + dy * r + r * 0.14, r * s, FLUFF_S)
    for dx, dy, s in lobes:
        circle(cx + dx * r, cy + dy * r, r * s, FLUFF)
    # fibrous strands so it reads as cushion stuffing, not foam
    for (dx, dy, ln, ang) in [(-0.4, 0.05, 0.42, 0.45), (0.12, -0.3, 0.45, -0.35),
                              (0.38, 0.3, 0.4, 0.25)]:
        x0 = cx + dx * r
        y0 = cy + dy * r
        capsule(x0, y0, x0 + math.cos(ang) * ln * r,
                y0 + math.sin(ang) * ln * r * 0.45, max(1.6, r * 0.045),
                (205, 214, 222), a=0.65)
    arc(cx - r * 0.25, cy + r * 0.05, r * 0.42, r * 0.3, 2.6,
        math.pi * 0.15, math.pi * 0.75, FLUFF_S)


def draw():
    rng = Rng(20261218)
    cx = 512

    # ---------- room: warm wall, crooked picture, floor, rug ----------
    vgrad(0, 0, W, 800, WALL_T, WALL_B)
    # crooked picture (knocked askew by the incident), left
    orrect(168, 168, 104, 82, 8, (255, 248, 230), rot=-0.14, ow=6)
    rrect(168, 168, 88, 66, 6, (168, 216, 220), rot=-0.14)
    circle(128, 138, 24, (255, 206, 92))                     # painted sun
    poly([(92, 216), (168, 150), (238, 222)], (110, 178, 140))
    # small straight picture, right, for contrast
    orrect(862, 152, 76, 60, 8, (255, 248, 230), ow=6)
    rrect(862, 152, 61, 45, 6, (250, 220, 190))
    ellipse(862, 160, 30, 18, RED)                           # painted ball
    capsule(838, 138, 886, 182, 5, (255, 248, 230))
    # floor + rug
    vgrad(0, 796, W, H, FLOOR, FLOOR_D)
    rect(0, 796, W, 808, FLOOR_D)
    for gy in range(846, 1024, 44):
        rect(0, gy, W, gy + 3, FLOOR_D, a=0.4)
    ellipse(cx, 942, 430, 76, INK)
    ellipse(cx, 938, 424, 72, RUG)
    ellipse(cx, 938, 356, 54, RUG_D)
    ellipse(cx, 938, 300, 42, RUG)

    # ---------- sofa: back, cushions, arms, base ----------
    ellipse(cx, 872, 470, 46, (90, 52, 30), a=0.35)          # shadow
    # legs
    for lx in (128, 896):
        poly([(lx - 20, 806), (lx + 20, 806), (lx + 12, 872), (lx - 12, 872)], FLOOR_D)
    # backrest shell
    orrect(cx, 512, 442, 216, 74, TEAL_D, ow=8)
    # three back cushions (centre one mostly hidden by the dog)
    for bx in (252, 512, 772):
        orrect(bx, 478, 126, 150, 46, TEAL, ow=6)
        ellipse(bx - 44, 412, 62, 40, TEAL_L, a=0.55)
        circle(bx, 478, 9, TEAL_D)                           # button
    # seat base
    orrect(cx, 742, 442, 96, 40, TEAL_D, ow=8)
    # intact side seat cushions, slightly squashed
    orrect(258, 690, 128, 58, 34, TEAL_L, rot=0.03, ow=6)
    orrect(766, 690, 128, 58, 34, TEAL_L, rot=-0.03, ow=6)
    ellipse(222, 664, 66, 22, TEAL_XL, a=0.7)
    ellipse(802, 664, 66, 22, TEAL_XL, a=0.7)
    # burst centre cushion: dark torn cavity behind the dog
    ellipse(cx, 706, 168, 76, INK)
    ellipse(cx, 700, 158, 68, (18, 70, 78))

    # ---------- dog body, sitting proudly upright ----------
    # haunches spread either side of the burst cushion
    oellipse(cx - 148, 700, 92, 82, GOLD, rot=0.35, ow=7)
    oellipse(cx + 148, 700, 92, 82, GOLD, rot=-0.35, ow=7)
    ellipse(cx - 168, 726, 52, 40, GOLD_L, rot=0.35, a=0.8)
    ellipse(cx + 168, 726, 52, 40, GOLD_L, rot=-0.35, a=0.8)
    # torso: chest out
    oellipse(cx, 556, 158, 196, GOLD, ow=8)
    ellipse(cx - 62, 452, 74, 104, GOLD_L, a=0.65)           # sheen
    # cream chest ruff, big and proud
    for (px, py, pr) in [(cx, 486, 92), (cx - 58, 540, 66), (cx + 58, 540, 66),
                         (cx, 592, 74), (cx - 40, 636, 52), (cx + 40, 636, 52)]:
        circle(px, py, pr, CREAM)
    arc(cx, 520, 86, 118, 4, math.pi * 0.2, math.pi * 0.8, GOLD_D, a=0.5)
    # front legs planted straight down, paws in the fluff
    ocapsule(cx - 82, 596, cx - 88, 756, 40, GOLD, ow=7)
    ocapsule(cx + 82, 596, cx + 88, 756, 40, GOLD, ow=7)
    ellipse(cx - 92, 664, 22, 62, GOLD_L, a=0.7)
    ellipse(cx + 76, 664, 22, 62, GOLD_L, a=0.7)
    oellipse(cx - 90, 762, 56, 32, GOLD_L, ow=6)             # paws
    oellipse(cx + 90, 762, 56, 32, GOLD_L, ow=6)
    for px in (cx - 90, cx + 90):                           # toe lines
        for dx in (-20, 0, 20):
            capsule(px + dx, 744, px + dx, 772, 3.5, GOLD_D)
    # hind paws poking out sideways
    oellipse(cx - 238, 776, 58, 30, GOLD_L, rot=0.15, ow=6)
    oellipse(cx + 238, 776, 58, 30, GOLD_L, rot=-0.15, ow=6)
    for px in (cx - 238, cx + 238):
        for dx in (-20, 0, 20):
            capsule(px + dx, 760, px + dx, 786, 3.5, GOLD_D)

    # ---------- burst cushion: torn flaps + fluff mound round hips --
    # the two halves of the centre cushion, split and peeled outward:
    # thick jagged wedges, teal outside, only a sliver of lining
    opoly([(cx - 70, 662), (cx - 196, 612), (cx - 176, 652), (cx - 262, 656),
           (cx - 206, 696), (cx - 272, 724), (cx - 168, 756), (cx - 78, 742)],
          TEAL, ow=8)
    opoly([(cx + 70, 662), (cx + 196, 612), (cx + 176, 652), (cx + 262, 656),
           (cx + 206, 696), (cx + 272, 724), (cx + 168, 756), (cx + 78, 742)],
          TEAL, ow=8)
    poly([(cx - 86, 668), (cx - 188, 632), (cx - 172, 658), (cx - 226, 664),
          (cx - 188, 694), (cx - 104, 716)], (250, 240, 214))
    poly([(cx + 86, 668), (cx + 188, 632), (cx + 172, 658), (cx + 226, 664),
          (cx + 188, 694), (cx + 104, 716)], (250, 240, 214))
    ellipse(cx - 196, 700, 52, 30, TEAL_L, rot=0.4, a=0.6)
    ellipse(cx + 196, 700, 52, 30, TEAL_L, rot=-0.4, a=0.6)
    # ripped stitching along the torn seams
    for sx in (-1, 1):
        for t in range(7):
            u = t / 6
            px = cx + sx * (96 + u * 128)
            py = 652 - u * 26 + (14 if t % 2 else -6)
            capsule(px, py, px + sx * 16, py + 8, 3.5, (250, 240, 214))
    # a loose spring poking out of the wreckage
    for t in range(30):
        u = t / 29
        circle(cx - 238 + math.sin(u * 12.0) * 13, 668 - u * 86, 5.5, (120, 130, 138))
    circle(cx - 238, 576, 11, (120, 130, 138))
    # fluff mound the dog is enthroned in (kept low so paws show)
    for (px, py, pr) in [(cx - 176, 742, 46), (cx + 176, 742, 46),
                         (cx - 98, 768, 50), (cx + 98, 768, 50),
                         (cx, 788, 54), (cx - 206, 782, 38), (cx + 206, 782, 38),
                         (cx - 34, 742, 40), (cx + 40, 740, 38)]:
        puff(px, py, pr)
    # front paws planted proudly ON TOP of the stuffing
    oellipse(cx - 90, 752, 56, 32, GOLD_L, ow=6)
    oellipse(cx + 90, 752, 56, 32, GOLD_L, ow=6)
    for px in (cx - 90, cx + 90):
        for dx in (-20, 0, 20):
            capsule(px + dx, 734, px + dx, 762, 3.5, GOLD_D)
    puff(cx, 800, 34)
    puff(cx - 152, 796, 30)
    puff(cx + 152, 796, 30)

    # ---------- head: chin up, smug innocence ----------
    # floppy ears behind the skull
    oellipse(cx - 152, 330, 58, 118, GOLD_D, rot=0.28, ow=7)
    oellipse(cx + 152, 330, 58, 118, GOLD_D, rot=-0.28, ow=7)
    ellipse(cx - 162, 368, 30, 76, (178, 104, 34), rot=0.28)
    ellipse(cx + 162, 368, 30, 76, (178, 104, 34), rot=-0.28)
    # skull
    oellipse(cx, 302, 156, 138, GOLD, ow=8)
    ellipse(cx - 58, 222, 76, 46, GOLD_L, a=0.75)            # crown sheen
    # cheek ruff
    for (px, py, pr) in [(cx - 128, 386, 48), (cx + 128, 386, 48),
                         (cx - 84, 424, 44), (cx + 84, 424, 44)]:
        circle(px, py, pr, GOLD)
    arc(cx - 128, 392, 44, 40, 5, math.pi * 0.25, math.pi * 0.95, INK, a=0.0)
    # muzzle, lifted proudly
    oellipse(cx, 386, 92, 66, CREAM, ow=6)
    ellipse(cx, 356, 62, 30, (255, 248, 226))
    # nose
    oellipse(cx, 348, 36, 26, NOSE, ow=5)
    ellipse(cx - 12, 340, 13, 8, (255, 255, 255), a=0.75)
    capsule(cx, 372, cx, 392, 5, INK)
    # one smug smirk curling up to the right, tongue tip of pure cheek
    arc(cx + 6, 388, 52, 34, 7, math.pi * 0.18, math.pi * 0.86, INK)
    circle(cx + 56, 408, 6.5, INK)                           # smirk dimple
    ellipse(cx + 34, 424, 17, 11, PINK, rot=0.3)             # tongue tip
    arc(cx + 34, 420, 17, 11, 3.5, math.pi * 0.1, math.pi * 0.9, INK, a=0.6)
    # rosy cheeks
    ellipse(cx - 112, 366, 30, 17, PINK, a=0.55)
    ellipse(cx + 112, 366, 30, 17, PINK, a=0.55)
    # eyes squeezed shut in blissful denial: happy upturned arcs
    arc(cx - 74, 306, 38, 30, 9, -math.pi * 0.92, -math.pi * 0.08, INK)
    arc(cx + 74, 306, 38, 30, 9, -math.pi * 0.92, -math.pi * 0.08, INK)
    # raised brows, all innocence
    arc(cx - 74, 258, 42, 22, 8, -math.pi * 0.82, -math.pi * 0.18, GOLD_D)
    arc(cx + 74, 258, 42, 22, 8, -math.pi * 0.82, -math.pi * 0.18, GOLD_D)
    # forehead wrinkles of exaggerated innocence
    arc(cx, 222, 54, 20, 4.5, -math.pi * 0.78, -math.pi * 0.22, GOLD_D, a=0.7)

    # ---------- arms of the sofa (front, framing the scene) ----------
    for ax in (100, 924):
        orrect(ax, 610, 76, 182, 60, TEAL, ow=8)
        ellipse(ax, 462, 62, 36, TEAL_L)
        ellipse(ax - 26, 576, 30, 104, TEAL_L, a=0.45)
        circle(ax, 652, 10, TEAL_D)
    # tail thumping beside the right haunch: tapered curve, tip up
    tail_pts = [(688, 742), (748, 736), (798, 712), (832, 676), (846, 632)]
    for i in range(len(tail_pts) - 1):
        (x0, y0), (x1, y1) = tail_pts[i], tail_pts[i + 1]
        for t in range(9):
            u = t / 8
            px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            rr = 40 - 16 * ((i + u) / (len(tail_pts) - 1))
            circle(px, py, rr + 6, INK)
    for i in range(len(tail_pts) - 1):
        (x0, y0), (x1, y1) = tail_pts[i], tail_pts[i + 1]
        for t in range(9):
            u = t / 8
            px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            rr = 40 - 16 * ((i + u) / (len(tail_pts) - 1))
            circle(px, py, rr, GOLD)
            circle(px - rr * 0.3, py - rr * 0.35, rr * 0.55, GOLD_L, a=0.65)
    ellipse(850, 618, 26, 40, GOLD_L, rot=0.35)              # feathery tip
    for i, rr in enumerate((34, 56)):                       # thump ticks
        arc(862, 640, rr, rr * 0.75, 5, -1.25, -0.35, INK, a=0.75 - i * 0.2)
    # piping along the base
    capsule(150, 820, 874, 820, 5, TEAL_L, a=0.8)

    # ---------- fluff everywhere: air, arms, floor, on the dog ----
    # drifting in the air, denser near the burst
    air = [(300, 300, 30), (724, 268, 34), (196, 452, 26), (836, 430, 28),
           (392, 168, 24), (648, 140, 26), (120, 620, 24), (904, 610, 22),
           (262, 560, 20), (770, 540, 22), (452, 96, 18), (580, 84, 16),
           (168, 330, 18), (866, 316, 18), (340, 470, 18), (694, 452, 18)]
    for px, py, pr in air:
        puff(px, py, pr)
    # settled on the armrests
    puff(98, 446, 38)
    puff(150, 478, 26)
    puff(926, 442, 40)
    puff(874, 476, 25)
    # on the intact cushions
    puff(240, 636, 34)
    puff(792, 632, 36)
    puff(318, 668, 24)
    # floor piles spilling off the sofa
    for (px, py, pr) in [(210, 892, 42), (352, 924, 48), (512, 940, 52),
                         (676, 922, 46), (822, 890, 40), (132, 940, 32),
                         (898, 942, 34), (436, 884, 32), (600, 880, 34)]:
        puff(px, py, pr)
    # small stray bits scattered by the blast (fixed seed)
    for _ in range(46):
        px = rng.rng(40, 984)
        py = rng.rng(60, 980)
        if abs(px - cx) < 190 and 160 < py < 470:
            continue                                          # keep the face clear
        puff(px, py, rng.rng(7, 15))
    # the incriminating tuft on the dog's head + one on its shoulder
    puff(cx + 58, 176, 34)
    puff(cx + 16, 162, 22)
    puff(cx + 148, 500, 30)
    puff(cx - 150, 648, 24)


def downsample_and_write(path):
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i00 = ((y * SS) * SW + x * SS) * 3
            for c in range(3):
                out[(y * W + x) * 3 + c] = (
                    buf[i00 + c] + buf[i00 + 3 + c] +
                    buf[i00 + SW * 3 + c] + buf[i00 + SW * 3 + 3 + c]) // 4
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += out[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    n = downsample_and_write(path)
    print(f"wrote {path} {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()
