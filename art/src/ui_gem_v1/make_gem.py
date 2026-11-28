"""Hatch a City -- gem currency icon (ui_gem_v1).

Original vector-style drawing: flat-shaded facets, light from the top-left, a darker
"thickness" band on the left like the pack's 1st-series icons, thin white sliver
highlights. Drawn on a 1024 canvas (4x supersampled) and reduced with LANCZOS.

Usage (from anywhere; needs Pillow):
    python art/src/ui_gem_v1/make_gem.py            # final icon -> art/export/ui_gem_v1/
    python art/src/ui_gem_v1/make_gem.py --sheets   # + candidates and evidence sheets

Outputs
    art/export/ui_gem_v1/gem.png      256 x 256 RGBA, transparent
    art/export/ui_gem_v1/gem_64.png   64 x 64 RGBA
    --sheets: evidence/2026-11-19/m14/A2/A2_sheet_1_candidates.png,
              evidence/2026-11-19/m14/A2/A2_sheet_2_hud_chips.png
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
EXPORT = os.path.join(ROOT, "art", "export", "ui_gem_v1")
EVID = os.path.join(ROOT, "evidence", "2026-11-19", "m14", "A2")
COIN = os.path.join(ROOT, "ui_inputs", "icons", "Currency and Items", "Golden Coin 1st 256px.png")

SS = 4  # supersample factor (design units are 256 px)
CHOSEN = "B_violet_brilliant"


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# Colour ramps: hi (sliver/table glint), l, m, d, deep (thickness band), shadow (darkest facet)
RAMPS = {
    "violet": dict(hi="F6F1FF", l="CDB9FF", m="A385FA", d="7552E0", deep="4E2FB0", shadow="3C2290"),
    "cyan": dict(hi="EFFFFF", l="A9F5FF", m="45CFF0", d="1E9AC2", deep="137099", shadow="0E4F6E"),
    "magenta": dict(hi="FFF0FC", l="FFB3F4", m="EE4DDB", d="C02BB3", deep="8A1A82", shadow="66105F"),
}


def P(pts, dx=0, dy=0):
    return [((x + dx) * SS, (y + dy) * SS) for x, y in pts]


def sliver(draw, a, b, bulge, width, col):
    """A thin curved white highlight from a to b, bulging sideways (pack-style glint)."""
    (ax, ay), (bx, by) = a, b
    mx, my = (ax + bx) / 2, (ay + by) / 2
    nx, ny = -(by - ay), (bx - ax)
    ln = math.hypot(nx, ny) or 1
    nx, ny = nx / ln, ny / ln
    pts = []
    n = 16
    for i in range(n + 1):  # outer curve
        t = i / n
        x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * (mx + nx * bulge) + t * t * bx
        y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * (my + ny * bulge) + t * t * by
        pts.append((x, y))
    for i in range(n, -1, -1):  # inner curve (thinner in the middle -> crescent)
        t = i / n
        x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * (mx + nx * (bulge - width)) + t * t * bx
        y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * (my + ny * (bulge - width)) + t * t * by
        pts.append((x, y))
    draw.polygon(P(pts), fill=col)


# ---------------------------------------------------------------------------------------------
# Shapes. Each returns (silhouette points, [(facet points, ramp key)], [sliver specs]).
# Design space 256 x 256; padding ~13-14 px like the pack coin (bbox 13..242).

def shape_kite():
    """A: tall rhombus 'kite' crystal, four facets around a narrow table ridge."""
    T, R, B, L = (128, 14), (222, 104), (128, 242), (34, 104)
    t1, t2 = (128, 52), (128, 150)  # table ridge
    sil = [T, R, B, L]
    facets = [
        ([T, t1, L], "l"),
        ([T, R, t1], "m"),
        ([L, t1, t2], "m"),
        ([t1, R, t2], "d"),
        ([L, t2, B], "d"),
        ([t2, R, B], "shadow"),
    ]
    slivers = [((44, 98), (120, 22), -9, 7)]
    return sil, facets, slivers


def shape_brilliant():
    """B: side view of a round brilliant: flat table, crown, pointed pavilion. Own facet layout."""
    # silhouette
    # bbox incl. the thickness band ~ x 15..242, y 22..240 (pack coin: 13..242 x 17..241)
    tl, tr = (78, 22), (186, 22)          # table edge
    gl, gr = (22, 86), (240, 86)          # girdle
    cul = (132, 236)                      # culet
    sil = [tl, tr, gr, cul, gl]
    # crown: table + two bezel kites + star facets, all above the girdle line (y 86)
    c1, c2 = (106, 86), (160, 86)
    k1, k2 = (48, 86), (216, 86)
    facets = [
        ([tl, tr, c2, c1], "l"),            # table (lightest)
        ([tl, c1, k1, gl], "m"),            # left crown
        ([tl, gl, k1], "l"),
        ([tr, gr, k2, c2], "d"),            # right crown
        ([tr, k2, gr], "m"),
        # pavilion: five facets meeting at the culet
        ([gl, k1, cul], "d"),
        ([k1, c1, cul], "m"),
        ([c1, c2, cul], "l"),
        ([c2, k2, cul], "d"),
        ([k2, gr, cul], "shadow"),
    ]
    slivers = [((30, 82), (76, 30), -6, 5), ((118, 92), (128, 190), 5, 4)]
    return sil, facets, slivers


def shape_hex():
    """C: top-down step-cut hexagon (table + six bevels). Expected to lose: closest to a round coin."""
    cx, cy = 128, 128
    R, r = 116, 66
    outer = [(cx + R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    inner = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    keys = ["l", "m", "d", "shadow", "d", "l"]  # bevels clockwise from top-right
    facets = [([outer[i], outer[(i + 1) % 6], inner[(i + 1) % 6], inner[i]], keys[i]) for i in range(6)]
    facets.append((inner, "m"))
    slivers = [((34, 92), (110, 22), -8, 6)]
    return outer, facets, slivers


CANDIDATES = {
    "A_cyan_kite": (shape_kite, "cyan"),
    "B_violet_brilliant": (shape_brilliant, "violet"),
    "C_magenta_hex": (shape_hex, "magenta"),
}


def render(name, size=256):
    shape_fn, ramp_name = CANDIDATES[name]
    ramp = {k: hexc(v) for k, v in RAMPS[ramp_name].items()}
    sil, facets, slivers = shape_fn()
    W = 256 * SS
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # thickness band: the silhouette nudged left/down in the deep colour (the coin's darker left rim)
    d.polygon(P(sil, -7, 4), fill=ramp["deep"])
    for pts, key in facets:
        d.polygon(P(pts), fill=ramp[key])
    for a, b, bulge, w in slivers:
        sliver(d, a, b, bulge, w, ramp["hi"])
    # small sparkle on the table (four-point star), keeps it reading "precious" at 64 px+
    if name == "B_violet_brilliant":
        sx, sy, s = 170, 42, 13
        d.polygon(P([(sx, sy - s), (sx + 3, sy - 3), (sx + s, sy), (sx + 3, sy + 3), (sx, sy + s), (sx - 3, sy + 3), (sx - s, sy), (sx - 3, sy - 3)]), fill=ramp["hi"])
    return im.resize((size, size), Image.LANCZOS)


def scaled(im, n):
    return im.resize((n, n), Image.LANCZOS)


# ---------------------------------------------------------------------------------------------
# Evidence sheets

def font(px):
    for f in ("seguibl.ttf", "segoeuib.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            pass
    return ImageFont.load_default()


LINE = hexc("0d1524")
CHIPS = {  # pack Families l / m / d / b
    "amber": ("ffe79b", "ffb724", "dd7f0b", "95500a"),
    "slate": ("8095b8", "5d719a", "41527a", "28314d"),
}


def chip(icon, text, n, family):
    """Mock of the pack 'sm' Chip at icon size n: diagonal light->dark face, dark outline, bottom edge,
    soft dark halo under the icon (20 %), white value with a dark stroke (HUD wallet uses white)."""
    l, m, dk, b = (hexc(c) for c in CHIPS[family])
    h = round(n * 1.9)
    fnt = font(max(9, round(n * 0.68)))
    pad, gap = round(n * 0.55), round(n * 0.33)
    tw = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=fnt)
    w = int(pad * 2 + n + gap + tw + 4)
    edge = max(2, round(n * 0.14))
    im = Image.new("RGBA", (w + 4, h + 4), (0, 0, 0, 0))
    # face gradient (top-left light -> bottom-right dark)
    face = Image.new("RGBA", (w, h))
    fp = face.load()
    for y in range(h):
        for x in range(w):
            t = min(1, max(0, (x / w) * 0.55 + (y / h) * 0.65))
            c0, c1 = (l, m) if t < 0.5 else (m, dk)
            k = t / 0.5 if t < 0.5 else (t - 0.5) / 0.5
            fp[x, y] = tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3)) + (255,)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w - 1, h - 1], radius=max(2, h // 6), fill=255)
    body = Image.new("RGBA", (w, h), LINE)
    inner = Image.new("RGBA", (w, h), b)
    face_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(face_mask).rounded_rectangle([2, 2, w - 3, h - 3 - edge], radius=max(1, h // 6 - 2), fill=255)
    edge_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(edge_mask).rounded_rectangle([2, 2, w - 3, h - 3], radius=max(1, h // 6 - 2), fill=255)
    body.paste(inner, (0, 0), edge_mask)
    body.paste(face, (0, 0), face_mask)
    im.paste(body, (2, 2), mask)
    # icon halo + icon
    ix, iy = 2 + pad, 2 + (h - edge - n) // 2
    halo_d = round(n * 1.35)
    halo = Image.new("L", (halo_d * 3, halo_d * 3), 0)
    ImageDraw.Draw(halo).ellipse([halo_d, halo_d, halo_d * 2, halo_d * 2], fill=int(255 * 0.20))
    halo = halo.filter(ImageFilter.GaussianBlur(halo_d / 4))
    shadow = Image.new("RGBA", halo.size, LINE)
    shadow.putalpha(halo)
    sx = ix + n // 2 - halo.size[0] // 2
    sy = iy + n // 2 - halo.size[1] // 2
    tmp = Image.new("RGBA", im.size, (0, 0, 0, 0))
    tmp.paste(shadow, (sx, sy), shadow)
    tmp = Image.composite(tmp, Image.new("RGBA", im.size, (0, 0, 0, 0)), _maskpad(mask, im.size))  # halo stays on the chip
    im = Image.alpha_composite(im, tmp)
    im.alpha_composite(scaled(icon, n), (ix, iy))
    d = ImageDraw.Draw(im)
    d.text((ix + n + gap, 2 + (h - edge) / 2), text, font=fnt, fill=(255, 255, 255, 255), anchor="lm",
           stroke_width=max(1, round(n * 0.09)), stroke_fill=LINE)
    return im


def _maskpad(mask, size):
    out = Image.new("L", size, 0)
    out.paste(mask, (2, 2))
    return out


def label(d, xy, text, px=14, col=(30, 34, 48, 255)):
    d.text(xy, text, font=font(px), fill=col)


def checker(w, h, a=(236, 238, 242, 255), b=(214, 218, 226, 255), s=16):
    im = Image.new("RGBA", (w, h), a)
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range((y // s % 2) * s, w, s * 2):
            d.rectangle([x, y, x + s - 1, y + s - 1], fill=b)
    return im


def sheet_candidates(icons):
    coin = Image.open(COIN).convert("RGBA")
    cols = [("coin (pack, reference)", coin)] + [(k, v) for k, v in icons.items()]
    W, pad = 256, 110  # wide gutters: the three chips under each icon are wider than 256
    sheet = Image.new("RGBA", (len(cols) * (W + pad) + pad, 256 + 2 * 120 + 60), (250, 247, 240, 255))
    d = ImageDraw.Draw(sheet)
    label(d, (pad, 8), "A2 gem candidates at 256 px (transparent, on checker) + 32 / 24 / 20 px on amber and slate.  Chosen: " + CHOSEN, 16)
    for i, (name, im) in enumerate(cols):
        x = pad + i * (W + pad)
        sheet.alpha_composite(checker(W, W), (x, 36))
        sheet.alpha_composite(im, (x, 36))
        label(d, (x, 36 + W + 4), name + ("   <- chosen" if name == CHOSEN else ""), 14)
        y = 36 + W + 30
        for fam in ("amber", "slate"):
            xx = x
            for n in (32, 24, 20):
                c = chip(im, "65", n, fam)
                sheet.alpha_composite(c, (xx, y))
                xx += c.size[0] + 6
            y += 70
        # grayscale (shape-only) check
        g = scaled(im, 32).convert("LA").convert("RGBA")
        sheet.alpha_composite(g, (x, y + 8))
        label(d, (x + 40, y + 14), "greyscale 32 px", 12)
    return sheet


def sheet_hud(gem):
    coin = Image.open(COIN).convert("RGBA")
    rows = []
    for fam in ("amber", "slate"):
        for n in (20, 24, 32, 64):
            rows.append((fam, n, chip(coin, "12,450", n, fam), chip(gem, "65", n, fam)))
    # 1:1 panel
    rw = max(a.size[0] + b.size[0] for _, _, a, b in rows) + 40
    one_h = sum(max(a.size[1], b.size[1]) + 10 for _, _, a, b in rows)
    zoom = 3
    zrows = [r for r in rows if r[1] in (20, 24)]
    zw = max((a.size[0] + b.size[0] + 12) * zoom for _, _, a, b in zrows)
    zh = sum((max(a.size[1], b.size[1])) * zoom + 12 for _, _, a, b in zrows)
    W = 140 + rw + 40 + zw + 40
    H = max(one_h, zh) + 260
    sheet = Image.new("RGBA", (W, H), (250, 247, 240, 255))
    d = ImageDraw.Draw(sheet)
    label(d, (20, 8), "A2 gem (chosen) beside the pack coin on mocked HUD 'sm' chips -- left: 1:1 pixels at icon 20 / 24 / 32 / 64; right: 20 & 24 px zoomed 3x (nearest).", 15)
    label(d, (20, 28), "Chip mock: pack Families amber / slate (l,m,d,b), Line #0d1524 outline, 20 % dark halo under icon, white value with dark stroke. Font is Segoe UI Black standing in for Fredoka One.", 12, (90, 90, 100, 255))
    y = 56
    for fam, n, a, b in rows:
        label(d, (20, y + 4), f"{fam} {n}px", 13)
        sheet.alpha_composite(a, (140, y))
        sheet.alpha_composite(b, (140 + a.size[0] + 14, y))
        y += max(a.size[1], b.size[1]) + 10
    zx, zy = 140 + rw + 40, 56
    for fam, n, a, b in zrows:
        pair = Image.new("RGBA", (a.size[0] + b.size[0] + 12, max(a.size[1], b.size[1])), (250, 247, 240, 255))
        pair.alpha_composite(a, (0, 0))
        pair.alpha_composite(b, (a.size[0] + 12, 0))
        z = pair.resize((pair.size[0] * zoom, pair.size[1] * zoom), Image.NEAREST)
        sheet.alpha_composite(z, (zx, zy))
        zy += z.size[1] + 12
    # bottom strip: shop price button / goal card mocks + colour-blind (greyscale) check + the 256 masters
    by = max(y, zy) + 16
    label(d, (20, by), "Shop price + goal reward mock (md 32 px), greyscale copy for shape-only reading, and both 256 masters:", 13)
    by += 22
    x = 20
    for im in (chip(gem, "Buy  25", 32, "amber"), chip(gem, "+5 gems", 32, "slate"), chip(coin, "350,000", 32, "amber")):
        sheet.alpha_composite(im, (x, by))
        x += im.size[0] + 14
    grey = Image.new("RGBA", (x - 20, 70), (0, 0, 0, 0))
    gx = 0
    for im in (chip(coin, "12,450", 24, "slate"), chip(gem, "65", 24, "slate"), chip(coin, "12,450", 24, "amber"), chip(gem, "65", 24, "amber")):
        grey.alpha_composite(im, (gx, 0))
        gx += im.size[0] + 10
    grey = grey.convert("LA").convert("RGBA")
    sheet.alpha_composite(grey, (20, by + 70))
    label(d, (20 + gx + 10, by + 80), "<- greyscale", 12)
    mx = max(x, 20 + gx + 120) + 20
    for im in (coin, gem):
        bg = checker(128, 128, s=8)
        bg.alpha_composite(scaled(im, 128), (0, 0))
        sheet.alpha_composite(bg, (mx, by + 6))
        mx += 140
    return sheet


def main():
    os.makedirs(EXPORT, exist_ok=True)
    gem = render(CHOSEN, 256)
    gem.save(os.path.join(EXPORT, "gem.png"))
    render(CHOSEN, 64).save(os.path.join(EXPORT, "gem_64.png"))  # straight from the 1024 master
    print("wrote", os.path.join(EXPORT, "gem.png"), gem.getbbox())
    if "--sheets" in sys.argv:
        os.makedirs(EVID, exist_ok=True)
        icons = {k: render(k, 256) for k in CANDIDATES}
        sheet_candidates(icons).convert("RGB").save(os.path.join(EVID, "A2_sheet_1_candidates.png"))
        sheet_hud(gem).convert("RGB").save(os.path.join(EVID, "A2_sheet_2_hud_chips.png"))
        print("wrote sheets to", EVID)


if __name__ == "__main__":
    main()
