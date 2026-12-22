"""
Sunflowers for Maya
===================
A bouquet drawn entirely with Python and maths. There are no photos, no 3D models
and no video editor: every petal is a curve, and every curve is covered in tiny
letters that spell "i love you maya" over and over.

    pip install -r requirements.txt      (ffmpeg must be installed too)
    python music.py                      writes music.wav
    python sunflowers.py                 writes sunflowers-for-maya.mp4
    python sunflowers.py --still 20      writes one frame, for a quick look
"""
import argparse
import math
import subprocess
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H, FPS, DURATION = 1080, 1920, 30, 27.0
SCALE, CX, CY, CAM = 335.0, W / 2, 655.0, 6.5     # 1 world unit = 335 px at z = 0
DOME = np.array([0.0, 0.62, 0.0])                 # centre of the ball of flowers
rng = np.random.default_rng(14)

# ---- timeline, in seconds (music.py uses the same 80 bpm grid) ----
T_HEART, T_PAPER, T_LEAVES, T_FLOWERS = 0.4, 3.0, 5.0, 6.0
T_RIBBON, T_LETTERS, T_CHORD = 11.25, 14.4, 18.0
EIGHTH = 0.375                                    # one flower opens on every eighth note

# [panel]
def heart(a):
    x = 16 * np.sin(a) ** 3
    y = (13 * np.cos(a) - 5 * np.cos(2 * a)
         - 2 * np.cos(3 * a) - np.cos(4 * a))
    return x / 16, y / 16


def seeds(n):
    golden = math.pi * (3 - math.sqrt(5))
    k = np.arange(n)
    return np.sqrt((k + 0.5) / n), k * golden


def petal_width(u):
    return np.sin(math.pi * u ** 0.72) ** 0.8


def bloom(t, start, length=1.5):
    p = np.clip((t - start) / length, 0, 1) - 1
    return 1 + 2.4 * p ** 3 + 1.4 * p ** 2


flowers_for = "Maya"
MESSAGE = "I love you Maya"
# [/panel]


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# ------------------------------------------------------------------ letters
CHARS = "abcdefghijklmnopqrstuvwxyz\u2665\u2022"
CELLS = (48, 24, 12)


def mono(size, bold=True):
    names = (["DejaVuSansMono-Bold.ttf"] if bold else []) + ["DejaVuSansMono.ttf"]
    for name in names:
        for folder in ("", "/usr/share/fonts/truetype/dejavu/"):
            try:
                return ImageFont.truetype(folder + name, size)
            except OSError:
                pass
    raise SystemExit("Please install the DejaVu fonts (fonts-dejavu)")


def build_atlas():
    big = CELLS[0]
    font, atlas = mono(44), []
    for ch in CHARS:
        im = Image.new("L", (big, big))
        ImageDraw.Draw(im).text((big / 2, big / 2 + (0 if ch in "\u2665\u2022" else -5)),
                                ch, 255, font=font, anchor="mm")
        atlas.append(np.asarray(im, np.float32) / 255)
    full = np.stack(atlas)
    mips = [full]
    for _ in CELLS[1:]:
        m = mips[-1]
        mips.append((m[:, ::2, ::2] + m[:, 1::2, ::2] + m[:, ::2, 1::2] + m[:, 1::2, 1::2]) / 4)
    return mips


ATLAS = build_atlas()


def spell(n, words="iloveyoumaya", offset=0):
    idx = np.array([CHARS.index(c) for c in words])
    return idx[(np.arange(n) + offset) % len(idx)]


@njit(cache=True, fastmath=True)
def splat(img, xs, ys, size, glyph, rgb, alpha, back, m0, m1, m2):
    """Paint letters back to front. `back` is a soft dark pad that hides what is behind."""
    h, w = img.shape[0], img.shape[1]
    for i in range(xs.shape[0]):
        s, a = size[i], alpha[i]
        if a < 0.01 or s < 1.0:
            continue
        atlas = m0 if s > 30 else (m1 if s > 15 else m2)
        n = atlas.shape[1]
        r = s / 2
        x0, x1 = max(0, int(xs[i] - r)), min(w - 1, int(xs[i] + r) + 1)
        y0, y1 = max(0, int(ys[i] - r)), min(h - 1, int(ys[i] + r) + 1)
        k, g = n / s, glyph[i]
        for py in range(y0, y1 + 1):
            v = (py - ys[i] + r) * k - 0.5
            iv = int(math.floor(v))
            if iv < 0 or iv >= n - 1:
                continue
            fv = v - iv
            dy = (py - ys[i]) / r
            for px in range(x0, x1 + 1):
                u = (px - xs[i] + r) * k - 0.5
                iu = int(math.floor(u))
                if iu < 0 or iu >= n - 1:
                    continue
                fu = u - iu
                c = ((atlas[g, iv, iu] * (1 - fu) + atlas[g, iv, iu + 1] * fu) * (1 - fv)
                     + (atlas[g, iv + 1, iu] * (1 - fu) + atlas[g, iv + 1, iu + 1] * fu) * fv)
                dx = (px - xs[i]) / r
                pad = back[i] * a * max(0.0, 1.0 - (dx * dx + dy * dy)) ** 0.5
                c = min(1.0, c * 1.35) * a
                for q in range(3):
                    base = img[py, px, q] * (1 - pad) + rgb[i, q] * 0.20 * pad
                    img[py, px, q] = base * (1 - c) + rgb[i, q] * c


class Cloud:
    """A bag of letters: position, normal, colour, size, glyph, opacity, backing."""

    def __init__(self):
        self.parts = []

    def add(self, pos, normal, rgb, size, glyph, alpha=1.0, back=0.8):
        n = len(pos)
        self.parts.append((
            np.asarray(pos, np.float32),
            np.broadcast_to(np.asarray(normal, np.float32), (n, 3)),
            np.broadcast_to(np.asarray(rgb, np.float32), (n, 3)),
            np.broadcast_to(np.asarray(size, np.float32), (n,)),
            np.broadcast_to(np.asarray(glyph, np.int64), (n,)),
            np.broadcast_to(np.asarray(alpha, np.float32), (n,)),
            np.broadcast_to(np.asarray(back, np.float32), (n,))))

    def draw(self, img, yaw):
        if not self.parts:
            return
        pos, nor, rgb, size, glyph, alpha, back = (np.concatenate(c) for c in zip(*self.parts))
        keep = alpha > 0.01
        pos, nor, rgb, size, glyph, alpha, back = (
            a[keep] for a in (pos, nor, rgb, size, glyph, alpha, back))
        c, s = math.cos(yaw), math.sin(yaw)
        spin = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)
        tilt = 0.10
        ct, st = math.cos(tilt), math.sin(tilt)
        spin = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]], np.float32) @ spin
        p, n = pos @ spin.T, nor @ spin.T
        zoom = CAM / (CAM - p[:, 2])
        key = np.abs(n @ unit(np.array([-0.45, 0.65, 0.62], np.float32)))
        light = 0.42 + 0.72 * key
        light *= np.clip(0.80 + 0.32 * p[:, 2], 0.30, 1.12)          # further back = darker
        order = np.argsort(p[:, 2], kind="stable")
        splat(img, (CX + p[:, 0] * SCALE * zoom)[order], (CY - p[:, 1] * SCALE * zoom)[order],
              (size * zoom)[order], glyph[order], (rgb * light[:, None])[order],
              alpha[order], back[order], *ATLAS)


# ------------------------------------------------------------------ sunflowers
def basis(normal):
    n = unit(np.asarray(normal, float))
    a = unit(np.cross([0, 1, 0] if abs(n[1]) < 0.95 else [1, 0, 0], n))
    return a, np.cross(n, a), n


def build_flowers():
    #        azimuth, elevation, size     (the first one is the big one in front)
    plan = [(0, 12, .52), (-44, 42, .42), (44, 42, .42), (-66, 4, .42), (66, 4, .42),
            (0, 72, .40), (-30, -22, .37), (30, -22, .37), (-108, 32, .40), (108, 32, .40),
            (-112, -10, .38), (112, -10, .38), (180, 10, .46), (-150, 48, .38),
            (150, 48, .38), (-155, -16, .36), (155, -16, .36)]
    # opening order: whichever side is facing us while the bouquet turns
    order = [0, 1, 2, 5, 12, 13, 14, 15, 16, 8, 9, 10, 11, 3, 4, 6, 7]
    out = []
    for i, (az, el, size) in enumerate(plan):
        az, el = math.radians(az), math.radians(el)
        d = np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])
        out.append(dict(centre=DOME + d * (0.84 + (0.08 if i == 0 else 0)), size=size,
                        axes=basis(d), start=T_FLOWERS + order.index(i) * EIGHTH, turn=rng.uniform(0, 6.28),
                        gain=rng.uniform(.92, 1.06)))
    return out


FLOWERS = build_flowers()
NPET, NU = 19, 14
_u = np.linspace(0.04, 1.0, NU)
_v = np.linspace(-1, 1, 5)
_layer, _k, PU, PV = (a.ravel() for a in np.meshgrid([0, 1], np.arange(NPET), _u, _v, indexing="ij"))
PANG = (_k + 0.5 * _layer) * 2 * math.pi / NPET + 0.05 * np.sin(_k * 5.1 + _layer)
PLEN = 0.60 * (1 + 0.07 * np.sin(_k * 2.7 + 3 * _layer)) * (1 - 0.06 * _layer)
PSHADE = (0.92 + 0.12 * np.sin(_k * 3.9 + _layer * 2)) * np.where(_layer == 0, 0.76, 1.05)
PTINT = PU[:, None]
PETAL_RGB = ((1 - PTINT) * np.array([235, 112, 6]) + PTINT * np.array([255, 206, 34]))
PETAL_RGB = PETAL_RGB * PSHADE[:, None] * np.where(np.abs(PV) < .1, .80, 1.0)[:, None]
PETAL_GLYPH = spell(len(PU))
SEED_R, SEED_A = seeds(420)
SEED_RGB = np.where(SEED_R[:, None] < 0.45, [92, 46, 18],
                    np.where(SEED_R[:, None] < 0.82, [138, 62, 16], [214, 118, 24]))


def add_flowers(cloud, t):
    for f in FLOWERS:
        b = float(bloom(t, f["start"]))
        if t <= f["start"] or b <= 0.01:
            continue
        a, up, n = f["axes"]
        size = f["size"] * (0.15 + 0.85 * b)
        fold = 1.35 * (1 - b) + 0.10 + 0.17 * _layer + 0.02 * math.sin(t * 1.7 + f["turn"])
        ang = PANG + f["turn"]
        radial = np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * up
        side = -np.sin(ang)[:, None] * a + np.cos(ang)[:, None] * up
        along = PU * PLEN
        lift = np.sin(fold) * along - 0.22 * along * PU * b + 0.03 * PV ** 2
        out = 0.37 + np.cos(fold) * along
        width = 0.098 * petal_width(np.clip(PU, 0, .995)) * PV
        pos = f["centre"] + size * (out[:, None] * radial + width[:, None] * side + lift[:, None] * n)
        nor = unit(n + radial * (0.35 * PU - 0.1)[:, None] + side * (0.55 * PV)[:, None])
        glow = 1 + 0.9 * math.exp(-max(0, t - f["start"]) * 2.2)
        px = 12.2 * (f["size"] / .42) ** .5 * min(1, .3 + b)
        cloud.add(pos, nor, PETAL_RGB * f["gain"] * glow, px, PETAL_GLYPH, min(1, b * 3), .85)
        r = SEED_R * 0.40
        dome = 0.13 * (1 - SEED_R ** 2) + 0.05
        pos = f["centre"] + size * (np.cos(SEED_A)[:, None] * r[:, None] * a
                                    + np.sin(SEED_A)[:, None] * r[:, None] * up + dome[:, None] * n)
        nor = unit(n + 0.8 * SEED_R[:, None] * (np.cos(SEED_A)[:, None] * a + np.sin(SEED_A)[:, None] * up))
        cloud.add(pos, nor, SEED_RGB * glow, px * .86, spell(len(r), offset=3), min(1, b * 3), .9)


# ------------------------------------------------------------------ paper, leaves, ribbon
def build_paper():
    rows = []
    hs = np.linspace(-1.42, 0.52, 104)
    for j, y in enumerate(hs):
        neck = -0.62
        if y < neck:
            r = 0.21 + 0.17 * ((neck - y) / 0.8) ** 1.3
        else:
            r = 0.21 + 0.86 * smooth((y - neck) / 1.25) ** 0.85
        n = int(2 * math.pi * r / 0.0235)
        th = np.arange(n) * 2 * math.pi / n
        front = np.angle(np.exp(1j * (th - math.pi / 2)))           # 0 = facing the viewer
        top = 0.38 - 0.62 * np.exp(-(front / 0.62) ** 2) + 0.07 * np.sin(5 * th + 1) \
            - 0.10 * np.exp(-((np.abs(front) - math.pi) / 0.5) ** 2)
        pleat = np.sin(17 * th + 0.5 * math.sin(y * 3))
        rr = r * (1 + 0.065 * pleat)
        ok = y < top
        pos = np.stack([rr * np.cos(th), np.full(n, y), rr * np.sin(th)], 1)
        slope = np.cos(17 * th)
        nor = unit(np.stack([np.cos(th) - .9 * slope * -np.sin(th), np.full(n, .15),
                             np.sin(th) - .9 * slope * np.cos(th)], 1))
        rgb = np.array([226, 196, 158]) * (0.72 + 0.26 * pleat)[:, None]
        edge = np.clip(1 - (top - y) / 0.05, 0, 1)[:, None]
        rgb = rgb * (1 - edge) + np.array([255, 236, 206]) * edge
        rows.append((pos[ok], nor[ok], rgb[ok], np.full(ok.sum(), j)))
    pos, nor, rgb, row = (np.concatenate(c) for c in zip(*rows))
    return pos, nor, rgb, row / 104


PAPER = build_paper()
PAPER_GLYPH = spell(len(PAPER[0]))
PAPER_SWIRL = rng.uniform(-1, 1, (len(PAPER[0]), 3))


def add_paper(cloud, t):
    pos, nor, rgb, row = PAPER
    p = smooth((t - T_PAPER - row * 1.7 - 0.25 * np.abs(PAPER_SWIRL[:, 0])) / 1.0)
    if p.max() <= 0:
        return
    q = (1 - p)[:, None]
    ang = q[:, 0] * 2.6
    c, s = np.cos(ang), np.sin(ang)
    swirl = np.stack([pos[:, 0] * c - pos[:, 2] * s, pos[:, 1], pos[:, 0] * s + pos[:, 2] * c], 1)
    wide = 1 + 0.8 * q
    now = swirl * np.concatenate([wide, np.ones_like(q), wide], 1) + PAPER_SWIRL * 0.25 * q
    now[:, 1] -= 0.35 * q[:, 0]
    cloud.add(now, nor, rgb * (1 + 0.8 * q), 9.6, PAPER_GLYPH, p ** 1.5, .82)


def on_a_face(p, reach):
    """True if a point would sit on top of a sunflower."""
    return any(np.linalg.norm(p - f["centre"]) < f["size"] * reach for f in FLOWERS)


def build_leaves():
    items = []
    golden = math.pi * (3 - math.sqrt(5))
    uu, vv = (a.ravel() for a in np.meshgrid(np.linspace(.02, 1, 15), np.linspace(-1, 1, 7), indexing="ij"))
    for i in range(46):                         # leaves scattered over the ball
        el = math.asin(np.clip(-0.42 + 1.3 * (i + .5) / 46, -1, 1))
        az = i * golden
        d = np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])
        droop = unit(d + np.array([0, -.35 if el < .1 else .15, 0]) + rng.normal(0, .22, 3))
        a, up, n = basis(droop)
        spin = rng.uniform(0, math.pi)
        side = a * math.cos(spin) + up * math.sin(spin)
        face = np.cross(droop, side)
        L, wd = rng.uniform(.42, .60), rng.uniform(.10, .14)
        if on_a_face(DOME + d * 0.62 + droop * L, .85):
            L *= .5
        w = np.sin(math.pi * np.clip(uu, 0, .995) ** .8) * wd * vv
        base = DOME + d * 0.62
        pos = base + (uu * L)[:, None] * droop + w[:, None] * side \
            + ((vv ** 2) * .05 - .12 * uu ** 2)[:, None] * face
        nor = unit(face + side * (vv * .6)[:, None])
        green = np.array([44, 128, 62]) * rng.uniform(.75, 1.15) + np.array([18, 26, 0]) * rng.uniform(0, 1)
        rgb = green * (0.72 + .45 * uu)[:, None] * np.where(np.abs(vv) < .1, 1.45, 1)[:, None]
        items.append((base, pos, nor, rgb, T_LEAVES + rng.uniform(0, 2.6)))
    return items


LEAVES = build_leaves()


def build_breath():
    """Little white filler flowers."""
    pos, start = [], []
    while len(start) < 46 * 28:
        d = unit(rng.normal(0, 1, 3))
        d[1] = abs(d[1]) * .9 - .25
        c, s = DOME + unit(d) * rng.uniform(.98, 1.12), T_LEAVES + 1 + rng.uniform(0, 4)
        if on_a_face(c, .72):
            continue
        for _ in range(4):
            q = c + rng.normal(0, .045, 3)
            for k in range(7):
                a = k * 2 * math.pi / 6
                pos.append(q + (np.array([math.cos(a), math.sin(a), 0]) * .017 if k < 6 else 0))
                start.append(s)
    return np.array(pos), np.array(start)


BREATH, BREATH_T = build_breath()


def add_leaves(cloud, t):
    for base, pos, nor, rgb, start in LEAVES:
        b = float(bloom(t, start, 1.3))
        if t > start and b > .01:
            cloud.add(base + (pos - base) * b, nor, rgb, 11 * min(1, .4 + b), spell(len(pos)), min(1, b * 2), .85)
    p = smooth((t - BREATH_T) / .8)
    if p.max() > 0:
        cloud.add(BREATH, [0, .5, .85], [238, 232, 240], 9 * p, CHARS.index("\u2022"), p, .3)
    # stems, seen through the opening of the paper
    k = np.repeat(np.arange(26), 44)
    u = np.tile(np.linspace(0, 1, 44), 26)
    a = k * math.pi * (3 - math.sqrt(5))
    r = 0.13 + 0.50 * u ** 1.4 * np.sqrt((k % 13 + 1) / 13)
    pos = np.stack([r * np.cos(a), -0.72 + 1.05 * u, r * np.sin(a)], 1)
    p = smooth((t - T_LEAVES + .4 - u) / .6)
    cloud.add(pos, unit(np.stack([np.cos(a), 0 * a, np.sin(a)], 1)), [58, 140, 62], 9.5, spell(len(u)), p, .8)


def build_ribbon():
    P, N, S = [], [], []

    def strip(centre, across, order, width, nv=9):
        d = unit(np.gradient(centre, axis=0))
        across = unit(across - (across * d).sum(1, keepdims=True) * d)
        n = unit(np.cross(d, across))
        for v in np.linspace(-1, 1, nv):
            P.append(centre + across * (np.reshape(width, (-1, 1)) * v))
            N.append(unit(n + across * .25 * v))
            S.append(order)

    y0 = -0.62
    for sx in (-1, 1):
        s = np.linspace(0, 1, 62)               # one loop of the bow
        a = s * 2 * math.pi
        x = sx * 0.56 * np.sin(a / 2) ** 1.1
        y = y0 + 0.02 + 0.17 * np.sin(a) * (0.35 + 0.65 * np.sin(a / 2)) + 0.10 * np.sin(a / 2)
        z = 0.30 + 0.05 * np.sin(a)
        strip(np.stack([x, y, z], 1), np.tile([0.0, .62, .78], (62, 1)), np.minimum(s, 1 - s) * 1.6, 0.082)
        s = np.linspace(0, 1, 58)               # one tail
        x = sx * (0.03 + 0.34 * s ** .8 + .03 * np.sin(s * 6))
        z = 0.31 + 0.13 * s + 0.03 * np.sin(s * 7 + sx)
        strip(np.stack([x, y0 - .02 - 0.80 * s, z], 1), np.tile([1.0, .25 * sx, .1], (58, 1)),
              .3 + s, 0.045 + 0.035 * s)
    a = np.linspace(0, 2 * math.pi, 84)         # band round the neck
    strip(np.stack([.265 * np.cos(a), np.full(84, y0), .265 * np.sin(a)], 1),
          np.tile([0, 1.0, 0], (84, 1)), np.abs(np.sin(a / 2)) * .3, .07)
    s = np.linspace(-1, 1, 11)                  # knot
    strip(np.stack([.075 * s, np.full(11, y0 + .01), .37 - .03 * s ** 2], 1),
          np.tile([0, 1.0, 0], (11, 1)), np.zeros(11), .085)
    return np.concatenate(P), np.concatenate(N), np.concatenate(S)


RIBBON = build_ribbon()


def add_ribbon(cloud, t):
    pos, nor, order = RIBBON
    p = smooth((t - T_RIBBON - order * 1.2) / .45)
    if p.max() > 0:
        rgb = np.array([226, 52, 84]) * (1 + .9 * (1 - p))[:, None]
        knot = np.array([0, -.62, .3])
        cloud.add(knot + (pos - knot) * (.75 + .25 * p[:, None]), nor, rgb, 10.2, spell(len(pos)), p, .9)


# ------------------------------------------------------------------ butterfly, heart, dust
def facing(yaw):
    """Undo the bouquet's turn, for things that should always face the viewer."""
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])


def build_wing():
    pts = []
    for lo, hi, size, hind in ((0.12, 1.42, .30, 0), (-1.25, 0.10, .215, 1)):
        for a in np.linspace(lo, hi, 25):
            q = (a - lo) / (hi - lo)
            edge = size * (0.62 + .38 * math.sin(math.pi * q ** (.75 if not hind else 1.1))
                           + .035 * math.cos(q * 26))
            for r in np.arange(.02, edge, .0135):
                pts.append((r * math.cos(a), r * math.sin(a), r / edge))
    return np.array(pts)


WING = build_wing()


def butterfly_at(t):
    a = 0.78 * t + 2.4
    fly = np.array([1.05 * math.sin(a), 0.80 + .42 * math.sin(1.7 * a) + .1 * math.sin(5 * t),
                    .95 * math.cos(a) + .45])
    fly[0] *= 1 + .8 * (1 - smooth((t - .5) / 3))
    rest = np.array([0.62, 1.36, .62])          # settles on the upper right flower
    return fly * (1 - smooth((t - 18.2) / 2.6)) + rest * smooth((t - 18.2) / 2.6)


def add_butterfly(cloud, t, yaw):
    appear = smooth((t - .6) / 1.0)
    if appear <= 0:
        return
    p = butterfly_at(t)
    calm = smooth((t - 18.6) / 2.4)
    flap = (.25 + .95 * (.5 + .5 * math.sin(t * 15))) * (1 - calm) + calm * (.55 + .35 * math.sin(t * 2.6))
    heading = (butterfly_at(t + .05) - p)[0] * 3 * (1 - calm) - .3 * calm
    unspin = facing(yaw)
    r = WING[:, 2:3]
    rgb = np.where(r > .88, [255, 214, 236], np.where(r > .72, [120, 30, 96],
                   (1 - r) * np.array([255, 150, 200]) + r * np.array([240, 70, 150])))
    for sx in (-1, 1):
        x = sx * WING[:, 0] * math.cos(flap)
        z = WING[:, 0] * math.sin(flap)
        body = np.stack([x, WING[:, 1], z], 1)
        ch, sh = math.cos(heading), math.sin(heading)
        roll = np.array([[ch, sh, 0], [-sh, ch, 0], [0, 0, 1]])
        body = body @ roll.T
        cloud.add((p + body) @ unspin.T, np.array([sx * -.3, .5, .8]) @ unspin.T,
                  rgb * 1.12, 7.6, spell(len(body), "maya"), appear, .75)
    y = np.linspace(-.13, .13, 14)
    cloud.add((p + np.stack([0 * y, y, 0 * y + .02], 1)) @ unspin.T, [0, .4, .9], [90, 40, 70], 10,
              CHARS.index("\u2022"), appear, .9)
    k = np.arange(1, 42)                         # sparkling trail
    trail = np.array([butterfly_at(t - q * .035) for q in k]) + .05 * np.stack(
        [np.sin(k * 7.3), np.cos(k * 4.1) - k * .02, np.sin(k * 2.2)], 1)
    cloud.add(trail @ unspin.T, [0, .6, .8], [255, 150, 205], 9, spell(41, "love"),
              appear * (1 - k / 42) * .7 * (1 - calm) * (t - k * .035 > .6), 0)


HEART_R, HEART_A = np.sqrt(rng.uniform(.02, 1, 900)), rng.uniform(0, 2 * math.pi, 900)
HEART_DIR = unit(rng.normal(0, 1, (900, 3)))


def add_heart(cloud, t, yaw):
    """The opening: one small beating heart that bursts and becomes the bouquet."""
    p = smooth((t - T_HEART - HEART_R * .5) / .9)
    burst = np.clip((t - T_PAPER + .15) / 1.6, 0, 1)
    if p.max() <= 0 or burst >= 1:
        return
    phase = (t % 1.5) / 1.5
    beat = 1 + .13 * math.exp(-phase * 9) + .08 * math.exp(-((phase - .22) * 14) ** 2)
    x, y = heart(HEART_A)
    pos = np.stack([x * HEART_R, y * HEART_R, .25 * (1 - HEART_R)], 1) * .42 * beat
    pos = pos * (.4 + .6 * p[:, None]) + HEART_DIR * (1.5 * (1 - (1 - burst) ** 3)) + [0, .12 - .5 * burst, 0]
    rgb = np.array([255, 84, 118]) * (1 - .5 * HEART_R[:, None]) + np.array([255, 200, 90]) * .5 * HEART_R[:, None]
    cloud.add(pos @ facing(yaw).T, facing(yaw) @ [0, .5, .85], rgb * 1.2, 12, spell(900), p * (1 - burst) ** 1.5, .5)


WORDS = ["maya", "love", "always", "sunshine", "forever", "you", "\u2665", "my heart"]
DUST = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(.25, 1), WORDS[i % len(WORDS)], rng.uniform(0, 6.3))
        for i in range(74)]


def draw_dust(img, t):
    xs, ys, sz, gl, al, col = [], [], [], [], [], []
    for x, y, d, word, ph in DUST:
        x = (x + t * 16 * d + 14 * math.sin(t * .7 + ph)) % (W + 160) - 80
        y = (y - t * 22 * d) % (H + 60) - 30
        a = (.10 + .34 * d * (.5 + .5 * math.sin(t * 1.3 + ph))) * smooth(t / 1.5)
        a *= 1 - .9 * smooth((y - 1180) / 80)   # keep the lower panel calm
        for i, ch in enumerate(word):
            if ch != " ":
                xs.append(x + i * 11 * (.6 + .6 * d)); ys.append(y); sz.append(19 * (.6 + .6 * d))
                gl.append(CHARS.index(ch)); al.append(a)
                col.append((255, 120, 150) if ch == "\u2665" else (240, 200, 110))
    flat(img, xs, ys, sz, gl, col, al)


def flat(img, xs, ys, sz, gl, col, al):
    f = lambda a: np.asarray(a, np.float32)
    splat(img, f(xs), f(ys), f(sz), np.asarray(gl, np.int64), f(col), f(al),
          np.zeros(len(xs), np.float32), *ATLAS)


# ------------------------------------------------------------------ the message
def build_message():
    """Write the message in two lines, then find where every little letter has to land."""
    path = str(HERE / "fonts" / "GreatVibes-Regular.ttf")
    masks, spots = [], []
    for i, (text, y, size) in enumerate(zip(MESSAGE.rsplit(" ", 1), (1345, 1590), (205, 330))):
        im = Image.new("L", (W, H))
        ImageDraw.Draw(im).text((W / 2, y), text, 255, font=ImageFont.truetype(path, size),
                                anchor="mm", stroke_width=2 + i, stroke_fill=255)
        mask = np.asarray(im, np.float32) / 255
        gy, gx = np.mgrid[1180:1830:6, 20:1060:6]
        gx = gx + 3 * ((gy // 6) % 2)
        ok = mask[gy, gx] > .5
        masks.append(mask)
        spots.append(np.stack([gx[ok], gy[ok], np.full(ok.sum(), i)], 1).astype(np.float32))
    return masks, *np.concatenate(spots).T


MASKS, MX, MY, MLINE = build_message()
_n = len(MX)
MSTART = T_LETTERS + MLINE * 1.45 + (MX - 100) / 900 * 1.35 + rng.uniform(0, .25, _n)
MFROM_X = CX + rng.normal(0, 210, _n)
MFROM_Y = CY - DOME[1] * SCALE + rng.normal(0, 170, _n)
MCURL = rng.uniform(-1, 1, _n)
MGLYPH = np.where(rng.random(_n) < .06, CHARS.index("\u2665"), spell(_n))


def draw_message(img, t):
    if t < T_LETTERS - .1:
        return
    p = np.clip((t - MSTART) / 1.35, 0, 1)
    e = smooth(p)
    x = MFROM_X * (1 - e) + MX * e + 150 * MCURL * np.sin(math.pi * p)
    y = MFROM_Y * (1 - e) + MY * e - 60 * np.sin(math.pi * p) * (1 + MCURL)
    # solid ink under the letters, revealed where they have landed
    x_axis = np.arange(W, dtype=np.float32)
    for line, (y0, y1) in enumerate(((1180, 1500), (1360, 1830))):
        front = T_LETTERS + line * 1.45 + (x_axis - 100) / 900 * 1.35 + 1.25
        ink = smooth((t - front) / .5)[None, :] * MASKS[line][y0:y1] * .72
        shine = 1 + .35 * np.exp(-((x_axis - ((t - T_CHORD) * 520 - 200)) / 90) ** 2)
        colour = np.array([255, 186, 40], np.float32) * shine[None, :, None]
        img[y0:y1] = img[y0:y1] * (1 - ink[..., None]) + colour * ink[..., None]
    tw = .88 + .22 * np.sin(t * 3 + MX * .03 + MCURL * 3)
    rgb = np.where(MGLYPH[:, None] == CHARS.index("\u2665"), [255, 90, 120], [255, 226, 130]) * tw[:, None]
    flat(img, x, y, 13 - 2.5 * e, MGLYPH, rgb, smooth(p * 6) * .95)


FALL = [(rng.uniform(40, W - 40), rng.uniform(0, 9), rng.uniform(.6, 1.3), rng.uniform(0, 6.3)) for _ in range(46)]


def draw_falling(img, t):
    xs, ys, sz, col, al = [], [], [], [], []
    for i, (x, delay, d, ph) in enumerate(FALL):
        q = t - T_CHORD + .6 - delay * .55
        if q > 0:
            y = -30 + q * 230 * d
            xs.append(x + 46 * math.sin(q * 1.5 + ph)); ys.append(y); sz.append(30 * d * (.72 + .28 * math.sin(q * 3 + ph)))
            col.append((255, 92, 126) if i % 3 else (255, 200, 60)); al.append(.62 * min(1, q))
    if xs:
        flat(img, xs, ys, sz, [CHARS.index("\u2665")] * len(xs), col, al)


# ------------------------------------------------------------------ code panel
PANEL_Y, PANEL_H, LINE, CODE_PX = 1235, 580, 36, 25


def build_panel():
    src = Path(__file__).read_text(encoding="utf-8").split("# [panel]\n", 1)[1].split("# [/panel]")[0]
    lines = src.rstrip().split("\n")
    font = mono(CODE_PX, bold=False)
    cw = font.getlength("m")
    im = Image.new("RGB", (W, LINE * len(lines) + 20))
    d = ImageDraw.Draw(im)
    for i, line in enumerate(lines):
        d.text((56, i * LINE + 3), f"{i + 1:>2}", (92, 84, 76), font=font)
        love = "MESSAGE" in line or "Maya" in line
        words = line.lstrip().split(" ", 1)[0]
        d.text((124, i * LINE + 3), line, (255, 205, 80) if love else (176, 170, 164), font=font)
        if words in ("def", "return"):
            d.text((124 + cw * (len(line) - len(line.lstrip())), i * LINE + 3), words, (240, 120, 150), font=font)
    return np.asarray(im, np.float32), [len(l) for l in lines], cw


PANEL, PANEL_LEN, CODE_W = build_panel()


def draw_panel(img, t):
    fade = smooth((t - .3) / 1) * (1 - smooth((t - T_LETTERS - .1) / .8))
    if fade <= 0:
        return
    total = sum(PANEL_LEN) + 6 * len(PANEL_LEN)
    typed = np.clip((t - .6) / (T_LETTERS - 1.3), 0, 1) * total
    row = 0
    while row < len(PANEL_LEN) - 1 and typed > PANEL_LEN[row] + 6:
        typed -= PANEL_LEN[row] + 6
        row += 1
    part = min(1, typed / (PANEL_LEN[row] + 6))
    scroll = max(0, (row + part) * LINE - (PANEL_H - 2.2 * LINE))
    base = int(scroll)
    shown = np.zeros((PANEL_H, W, 3), np.float32)
    end = min((row + 1) * LINE, PANEL.shape[0])
    h = min(end - base, PANEL_H)
    shown[:h] = PANEL[base:base + h]
    cut = int(124 + min(typed, PANEL_LEN[row]) * CODE_W)
    y = row * LINE - base
    shown[y:y + LINE, cut:] = 0
    if (t * 2) % 1 < .6:
        shown[y + 4:y + LINE - 3, cut + 2:cut + 13] = (255, 205, 80)
    ramp = smooth(np.arange(PANEL_H) / 70) if base else np.ones(PANEL_H)
    shown *= (ramp * fade)[:, None, None]
    img[PANEL_Y:PANEL_Y + PANEL_H] = np.maximum(img[PANEL_Y:PANEL_Y + PANEL_H], shown)


# ------------------------------------------------------------------ frame
yy, xx = np.mgrid[0:H:4, 0:W:4]
BACK = np.exp(-(((xx - CX) / 520) ** 2 + ((yy - 520) / 560) ** 2))[..., None] * np.array([26, 15, 12]) + [5, 4, 7]
BACK = np.asarray(Image.fromarray(BACK.astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)


def yaw_at(t):
    spin = -2 * math.pi * (1 - smooth((t - 7.0) / 6.8)) - .5 * (1 - smooth((t - 3) / 3.2))
    return spin + .20 * math.sin((t - 13.5) * .62) * smooth((t - 12) / 3)


def frame(t):
    img = BACK.copy()
    draw_dust(img, t)
    yaw = yaw_at(t)
    cloud = Cloud()
    add_heart(cloud, t, yaw)
    if t > T_PAPER:
        add_paper(cloud, t)
        add_leaves(cloud, t)
        add_flowers(cloud, t)
        add_ribbon(cloud, t)
    add_butterfly(cloud, t, yaw)
    cloud.draw(img, yaw)
    draw_panel(img, t)
    draw_message(img, t)
    draw_falling(img, t)
    sharp = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    small = sharp.resize((W // 4, H // 4), Image.BOX)
    glow = small.point([int(max(0, v - 40) * 1.18) for v in range(256)] * 3)
    halo = np.asarray(glow.filter(ImageFilter.GaussianBlur(4)), np.float32) * .34 \
        + np.asarray(glow.filter(ImageFilter.GaussianBlur(16)), np.float32) * .42
    halo = Image.fromarray(np.clip(halo, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    img = np.clip(img, 0, 255) * 1.06 + np.asarray(halo, np.float32)
    img *= smooth(t / .5) * (1 - smooth((t - DURATION + .9) / .85))
    return np.clip(img, 0, 255).astype(np.uint8)


def frame_bytes(i):
    return frame(i / FPS).tobytes()


def main():
    ap = argparse.ArgumentParser(description="Render the sunflower bouquet.")
    ap.add_argument("--still", type=float, nargs="+", help="save single frames at these seconds instead")
    ap.add_argument("--out", default="sunflowers-for-maya.mp4")
    args = ap.parse_args()
    if args.still:
        for t in args.still:
            Image.fromarray(frame(t)).save(f"still_{t:05.2f}.png")
        return
    music = HERE / "music.wav"
    if not music.exists():
        raise SystemExit("Run python music.py first")
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", str(music), "-c:v", "libx264", "-preset", "medium", "-crf", "24",
         "-maxrate", "4400k", "-bufsize", "8800k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         "-t", str(DURATION), "-movflags", "+faststart", args.out], stdin=subprocess.PIPE)
    total = int(DURATION * FPS)
    frame(0)                                     # compile once before the workers start
    with Pool() as pool:
        for i, raw in enumerate(pool.imap(frame_bytes, range(total), chunksize=4)):
            ff.stdin.write(raw)
            if i % 60 == 0:
                print(f"{i}/{total}", flush=True)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
