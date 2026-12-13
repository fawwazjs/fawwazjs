#!/usr/bin/env python3
"""Render art/sea-torii-sunset.js into an animated halftone-dot GIF for README.md."""

import math
import os
from PIL import Image

W, H = 192, 108
CELL = 4  # 768x432 output (16:9), crisp halftone dots & compact GIF
FPS = 12
DURATION_SEC = 26.0  # Full gull crossing + 13 foam cycles + ~13 wave cycles
BG_COLOR = (18, 9, 18)  # Deep twilight plum background matching shadow tone


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def _imul(a, b):
    return ((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF)) & 0xFFFFFFFF


def hash2(ix, iy, seed=0):
    h = (_imul(ix, 374761393) + _imul(iy, 668265263) + _imul(seed, 1442695041)) & 0xFFFFFFFF
    h ^= (h >> 13)
    h = _imul(h, 1274126177)
    h ^= (h >> 16)
    return (h & 0xFFFFFFFF) / 4294967295.0


def noise2(x, y, seed=0):
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = hash2(ix, iy, seed)
    b = hash2(ix + 1, iy, seed)
    c = hash2(ix, iy + 1, seed)
    d = hash2(ix + 1, iy + 1, seed)
    return lerp(lerp(a, b, ux), lerp(c, d, ux), uy)


def fbm(x, y, octaves=3, seed=0):
    total = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        total += amp * noise2(x * freq, y * freq, seed + i * 17)
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / norm if norm else 0.0


HX = {}


def hex_rgb(h):
    v = HX.get(h)
    if v is None:
        v = (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))
        HX[h] = v
    return v


def mix(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def ramp(stops, t):
    t = clamp(t)
    for i in range(1, len(stops)):
        if t <= stops[i][0]:
            denom = stops[i][0] - stops[i - 1][0] or 1.0
            return mix(hex_rgb(stops[i - 1][1]), hex_rgb(stops[i][1]), (t - stops[i - 1][0]) / denom)
    return hex_rgb(stops[-1][1])


def build_palette(anchors):
    pal = []
    for a in anchors:
        n = a[-1]
        cs = [hex_rgb(h) for h in a[:-1]]
        for i in range(n):
            t = (i / max(1, n - 1)) * (len(cs) - 1)
            k = min(len(cs) - 2, int(math.floor(t)))
            pal.append(cs[0] if len(cs) == 1 else mix(cs[k], cs[k + 1], t - k))
    return pal


def in_poly(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < ((xj - xi) * (y - yi)) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def js_round(v):
    return math.floor(v + 0.5)


ANCHORS = [
    ["#7a3e72", "#a85a80", "#b85e80", "#c25a7a", "#e0707a", "#f5886c", "#ff9c64", "#ffb060", "#ffc470", "#ffd488", 16],
    ["#fff6d8", "#ffe6a0", "#ffd27a", 3],
    ["#5a2a52", "#6e3258", "#84405e", 3],
    ["#2a0c12", "#3e1218", "#5a1a1c", "#7a2420", "#a03224", 6],
    ["#ffbe7a", "#f59a6c", "#e07a6a", "#c0606a", "#9a4a64", "#74385a", "#52284a", 12],
    ["#ffcf7a", "#f8b060", "#f0a070", 3],
    ["#1a0a14", "#24101c", 2],
    ["#ffe8d0", "#f8c8b0", 2],
    ["#9a4a6a", "#b85a70", 2],
]
PAL = build_palette(ANCHORS)
LUM = [(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255.0 for c in PAL]

SKY, ISLE, SEA, GATE, ROCK = 0, 1, 2, 3, 4
HOR, CX, BASE = 58, 96, 88
SUN = (CX, 51)
SUNR = 9


def build_static_scene():
    rgb = [0.0] * (W * H * 3)
    layer = [0] * (W * H)

    def put(x, y, c, L):
        x = js_round(x)
        y = js_round(y)
        if x < 0 or y < 0 or x >= W or y >= H:
            return
        i = y * W + x
        rgb[i * 3] = c[0]
        rgb[i * 3 + 1] = c[1]
        rgb[i * 3 + 2] = c[2]
        layer[i] = L

    # 1. sky
    sky_stops = [
        (0.0, "#a85a80"), (0.2, "#b85e80"), (0.38, "#c25a7a"),
        (0.55, "#e0707a"), (0.7, "#f5886c"), (0.84, "#ff9c64"), (1.0, "#ffb060"),
    ]
    glow_col = hex_rgb("#ffc470")
    for y in range(HOR):
        base_sky = ramp(sky_stops, y / HOR)
        for x in range(W):
            d = math.hypot(x - SUN[0], (y - SUN[1]) * 1.6)
            c = mix(base_sky, glow_col, clamp(1.0 - d / 64.0) * 0.6)
            put(x, y, c, SKY)

    # thin static cloud bars
    bars = [(40, 30, 46), (150, 24, 38), (118, 38, 30), (20, 44, 34), (170, 46, 26)]
    for cx, cy, length in bars:
        x = cx - length / 2
        while x < cx + length / 2:
            a = clamp(1.0 - abs(x - cx) / (length / 2)) * 1.6
            w = js_round(1.0 + a)
            rx = js_round(x)
            if 0 <= rx < W:
                target_c = hex_rgb("#ffd488") if abs(cx - CX) < 40 else hex_rgb("#9a4a6a")
                for y in range(cy, cy + w):
                    i = (y * W + rx) * 3
                    put(rx, y, mix((rgb[i], rgb[i + 1], rgb[i + 2]), target_c, clamp(a) * 0.6), SKY)
            x += 1

    # 2. far islands
    def isle(x):
        l = 50.0 + (x / 52.0) ** 2 * 7.0 - 2.0 * fbm(x / 9.0, 3.0, 3, 5)
        r = 52.0 + ((W - x) / 46.0) ** 2 * 6.0 - 2.0 * fbm(x / 8.0, 7.0, 3, 9)
        return min(l if x < 60 else 99.0, r if x > 140 else 99.0)

    c_isle_top = hex_rgb("#84405e")
    c_isle_bot = hex_rgb("#5a2a52")
    for x in range(W):
        iy = isle(x)
        for y in range(math.floor(iy), HOR):
            put(x, y, mix(c_isle_top, c_isle_bot, clamp((y - iy) / 5.0)), ISLE)

    # 3. sea
    sea_stops = [
        (0.0, "#ffbe7a"), (0.12, "#f59a6c"), (0.3, "#e07a6a"),
        (0.55, "#c0606a"), (0.8, "#9a4a64"), (1.0, "#74385a"),
    ]
    sun_path_col = hex_rgb("#ffcf7a")
    for y in range(HOR, H):
        k = (y - HOR) / (H - HOR)
        base_sea = ramp(sea_stops, k)
        for x in range(W):
            c = base_sea
            sd = abs(x - CX) / (6.0 + k * 26.0)
            if sd < 1.0:
                band = noise2(x / 7.0, y * 0.9, 3)
                c = mix(c, sun_path_col, (1.0 - sd * sd) * (0.8 if band > 0.4 else 0.35) * (1.0 - k * 0.4))
            put(x, y, c, SEA)

    # 4. torii gate
    c_gate_hi = hex_rgb("#3e1218")
    c_gate_lo = hex_rgb("#2a0c12")

    def gate_col(x, y):
        return c_gate_hi if noise2(x / 2.0, y / 2.0, 4) > 0.75 else c_gate_lo

    def rect(x0, y0, x1, y1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, gate_col(x, y), GATE)

    for px in (76, 116):
        for y in range(22, BASE + 1):
            w = 3.0 + (y - 22) / 60.0
            for x in range(js_round(px - w), js_round(px + w - 1) + 1):
                put(x, y, gate_col(x, y), GATE)

    rect(62, 33, 130, 36)
    rect(94, 22, 98, 33)
    for x in range(54, 139):
        u = abs(x - CX) / 42.0
        lift = (u ** 3) * 5.0
        for y in range(js_round(15 - lift), js_round(19 - lift * 0.8) + 1):
            put(x, y, gate_col(x, y), GATE)
        if u < 0.88:
            for y in range(20, 23):
                put(x, y, gate_col(x, y), GATE)

    # red rim light
    c_rim = hex_rgb("#7a2420")
    for y in range(14, BASE + 1):
        for x in range(54, 139):
            i = y * W + x
            if layer[i] == GATE and (layer[i - 1] != GATE or layer[i + 1] != GATE) and math.hypot(x - SUN[0], y - SUN[1]) < 46:
                put(x, y, c_rim, GATE)

    # reflection of posts
    c_refl = hex_rgb("#24101c")
    for y in range(BASE + 1, H):
        wob = js_round(math.sin(y * 1.3) * 1.2)
        for px in (76, 116):
            for x in range(px - 3, px + 4):
                i = (y * W + x + wob) * 3
                put(x + wob, y, mix((rgb[i], rgb[i + 1], rgb[i + 2]), c_refl, 0.65), SEA)

    # 5. shore rocks
    rock_l = [(0, 84), (10, 82), (22, 88), (34, 92), (46, 100), (52, H), (0, H)]
    rock_r = [(W, 92), (182, 90), (172, 96), (160, 102), (154, H), (W, H)]
    c_rock_lo = hex_rgb("#1a0a14")
    for y in range(80, H):
        for x in range(W):
            if in_poly(x + 0.5, y + 0.5, rock_l) or in_poly(x + 0.5, y + 0.5, rock_r):
                n = fbm(x / 4.0, y / 4.0, 3, 11)
                put(x, y, c_gate_hi if n > 0.58 else c_rock_lo, ROCK)

    return rgb, layer


def build_dot_tiles(cell):
    """Precompute halftone dot masks for levels 3..7 inside a cell x cell square."""
    # Map lv (3..7) to circular dot radius in cell pixels (tone gamma=0.62, floor=0.03)
    cx = (cell - 1) / 2.0
    cy = (cell - 1) / 2.0
    max_r = cell * 0.54
    masks = {}
    for lv in range(3, 8):
        u = (lv + 1) / 8.0
        tone = 0.03 + 0.97 * (u ** 0.62)
        r = max_r * tone
        r2 = r * r
        mask = []
        for py in range(cell):
            for px in range(cell):
                dx = px - cx
                dy = py - cy
                mask.append(1 if (dx * dx + dy * dy) <= r2 else 0)
        masks[lv] = mask

    tiles = {}
    for k in range(len(PAL)):
        col_idx = k + 1  # index 0 is BG_COLOR
        for lv in range(3, 8):
            m = masks[lv]
            data = bytes(col_idx if bit else 0 for bit in m)
            img = Image.frombytes("P", (cell, cell), data)
            tiles[(k, lv)] = img
    return tiles


def main():
    rgb, layer = build_static_scene()

    # Palette flat list for PIL P-mode (index 0 = BG, indices 1..49 = PAL)
    flat_palette = list(BG_COLOR)
    for c in PAL:
        flat_palette.extend([int(round(clamp(c[0], 0, 255))), int(round(clamp(c[1], 0, 255))), int(round(clamp(c[2], 0, 255)))])
    flat_palette.extend([0] * (768 - len(flat_palette)))

    cache = {}

    def nearest_and_lv(r, g, b):
        r = clamp(r, 0.0, 255.0)
        g = clamp(g, 0.0, 255.0)
        b = clamp(b, 0.0, 255.0)
        key = ((int(r) >> 3) << 10) | ((int(g) >> 3) << 5) | (int(b) >> 3)
        k = cache.get(key)
        if k is None:
            best = 0
            bd = 1e9
            for i, p in enumerate(PAL):
                d = (p[0] - r) ** 2 * 0.3 + (p[1] - g) ** 2 * 0.59 + (p[2] - b) ** 2 * 0.11
                if d < bd:
                    bd = d
                    best = i
            cache[key] = best
            k = best
        Y = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
        lv = 7 if Y > 0.86 else int(clamp(js_round(5.0 + (Y - LUM[k]) * 12.0), 3, 6))
        return k, lv

    tiles = build_dot_tiles(CELL)

    # Render static base image (with sun already painted since sun is static)
    base_rgb = list(rgb)

    def add_to(buf, touched, x, y, c, a, up_to=255):
        x = js_round(x)
        y = js_round(y)
        if x < 0 or y < 0 or x >= W or y >= H:
            return
        i = y * W + x
        if layer[i] > up_to:
            return
        i3 = i * 3
        buf[i3] = lerp(buf[i3], c[0], a)
        buf[i3 + 1] = lerp(buf[i3 + 1], c[1], a)
        buf[i3 + 2] = lerp(buf[i3 + 2], c[2], a)
        if touched is not None:
            touched.add(i)

    # Bake sun into static base (sun position is constant)
    c_sun_in = hex_rgb("#fff6d8")
    c_sun_out = hex_rgb("#ffe6a0")
    for y in range(SUN[1] - SUNR, SUN[1] + SUNR + 1):
        for x in range(SUN[0] - SUNR, SUN[0] + SUNR + 1):
            d = math.hypot(x - SUN[0], y - SUN[1])
            if d < SUNR:
                add_to(base_rgb, None, x, y, c_sun_in if d < SUNR - 2 else c_sun_out, 1.0, SKY)

    base_img = Image.new("P", (W * CELL, H * CELL), 0)
    base_img.putpalette(flat_palette)
    for y in range(H):
        for x in range(W):
            i3 = (y * W + x) * 3
            k, lv = nearest_and_lv(base_rgb[i3], base_rgb[i3 + 1], base_rgb[i3 + 2])
            base_img.paste(tiles[(k, lv)], (x * CELL, y * CELL))

    # Precompute rock shoreline cells for surf
    rock_edge = []
    for x in range(W):
        for y in range(80, H):
            i = y * W + x
            if layer[i] == ROCK:
                if layer[i - W] != ROCK:
                    rock_edge.append((x, y - 1))
                break

    waves = [{"ph": i / 11.0, "s": i * 3.7} for i in range(11)]
    gulls = [{"dx": i * 7 + (i % 2) * 3, "dy": (i % 3) * 3 - i, "ph": i * 1.1} for i in range(6)]

    c_dark = hex_rgb("#24101c")
    c_trough = hex_rgb("#74385a")
    c_crest_a = hex_rgb("#ffc89a")
    c_crest_b = hex_rgb("#ffe6a0")
    c_foam = hex_rgb("#ffe8d0")
    c_surf = hex_rgb("#f8c8b0")

    n_frames = int(round(DURATION_SEC * FPS))
    frames = []

    for fi in range(n_frames):
        t = fi / FPS
        out = list(base_rgb)
        touched = set()

        # waves rolling in
        for wv in waves:
            p = (wv["ph"] + t * 0.045) % 1.0
            yb = HOR + 1.0 + (H - HOR) * (p ** 1.7)
            amp = 0.3 + p * 2.2
            thick = 2 if p > 0.55 else 1
            freq = 0.16 - p * 0.1
            denom_n = 4.0 + p * 10.0
            denom_s = 10.0 + p * 30.0
            a_crest = 0.55 + p * 0.35
            a_trough = 0.45 + p * 0.3
            for x in range(W):
                brk = noise2(x / denom_n, wv["s"], 7)
                if brk < 0.3:
                    continue
                y = js_round(yb + math.sin(x * freq + wv["s"] + t * 0.4) * amp)
                sun = clamp(1.0 - abs(x - CX) / denom_s)
                lc = mix(c_crest_a, c_crest_b, sun)
                for k in range(thick):
                    add_to(out, touched, x, y - k, lc, a_crest, SEA)
                add_to(out, touched, x, y + 1, c_trough, a_trough, SEA)
                if p > 0.6:
                    add_to(out, touched, x, y + 2, c_trough, 0.4, SEA)

        # foam rings at posts
        for px in (76, 116):
            for k in range(2):
                p = (t * 0.5 + k * 0.5) % 1.0
                r = 4.0 + p * 9.0
                fy = BASE + 1 + js_round(p * 2.0)
                fa = (1.0 - p) * 0.8
                for x in range(js_round(px - r), int(math.floor(px + r)) + 1):
                    add_to(out, touched, x, fy, c_foam, fa, SEA)

        # surf along rocks
        for x, y in rock_edge:
            surf = 0.5 + 0.5 * math.sin(t * 0.9 + x * 0.05)
            if surf > 0.45:
                add_to(out, touched, x, y, c_surf, surf * 0.7, SEA)

        # gulls crossing right to left
        gt = ((t + 1.0) % 26.0) / 26.0
        gx = lerp(W + 20.0, -50.0, gt)
        gy = 22.0 + math.sin(gt * 7.0) * 3.0
        for b in gulls:
            x = js_round(gx + b["dx"])
            y = js_round(gy + b["dy"] + math.sin(t * 1.5 + b["ph"]))
            f = math.sin(t * 7.0 + b["ph"])
            up = -1 if f > 0.3 else (1 if f < -0.3 else 0)
            add_to(out, touched, x, y, c_dark, 1.0, SKY)
            add_to(out, touched, x - 1, y + min(0, up), c_dark, 1.0, SKY)
            add_to(out, touched, x + 1, y + min(0, up), c_dark, 1.0, SKY)
            add_to(out, touched, x - 2, y + up, c_dark, 1.0, SKY)
            add_to(out, touched, x + 2, y + up, c_dark, 1.0, SKY)

        frame = base_img.copy()
        for idx in touched:
            i3 = idx * 3
            k, lv = nearest_and_lv(out[i3], out[i3 + 1], out[i3 + 2])
            fy, fx = divmod(idx, W)
            frame.paste(tiles[(k, lv)], (fx * CELL, fy * CELL))
        frames.append(frame)

    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
    os.makedirs(out_dir, exist_ok=True)
    out_gif = os.path.join(out_dir, "sea-torii-sunset.gif")

    frames[0].save(
        out_gif,
        save_all=True,
        append_images=frames[1:],
        duration=int(round(1000 / FPS)),
        loop=0,
        optimize=True,
    )
    size_kb = os.path.getsize(out_gif) / 1024.0
    print(f"Saved {out_gif} ({len(frames)} frames, {W*CELL}x{H*CELL}, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
