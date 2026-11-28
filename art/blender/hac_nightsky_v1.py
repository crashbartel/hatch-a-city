"""Hatch a City - night sky kit `nightsky_v1` (worker B09, milestone 11). Blender 5.2, deterministic (fixed seeds).

World-space sky pieces the client places far away and fades in at dusk / out at dawn (no Sky swap). Same structure as
art/blender/hac_vfx_v1.py: textures from numpy (stdlib PNG writer), meshes as triangle lists in ROBLOX axes (+Y up,
front = -Z, studs at SpecialMesh.Scale 1), written as .mesh v2.00 with 36-byte vertices WITH UVs through
tools/obj_to_rbxmesh.py `write_mesh(color=False)` (the same writer obj_to_rbxmesh_split.py reuses; both keep UVs).
Textures are authored WHITE / GREYSCALE (value = brightness, alpha = coverage) so SpecialMesh.VertexColor or
Beam.Color tints them; the aurora also ships colour-baked copies.

  ns_aurora_a/b/c   curtain ribbons, 600 x ~120 studs, centreline = a cubic Bezier S-curve in XZ (the same curve a
                    Beam can follow: control points in the manifest). u along the length (0..1), v down (top row =
                    top of the curtain). Ends taper in height. Pivot: bottom centre (0, 0, 0) of the curve.
  ns_moon           faceted low-poly dome (12 x 5), diameter 80, front = -Z, pivot = disc centre. Planar UVs.
  ns_moon_halo      flat annulus r 38 -> 120 behind the moon (z + 1.5), u around (tiles), v radial (top row = outer).
  ns_starfield      150 quads on a dome section (radius 700, azimuth -60..60 around -Z, elevation 7..60 deg), each
                    facing the dome centre = the pivot. UVs = one cell of the 2 x 2 star atlas.
  ns_shooting_star  tapered streak, head at the origin, tail along +X to x = 1 (fly it toward -X), flat in XY.
  ns_wish_star      faceted 5-point star (radius 1, centre raised toward -Z) over a soft glow card (+-1.4).
  ns_sky_rift       flat disc radius 20 in XZ (y = 0), planar UVs: soft ring + radial streaks. Pivot = centre.
  ns_falling_motes  36 crossed-quad motes in a column r <= 4.5, y 0..30 (pivot = bottom centre), star atlas cells.
  ns_cloud_a/b/c    flat-bottomed faceted cloud puffs (~140 x 35 x 70), untextured, single-sided closed hulls.

Every piece except the clouds is double-sided (the back faces are a reversed copy, as in vfx_v1).

Writes:
  art/export/nightsky_v1/rbxmesh/ns_<name>.mesh
  art/export/nightsky_v1/tex/ns_<name>_t1.png        "_t1" = texture revision (Studio caches by path)
  art/export/nightsky_v1/manifest.json
  art/blender/hac_nightsky_v1.blend
  evidence/2026-11-16/m11/B09_*.png                  piece sheet, texture sheet, scroll strip, composed scenes

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
      --python art/blender/hac_nightsky_v1.py -- all     (modes: all | export | sheet | scenes)
"""
import bpy, math, os, sys, json, struct, zlib
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(PROJ, "art", "export", "nightsky_v1")
OUT_MESH = os.path.join(OUT, "rbxmesh")
OUT_TEX = os.path.join(OUT, "tex")
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m11")
BLEND = os.path.join(HERE, "hac_nightsky_v1.blend")
sys.path.insert(0, os.path.join(PROJ, "tools"))
import obj_to_rbxmesh as rbx  # noqa: E402  verified .mesh v2.00 writer / checker (read-only use)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = ARGS[0] if ARGS else "all"
ONLY = ARGS[1] if len(ARGS) > 1 else None      # scenes mode: render one scene by name
TEXREV = "t1"


# =====================================================================================================================
# helpers
# =====================================================================================================================
def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def gauss(x, c, w):
    return np.exp(-((x - c) / w) ** 2)


def pnoise(h, w, seed, bu, bv, octaves=4, persist=0.5):
    """fractal value noise, periodic in BOTH axes (bu / bv = cells across at the first octave)"""
    r = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        ku, kv = bu * 2 ** o, bv * 2 ** o
        g = r.random((kv, ku))
        x = np.linspace(0, ku, w, endpoint=False)
        i = np.floor(x).astype(int)
        fx = x - i
        fx = fx * fx * (3 - 2 * fx)
        i1 = (i + 1) % ku
        y = np.linspace(0, kv, h, endpoint=False)
        j = np.floor(y).astype(int)
        fy = y - j
        fy = fy * fy * (3 - 2 * fy)
        j1 = (j + 1) % kv
        a = g[j][:, i]; b = g[j][:, i1]; c = g[j1][:, i]; d = g[j1][:, i1]
        fy_, fx_ = fy[:, None], fx[None, :]
        out += amp * ((a * (1 - fx_) + b * fx_) * (1 - fy_) + (c * (1 - fx_) + d * fx_) * fy_)
        tot += amp
        amp *= persist
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-9)


def png_bytes(rgba8):
    h, w, ch = rgba8.shape
    raw = b"".join(b"\x00" + rgba8[y].tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ctype = 6 if ch == 4 else 2
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def write_png(path, rgb, alpha=None):
    """rgb: (h, w) greyscale or (h, w, 3) in 0..1, row 0 = top; alpha optional (h, w)"""
    if rgb.ndim == 2:
        rgb = np.dstack([rgb, rgb, rgb])
    planes = [rgb[..., 0], rgb[..., 1], rgb[..., 2]] + ([alpha] if alpha is not None else [])
    arr = (np.clip(np.dstack(planes), 0, 1) * 255 + 0.5).astype(np.uint8)
    with open(path, "wb") as fh:
        fh.write(png_bytes(arr))


def wrap_ratio(img):
    """vault 'wrap-diff' (Procedural Materials and Skies - Lessons): mean step across the u seam / p95 of the mean
    steps between neighbouring interior columns. ~1 = seamless; pass <= 1.25"""
    seam = np.abs(img[:, 0] - img[:, -1]).mean()
    inner = np.abs(np.diff(img, axis=1)).mean(axis=0)
    return float(seam / (np.percentile(inner, 95) + 1e-9))


# =====================================================================================================================
# textures: functions return (value or rgb, alpha); arrays [row = v_down (0 = top), col = u]
# =====================================================================================================================
AW, AH = 1024, 256
MINT = np.array([0.56, 0.95, 0.76])   # lower rim (soft green, not a saturated 0,255,0)
TEAL = np.array([0.42, 0.84, 0.90])
VIOLET = np.array([0.66, 0.52, 0.95])


def aurora_layers(seed):
    u = np.arange(AW) / AW
    h = 1 - (np.arange(AH) + 0.5) / AH                     # 0 bottom row .. 1 top row
    H = h[:, None]
    edge = 0.10 + 0.07 * pnoise(1, AW, seed + 1, 3, 1, 3)[0]           # lower border height, wavy along u
    fold = pnoise(1, AW, seed + 2, 4, 1, 3)[0]
    fold = 0.40 + 0.60 * smooth(0.15, 0.85, fold) ** 1.2                 # bright folds / dim gaps along the band
    rays = pnoise(1, AW, seed + 3, 40, 1, 3, 0.55)[0]
    rays = smooth(0.30, 0.90, rays)                                       # vertical streaks
    rays2 = smooth(0.4, 1.0, pnoise(1, AW, seed + 4, 96, 1, 2)[0])        # fine hair streaks
    d = H - edge[None, :]                                                 # height above the lower border
    lower = smooth(-0.03, 0.015, d)                                       # soft-but-defined lower border
    dpos = np.maximum(d, 0)
    body = np.exp(-dpos / 0.28)
    reach = 0.34 + 0.50 * rays[None, :]                                   # streaks climb higher
    tall = np.exp(-dpos / reach) * (0.35 + 0.65 * rays[None, :]) * (0.8 + 0.2 * rays2[None, :])
    rim = gauss(d, 0.015, 0.035)
    top_fade = 1 - smooth(0.70, 0.99, H)
    a = lower * (0.50 * body + 0.80 * tall) * fold[None, :] + 0.40 * rim * fold[None, :]
    a = np.clip(a * top_fade * 1.1, 0, 0.92)
    val = np.clip(0.58 + 0.42 * np.clip(rim * 1.3 + body * 0.45, 0, 1), 0, 1)
    t = np.clip(dpos / 0.55, 0, 1)                                        # colour by height above the border
    rgb = np.where((t < 0.45)[..., None],
                   MINT[None, None, :] * (1 - t[..., None] / 0.45) + TEAL[None, None, :] * (t[..., None] / 0.45),
                   TEAL[None, None, :] * (1 - (t[..., None] - 0.45) / 0.55) + VIOLET[None, None, :] * ((t[..., None] - 0.45) / 0.55))
    return val, a, rgb * (0.72 + 0.28 * val[..., None])


def tex_aurora(seed):
    val, a, _ = aurora_layers(seed)
    return val, a


def tex_aurora_color(seed):
    _, a, rgb = aurora_layers(seed)
    return rgb, a


def tex_moon():
    S = 512
    y, x = np.mgrid[0:S, 0:S]
    X = (x + 0.5) / S * 2 - 1
    Y = 1 - (y + 0.5) / S * 2
    r = np.sqrt(X * X + Y * Y)
    alpha = 1 - smooth(0.975, 1.0, r)
    rc = np.clip(r, 0, 0.9999)
    phi = np.arcsin(rc)
    th = np.mod(np.arctan2(Y, X), 2 * math.pi)
    ring = np.floor(phi / (math.pi / 2 / 5))
    seg = np.floor(th / (2 * math.pi / 12))
    pc = (ring + 0.5) * (math.pi / 2 / 5)
    tc = (seg + 0.5) * (2 * math.pi / 12)
    n = np.dstack([np.sin(pc) * np.cos(tc), np.sin(pc) * np.sin(tc), np.cos(pc)])
    L = np.array([-0.42, 0.52, 0.74]); L /= np.linalg.norm(L)
    shade = 0.80 + 0.20 * np.clip((n * L).sum(-1), 0, 1)                 # flat per facet: the low-poly read
    mar = pnoise(S, S, 905, 3, 3, 3)
    maria = 1 - 0.10 * smooth(0.55, 0.75, mar)                            # soft darker seas
    rng = np.random.default_rng(907)
    crat = np.ones((S, S))
    for k in range(10):
        cr = 0.07 + 0.11 * rng.random()
        ang = rng.random() * 2 * math.pi
        rad = math.sqrt(rng.random()) * (0.86 - cr)
        cx, cy = rad * math.cos(ang), rad * math.sin(ang)
        dx, dy = X - cx, Y - cy
        d = np.sqrt(dx * dx + dy * dy) / cr
        lit = (dx * L[0] + dy * L[1]) / (np.sqrt(dx * dx + dy * dy) + 1e-6)
        floor = np.where(d < 0.82, 0.90, 1.0)                             # stepped tones (toy craters)
        floor = np.where(d < 0.45, 0.93, floor)
        rim = np.where((d >= 0.82) & (d < 1.08), 1.0 + 0.05 * lit, 1.0)
        crat *= floor * rim
    val = np.clip(shade * maria * crat, 0, 1)
    return val, alpha


def tex_moon_halo():
    W, H = 256, 128
    t = 1 - (np.arange(H) + 0.5) / H                                     # 0 inner (r 38) .. 1 outer (r 120)
    R = (38 + t * (120 - 38))[:, None]
    nz = 0.85 + 0.15 * pnoise(H, W, 911, 8, 1, 2)
    glow = np.exp(-np.maximum(R - 40, 0) / 16) * 0.55
    corona = np.exp(-np.maximum(R - 40, 0) / 45) * 0.16
    ring = gauss(R, 92, 5.0) * 0.055                                      # faint ice-halo ring
    tt = np.repeat(t[:, None], W, 1)
    # outer rows exactly 0 and inner rows soft: bilinear sampling wraps v, so the edges must not meet bright pixels
    a = np.clip((glow * 0.85 + corona + ring) * nz * (1 - smooth(0.78, 0.95, tt)), 0, 1)
    a[:3, :] = 0.0
    a[-3:, :] = 0.0                     # inner rows sit behind the moon disc (r 38 < 40) anyway
    val = np.ones((H, W)) * 0.95
    return val, a


def star_cell(kind, n=128):
    y, x = np.mgrid[0:n, 0:n]
    cx = (x + 0.5) / n * 2 - 1
    cy = (y + 0.5) / n * 2 - 1
    r = np.sqrt(cx * cx + cy * cy)
    edge = 1 - smooth(0.85, 1.0, r)
    if kind == 0:                     # soft round star
        a = np.exp(-(r / 0.16) ** 2) + 0.45 * np.exp(-(r / 0.42) ** 2)
    elif kind == 1:                   # star with a soft 4-ray glint
        rays = (np.exp(-np.abs(cx) * 22) * np.exp(-np.abs(cy) * 2.4) + np.exp(-np.abs(cy) * 22) * np.exp(-np.abs(cx) * 2.4))
        a = np.exp(-(r / 0.13) ** 2) + 0.35 * np.exp(-(r / 0.36) ** 2) + 0.7 * rays
    elif kind == 2:                   # small sharp star
        a = np.exp(-(r / 0.10) ** 2) + 0.22 * np.exp(-(r / 0.30) ** 2)
    else:                             # soft mote (wide glow)
        a = 0.85 * np.exp(-(r / 0.28) ** 2) + 0.35 * np.exp(-(r / 0.6) ** 2)
    a = np.clip(a, 0, 1) * edge
    val = np.clip(0.80 + 0.20 * np.exp(-(r / 0.2) ** 2), 0, 1)
    return val, a


def tex_star_atlas():
    S = 256
    val = np.zeros((S, S)); a = np.zeros((S, S))
    for k in range(4):
        row, col = divmod(k, 2)
        v, al = star_cell(k)
        val[row * 128:(row + 1) * 128, col * 128:(col + 1) * 128] = v
        a[row * 128:(row + 1) * 128, col * 128:(col + 1) * 128] = al
    return val, a


SS_HEAD = 0.06 / 1.06            # u of the head in the shooting-star strip


def tex_shooting_star():
    W, H = 256, 64
    u = (np.arange(W) + 0.5) / W
    cy = ((np.arange(H) + 0.5) / H * 2 - 1)[:, None]
    d = (u - SS_HEAD)[None, :]
    along = np.where(d < 0, np.exp(d / 0.012), np.exp(-d / 0.30) * (1 - smooth(0.85, 1.0, u[None, :])))
    core = np.exp(-(cy / (0.16 + 0.25 * np.clip(d, 0, 1))) ** 2)
    head = np.exp(-((d / 0.022) ** 2 + (cy / 0.55) ** 2))
    a = np.clip(core * along * 0.95 + head * 0.9, 0, 1)
    val = np.clip(0.72 + 0.28 * head + 0.1 * core, 0, 1)
    return val, a


def star5_radius(th, outer=1.0, inner=0.45):
    """polar radius of a 5-point star with one point up (straight edges between points)"""
    k = 2 * math.pi / 10
    t = np.mod(th - math.pi / 2, 2 * k)
    f = np.abs(t - k) / k                     # 1 at a point, 0 at an inner corner
    p_out = np.array([outer, 0.0])
    p_in = np.array([inner * math.cos(k), inner * math.sin(k)])
    # straight edge between the point (angle 0) and the inner corner (angle k): ray-line intersection
    ang = (1 - f) * k
    dx, dy = p_in[0] - p_out[0], p_in[1] - p_out[1]
    nx, ny = -dy, dx
    c = nx * p_out[0] + ny * p_out[1]
    return c / (nx * np.cos(ang) + ny * np.sin(ang))


def tex_wish_star():
    S = 256
    y, x = np.mgrid[0:S, 0:S]
    X = ((x + 0.5) / S * 2 - 1) * 1.4
    Y = (1 - (y + 0.5) / S * 2) * 1.4
    r = np.sqrt(X * X + Y * Y)
    rs = star5_radius(np.arctan2(Y, X))
    inside = 1 - smooth(-0.02, 0.02, r - rs)
    glow = 0.55 * np.exp(-np.maximum(r - rs, 0) / 0.14) + 0.25 * np.exp(-r / 0.55)
    a = np.clip(inside + glow * (1 - inside), 0, 1) * (1 - smooth(1.25, 1.4, r))
    val = np.clip(0.82 + 0.18 * inside * (1 - r / 1.0), 0, 1)
    return val, a


def tex_sky_rift():
    S = 512
    y, x = np.mgrid[0:S, 0:S]
    X = (x + 0.5) / S * 2 - 1
    Z = (y + 0.5) / S * 2 - 1
    r = np.sqrt(X * X + Z * Z)
    th = np.arctan2(Z, X)
    rng = np.random.default_rng(931)
    st = np.zeros_like(r)
    for n in (7, 11, 17, 23, 31, 41):
        st += (0.5 + 0.5 * np.sin(n * th + rng.random() * 6.283)) * (1.0 / math.sqrt(n))
    st = (st - st.min()) / (st.max() - st.min())
    st = smooth(0.55, 0.95, st)
    ring = gauss(r, 0.55, 0.045) + 0.35 * gauss(r, 0.55, 0.12)
    inner = 0.28 * np.exp(-(r / 0.42) ** 2)
    env = smooth(0.18, 0.5, r) * (1 - smooth(0.62, 0.98, r)) + 0.6 * smooth(0.5, 0.58, r) * (1 - smooth(0.6, 0.98, r))
    a = np.clip(ring * 0.95 + inner + st * env * 0.55, 0, 1) * (1 - smooth(0.92, 1.0, r))
    val = np.clip(0.80 + 0.20 * np.clip(ring, 0, 1), 0, 1)
    return val, a


TEXTURES = {
    "aurora_a": lambda: tex_aurora(101), "aurora_b": lambda: tex_aurora(202),
    "aurora_a_color": lambda: tex_aurora_color(101), "aurora_b_color": lambda: tex_aurora_color(202),
    "moon": tex_moon, "moon_halo": tex_moon_halo, "star_atlas": tex_star_atlas,
    "shooting_star": tex_shooting_star, "wish_star": tex_wish_star, "sky_rift": tex_sky_rift,
}
TEX_INFO = {
    "aurora_a": "1024 x 256 RGBA greyscale, tiles along u (horizontal), alpha; tint it",
    "aurora_b": "1024 x 256 RGBA greyscale, tiles along u, alpha; a second pattern (layer / cross-fade)",
    "aurora_a_color": "1024 x 256 RGBA colour baked (mint -> teal -> violet with height), tiles along u, alpha",
    "aurora_b_color": "1024 x 256 RGBA colour baked, tiles along u, alpha",
    "moon": "512 x 512 RGBA greyscale planar disc (facet shading + stepped craters baked), alpha = disc; no tiling",
    "moon_halo": "256 x 128 RGBA, u around (tiles), v radial (top row = outer edge), alpha",
    "star_atlas": "256 x 256 RGBA 2 x 2 atlas: [0] soft star, [1] glint star, [2] small star, [3] soft mote; no tiling",
    "shooting_star": "256 x 64 RGBA, u along the streak (head at u 0.057), v across, alpha; no tiling",
    "wish_star": "256 x 256 RGBA planar (+-1.4 studs), star + soft glow, alpha; no tiling",
    "sky_rift": "512 x 512 RGBA planar (+-20 studs), ring + radial streaks, alpha; no tiling",
}


# =====================================================================================================================
# meshes: lists of triangles [((x, y, z), (u, v_down)) x 3] in ROBLOX axes (+Y up, front = -Z)
# =====================================================================================================================
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    l = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def quad(tris, p, uv, hint):
    for (i, j, k) in ((0, 1, 2), (0, 2, 3)):
        n = cross(sub(p[j], p[i]), sub(p[k], p[i]))
        if dot(n, hint) < 0:
            j, k = k, j
        tris.append(((p[i], uv[i]), (p[j], uv[j]), (p[k], uv[k])))


def tri(tris, p, uv, hint):
    n = cross(sub(p[1], p[0]), sub(p[2], p[0]))
    order = (0, 1, 2) if dot(n, hint) >= 0 else (0, 2, 1)
    tris.append(tuple((p[i], uv[i]) for i in order))


# aurora: centreline P0..P3 (XZ, y = 0), height, lean (top edge pushed toward +Z = away from the viewer), seed
AURORA = {
    "aurora_a": {"bez": [(-300, 0, 0), (-100, 0, -110), (100, 0, 110), (300, 0, 0)], "height": 120, "lean": 22, "seed": 1},
    "aurora_b": {"bez": [(-300, 0, 0), (-110, 0, 95), (110, 0, -85), (300, 0, 0)], "height": 105, "lean": 18, "seed": 2},
    "aurora_c": {"bez": [(-300, 0, 0), (-80, 0, -70), (120, 0, 60), (300, 0, 0)], "height": 135, "lean": 26, "seed": 3},
}
AURORA_SEG = 36


def bez(P, t):
    m = 1 - t
    return tuple(m ** 3 * P[0][k] + 3 * m * m * t * P[1][k] + 3 * m * t * t * P[2][k] + t ** 3 * P[3][k] for k in range(3))


def mesh_aurora(name):
    d = AURORA[name]
    P, Hh, lean, s = d["bez"], d["height"], d["lean"], d["seed"]
    rows = (0.0, 0.45, 1.0)
    cols = []
    for i in range(AURORA_SEG + 1):
        t = i / AURORA_SEG
        c = bez(P, t)
        hh = Hh * (0.14 + 0.86 * math.sin(math.pi * t) ** 0.7) * (1 + 0.10 * math.sin(2 * math.pi * 2.3 * t + s))
        yb = 7 * math.sin(2 * math.pi * 1.5 * t + 1.7 * s)
        col = []
        for r in rows:
            col.append(((c[0], yb + r * hh, c[2] + lean * r ** 1.5), (t, 1 - r)))
        cols.append(col)
    tris = []
    for i in range(AURORA_SEG):
        for k in range(len(rows) - 1):
            a, b = cols[i][k], cols[i + 1][k]
            c_, d_ = cols[i + 1][k + 1], cols[i][k + 1]
            quad(tris, [a[0], b[0], c_[0], d_[0]], [a[1], b[1], c_[1], d_[1]], (0, 0, -1))
    return tris


MOON_R, MOON_D = 40.0, 18.0


def mesh_moon():
    seg, rings = 12, 5

    def P(j, k):
        ph = (math.pi / 2) * k / rings
        th = 2 * math.pi * (j % seg) / seg
        x, y = MOON_R * math.sin(ph) * math.cos(th), MOON_R * math.sin(ph) * math.sin(th)
        return (x, y, -MOON_D * math.cos(ph)), ((x / MOON_R + 1) / 2, (1 - y / MOON_R) / 2)
    t = []
    for k in range(rings):
        for j in range(seg):
            a, b, c, d = P(j, k), P(j + 1, k), P(j + 1, k + 1), P(j, k + 1)
            if k == 0:
                tri(t, [a[0], c[0], d[0]], [a[1], c[1], d[1]], (0, 0, -1))
            else:
                quad(t, [a[0], b[0], c[0], d[0]], [a[1], b[1], c[1], d[1]], (0, 0, -1))
    return t


def mesh_moon_halo():
    t, n = [], 32
    radii = (38.0, 60.0, 120.0)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for r0, r1 in zip(radii, radii[1:]):
            v0, v1 = 1 - (r0 - 38) / 82, 1 - (r1 - 38) / 82
            p = [(r0 * math.cos(a0), r0 * math.sin(a0), 1.5), (r1 * math.cos(a0), r1 * math.sin(a0), 1.5),
                 (r1 * math.cos(a1), r1 * math.sin(a1), 1.5), (r0 * math.cos(a1), r0 * math.sin(a1), 1.5)]
            quad(t, p, [(i / n, v0), (i / n, v1), ((i + 1) / n, v1), ((i + 1) / n, v0)], (0, 0, -1))
    return t


def atlas_uv(cell):
    row, col = divmod(cell, 2)
    e = 0.004
    u0, u1 = col / 2 + e, (col + 1) / 2 - e
    v0, v1 = row / 2 + e, (row + 1) / 2 - e
    return [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]       # corners: bottom-left, bottom-right, top-right, top-left


STAR_R = 700.0


def mesh_starfield():
    rng = np.random.default_rng(941)
    t = []
    pts = []
    tries = 0
    while len(pts) < 150 and tries < 20000:
        tries += 1
        az = math.radians(rng.uniform(-60, 60))
        el = math.asin(rng.uniform(math.sin(math.radians(7)), math.sin(math.radians(60))))
        dirv = (math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el))
        if any(dot(dirv, q[0]) > math.cos(math.radians(2.2)) for q in pts):
            continue                                           # keep stars apart (no clumps)
        roll = rng.random()
        if roll < 0.08:
            size, cell = rng.uniform(8, 11), 1                 # a few bright glint stars
        elif roll < 0.35:
            size, cell = rng.uniform(4.5, 7), 0
        else:
            size, cell = rng.uniform(2.6, 4.2), 2
        pts.append((dirv, size, cell))
    for dirv, size, cell in pts:
        c = (dirv[0] * STAR_R, dirv[1] * STAR_R, dirv[2] * STAR_R)
        right = norm(cross((0, 1, 0), dirv))
        up = cross(dirv, right)
        h = size / 2
        p = [tuple(c[k] + (-right[k] - up[k]) * h for k in range(3)), tuple(c[k] + (right[k] - up[k]) * h for k in range(3)),
             tuple(c[k] + (right[k] + up[k]) * h for k in range(3)), tuple(c[k] + (-right[k] + up[k]) * h for k in range(3))]
        quad(t, p, atlas_uv(cell), (-dirv[0], -dirv[1], -dirv[2]))
    return t


def mesh_shooting_star():
    xs = [-0.06, 0.0, 0.06, 0.15, 0.3, 0.5, 0.75, 1.0]
    hw = [0.05, 0.06, 0.045, 0.034, 0.026, 0.018, 0.010, 0.004]
    t = []
    for i in range(len(xs) - 1):
        u0, u1 = (xs[i] + 0.06) / 1.06, (xs[i + 1] + 0.06) / 1.06
        p = [(xs[i], -hw[i], 0), (xs[i + 1], -hw[i + 1], 0), (xs[i + 1], hw[i + 1], 0), (xs[i], hw[i], 0)]
        quad(t, p, [(u0, 1), (u1, 1), (u1, 0), (u0, 0)], (0, 0, -1))
    return t


def mesh_wish_star():
    t = []
    g = 1.4
    card = [(-g, -g, 0.05), (g, -g, 0.05), (g, g, 0.05), (-g, g, 0.05)]
    quad(t, card, [(0, 1), (1, 1), (1, 0), (0, 0)], (0, 0, -1))

    def uv(x, y):
        return ((x / g + 1) / 2, (1 - y / g) / 2)
    pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = 1.0 if k % 2 == 0 else 0.45
        pts.append((r * math.cos(a), r * math.sin(a)))
    apex = (0.0, 0.0, -0.25)
    for k in range(10):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 10]
        tri(t, [(x0, y0, 0), (x1, y1, 0), apex], [uv(x0, y0), uv(x1, y1), uv(0, 0)], (0, 0, -1))
    return t


RIFT_R = 20.0


def mesh_sky_rift():
    n = 32
    radii = (0.0, 5.0, 12.0, 20.0)
    t = []

    def uv(x, z):
        return ((x / RIFT_R + 1) / 2, (z / RIFT_R + 1) / 2)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for r0, r1 in zip(radii, radii[1:]):
            p0 = (r0 * math.cos(a0), 0, r0 * math.sin(a0)); p1 = (r1 * math.cos(a0), 0, r1 * math.sin(a0))
            p2 = (r1 * math.cos(a1), 0, r1 * math.sin(a1)); p3 = (r0 * math.cos(a1), 0, r0 * math.sin(a1))
            if r0 == 0:
                tri(t, [p0, p1, p2], [uv(p0[0], p0[2]), uv(p1[0], p1[2]), uv(p2[0], p2[2])], (0, -1, 0))
            else:
                quad(t, [p0, p1, p2, p3], [uv(q[0], q[2]) for q in (p0, p1, p2, p3)], (0, -1, 0))
    return t


def mesh_falling_motes():
    rng = np.random.default_rng(951)
    t = []
    n = 36
    for k in range(n):
        y = (k + rng.uniform(0.15, 0.85)) / n * 30.0
        ang = k * 2.39996 + rng.uniform(-0.3, 0.3)
        rad = 4.5 * math.sqrt(rng.uniform(0.05, 1.0))
        c = (rad * math.cos(ang), y, rad * math.sin(ang))
        s = (0.9 - 0.45 * y / 30.0) * rng.uniform(0.6, 1.0)
        cell = 3 if rng.random() < 0.6 else 0
        h = s / 2
        uvq = atlas_uv(cell)
        quad(t, [(c[0] - h, c[1] - h, c[2]), (c[0] + h, c[1] - h, c[2]), (c[0] + h, c[1] + h, c[2]), (c[0] - h, c[1] + h, c[2])],
             uvq, (0, 0, -1))
        quad(t, [(c[0], c[1] - h, c[2] + h), (c[0], c[1] - h, c[2] - h), (c[0], c[1] + h, c[2] - h), (c[0], c[1] + h, c[2] + h)],
             uvq, (-1, 0, 0))
    return t


CLOUDS = {
    "cloud_a": [(0, 0, 0, 46, 28, 32), (42, 0, 6, 34, 21, 26), (-40, 0, -5, 32, 18, 24), (12, 0, -8, 30, 33, 22)],
    "cloud_b": [(0, 0, 0, 38, 24, 28), (36, 0, -4, 30, 17, 22), (-30, 0, 6, 28, 20, 22)],
    "cloud_c": [(0, 0, 0, 52, 22, 30), (48, 0, 4, 30, 15, 22), (-50, 0, -2, 34, 18, 26), (-10, 0, 8, 26, 28, 20)],
}


def mesh_cloud(name):
    t = []
    seg, rings = 8, 3
    for li, (cx, cy, cz, rx, ry, rz) in enumerate(CLOUDS[name]):
        rot = 0.4 * li

        def P(j, k):
            th = (math.pi / 2) * k / rings                 # 0 at the top pole .. 90 deg at the flat base
            ph = 2 * math.pi * (j % seg) / seg + rot
            wob = 1.0 + 0.08 * math.sin(3 * ph + li) * math.sin(th)
            return (cx + rx * wob * math.sin(th) * math.cos(ph), cy + ry * math.cos(th), cz + rz * wob * math.sin(th) * math.sin(ph))
        centre = (cx, cy + ry * 0.35, cz)
        for k in range(rings):
            for j in range(seg):
                a, b, c, d = P(j, k), P(j + 1, k), P(j + 1, k + 1), P(j, k + 1)
                if k == 0:
                    tri(t, [a, c, d], [(0, 0)] * 3, sub(((a[0] + c[0] + d[0]) / 3, (a[1] + c[1] + d[1]) / 3, (a[2] + c[2] + d[2]) / 3), centre))
                else:
                    quad(t, [a, b, c, d], [(0, 0)] * 4, sub(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, (a[2] + c[2]) / 2), centre))
        base = (cx, 0.0, cz)
        for j in range(seg):
            a, b = P(j, rings), P(j + 1, rings)
            tri(t, [base, a, b], [(0, 0)] * 3, (0, -1, 0))
    return t


MESHES = {
    "aurora_a": lambda: mesh_aurora("aurora_a"), "aurora_b": lambda: mesh_aurora("aurora_b"),
    "aurora_c": lambda: mesh_aurora("aurora_c"), "moon": mesh_moon, "moon_halo": mesh_moon_halo,
    "starfield": mesh_starfield, "shooting_star": mesh_shooting_star, "wish_star": mesh_wish_star,
    "sky_rift": mesh_sky_rift, "falling_motes": mesh_falling_motes,
    "cloud_a": lambda: mesh_cloud("cloud_a"), "cloud_b": lambda: mesh_cloud("cloud_b"), "cloud_c": lambda: mesh_cloud("cloud_c"),
}
NAMES = list(MESHES)
DOUBLE = {n: not n.startswith("cloud") for n in NAMES}
TEX_OF = {"aurora_a": "aurora_a", "aurora_b": "aurora_b", "aurora_c": "aurora_a", "moon": "moon", "moon_halo": "moon_halo",
          "starfield": "star_atlas", "shooting_star": "shooting_star", "wish_star": "wish_star", "sky_rift": "sky_rift",
          "falling_motes": "star_atlas"}
TINT = {  # suggested VertexColor tint (sRGB 0..255) before the brightness multiplier
    "aurora_a": [150, 242, 200], "aurora_b": [120, 220, 230], "aurora_c": [175, 160, 245], "moon": [255, 246, 222],
    "moon_halo": [205, 220, 255], "starfield": [235, 240, 255], "shooting_star": [230, 240, 255], "wish_star": [255, 236, 170],
    "sky_rift": [235, 160, 255], "falling_motes": [255, 225, 250],
    "cloud_a": [255, 255, 255], "cloud_b": [255, 255, 255], "cloud_c": [255, 255, 255],
}
INFO = {
    "aurora_a": "curtain ribbon 600 long; front -Z (viewer side), top leans +Z; pivot bottom centre of the curve",
    "aurora_b": "curtain ribbon, opposite S", "aurora_c": "curtain ribbon, tallest (135)",
    "moon": "faceted dome, diameter 80, front -Z (bulges toward -Z); pivot disc centre; point LookVector at the viewer",
    "moon_halo": "annulus r 38..120 at z +1.5 (behind the moon); same pivot and orientation as the moon",
    "starfield": "150 star quads, dome radius 700, azimuth -60..60 around -Z, elevation 7..60; pivot = dome centre",
    "shooting_star": "streak 1.06 long: head at origin, tail +X; flat in XY, front -Z; fly toward -X",
    "wish_star": "5-point star radius 1 + glow card 2.8 square; flat in XY, front -Z (centre raised toward -Z)",
    "sky_rift": "flat disc radius 20 in XZ at y 0, front -Y (seen from below); pivot centre",
    "falling_motes": "36 crossed-quad motes, column r <= 4.5, y 0..30; pivot bottom centre",
    "cloud_a": "flat-bottomed cloud, ~170 x 33 x 72, base at y 0; untextured, lit", "cloud_b": "flat-bottomed cloud, smaller",
    "cloud_c": "flat-bottomed cloud, long and low",
}


def to_rbx_verts(tris, double):
    verts, faces = [], []
    for s in ([1, -1] if double else [1]):
        for tr in tris:
            order = (0, 1, 2) if s > 0 else (0, 2, 1)
            pts = [tr[i] for i in order]
            n = norm(cross(sub(pts[1][0], pts[0][0]), sub(pts[2][0], pts[0][0])))
            base = len(verts)
            for p, uv in pts:
                verts.append((p, n, uv, (255, 255, 255)))
            faces.append((base, base + 1, base + 2))
    return verts, faces


# =====================================================================================================================
# export
# =====================================================================================================================
def export_all():
    for d in (OUT_MESH, OUT_TEX):
        os.makedirs(d, exist_ok=True)
    man = {
        "format": "hac-nightsky-v1/1", "generator": "art/blender/hac_nightsky_v1.py", "blender": bpy.app.version_string,
        "mesh_id_prefix": "rbxasset://HAC/nightsky_v1/", "texture_revision": TEXREV,
        "axes": "Roblox axes, studs at SpecialMesh.Scale 1, +Y up, front -Z unless the piece says otherwise",
        "copy": "content/HAC/nightsky_v1/ <- art/export/nightsky_v1/rbxmesh/*.mesh + art/export/nightsky_v1/tex/*.png",
        "textures": {}, "meshes": {}, "aurora_beams": {},
    }
    for tname, fn in TEXTURES.items():
        val, a = fn()
        tfile = "ns_%s_%s.png" % (tname, TEXREV)
        write_png(os.path.join(OUT_TEX, tfile), val, a)
        h, w = a.shape
        entry = {"file": tfile, "size": [w, h], "alpha": True, "info": TEX_INFO[tname],
                 "alpha_coverage": round(float((a > 0.03).mean()), 3)}
        if tname.startswith("aurora"):
            entry["tiles_u"] = True
            entry["wrap_ratio_alpha"] = round(wrap_ratio(a), 3)
        man["textures"][tname] = entry
        print("  tex %-16s %dx%d cover %.2f %s" % (tname, w, h, entry["alpha_coverage"], entry.get("wrap_ratio_alpha", "")))
    total = 0
    for name in NAMES:
        tris = MESHES[name]()
        verts, faces = to_rbx_verts(tris, DOUBLE[name])
        mfile = "ns_%s.mesh" % name
        mpath = os.path.join(OUT_MESH, mfile)
        rbx.write_mesh(mpath, verts, faces, color=False)
        info = rbx.check_mesh(mpath)
        assert info["vertex_size"] == 36 and info["faces"] == len(faces), (name, info)
        tex = TEX_OF.get(name)
        man["meshes"][name] = {"mesh": mfile, "texture": ("ns_%s_%s.png" % (tex, TEXREV)) if tex else None,
                               "tris": info["faces"], "verts": info["verts"], "double_sided": DOUBLE[name],
                               "bbox": [info["bbox_min"], info["bbox_max"]], "size": info["size"],
                               "tint": TINT[name], "info": INFO[name]}
        total += info["faces"]
        print("  mesh %-15s tris %4d size %s" % (name, info["faces"], info["size"]))
    man["total_tris"] = total
    for name, d in AURORA.items():
        P = d["bez"]
        c0 = math.dist(P[0], P[1]); c1 = math.dist(P[2], P[3])
        man["aurora_beams"][name] = {
            "P0": P[0], "P1": P[1], "P2": P[2], "P3": P[3], "height": d["height"],
            "Attachment0": {"position": P[0], "x_axis": list(norm(sub(P[1], P[0])))}, "CurveSize0": round(c0, 2),
            "Attachment1": {"position": P[3], "x_axis": list(norm(sub(P[3], P[2])))}, "CurveSize1": round(c1, 2),
            "note": "Beam ribbon centre runs along this curve; lift both attachments by height/2 (Width0 = Width1 = height)",
        }
    print("  total tris %d" % total)
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(man, fh, indent=1)
        fh.write("\n")
    return man


# =====================================================================================================================
# flat texture previews (numpy only)
# =====================================================================================================================
def load_tex(tname):
    val, a = TEXTURES[tname]()
    if val.ndim == 2:
        val = np.dstack([val, val, val])
    return val, a


def over(bg, rgb, a):
    return bg * (1 - a[..., None]) + rgb * a[..., None]


def fit(img, a, w, h):
    """nearest-neighbour resize to (h, w)"""
    ys = (np.arange(h) * img.shape[0] / h).astype(int)
    xs = (np.arange(w) * img.shape[1] / w).astype(int)
    return img[ys][:, xs], a[ys][:, xs]


def texture_sheet():
    """each texture: left over black with its suggested tint (the emissive read), right over a grey checker (alpha)"""
    order = ["aurora_a", "aurora_b", "aurora_a_color", "aurora_b_color", "moon", "moon_halo", "star_atlas",
             "shooting_star", "wish_star", "sky_rift"]
    tint = {"aurora_a": TINT["aurora_a"], "aurora_b": TINT["aurora_b"], "moon": TINT["moon"], "moon_halo": TINT["moon_halo"],
            "star_atlas": TINT["starfield"], "shooting_star": TINT["shooting_star"], "wish_star": TINT["wish_star"],
            "sky_rift": TINT["sky_rift"]}
    rows = []
    W = 2 * 1024 + 48
    for tn in order:
        rgb, a = load_tex(tn)
        h, w = a.shape
        sc = min(1024 / w, 256 / h) if h <= w / 2 else 256 / h
        tw, th = int(w * sc), int(h * sc)
        rgb, a = fit(rgb, a, tw, th)
        t = np.array(tint.get(tn, [255, 255, 255])) / 255.0
        left = over(np.zeros((th, tw, 3)), rgb * t[None, None, :], a)
        yy, xx = np.mgrid[0:th, 0:tw]
        chk = np.where(((yy // 16) + (xx // 16)) % 2 == 0, 0.32, 0.22)
        right = over(np.dstack([chk, chk, chk]), rgb, a)
        row = np.full((th + 24, W, 3), 0.06)
        row[12:12 + th, 16:16 + tw] = left
        row[12:12 + th, 32 + 1024:32 + 1024 + tw] = right
        rows.append(row)
    img = np.concatenate(rows, axis=0)
    path = os.path.join(EVID, "B09_textures_flat.png")
    write_png(path, img)
    return path


def scroll_strip():
    """five frames of the colour-baked aurora scrolled by 0, 1/5 .. 4/5 of a tile, each shown TWO tiles wide so the wrap
    seam sits in the middle of every frame (a tick marks it); a seam would show as a vertical cut there"""
    rgb, a = load_tex("aurora_a_color")
    frames = []
    for k in range(5):
        sh = int(round(k * rgb.shape[1] / 5))
        r2 = np.roll(rgb, -sh, axis=1); a2 = np.roll(a, -sh, axis=1)
        r2 = np.concatenate([r2, r2], axis=1); a2 = np.concatenate([a2, a2], axis=1)
        r2, a2 = fit(r2, a2, 2048, 256)
        f = over(np.zeros((256, 2048, 3)) + np.array([0.01, 0.015, 0.04]), r2 * 1.15, a2)
        f[:8, 1023:1025] = 0.7                                   # tick at the wrap seam
        f[-8:, 1023:1025] = 0.7
        frames.append(np.pad(f, ((10, 10), (0, 0), (0, 0)), constant_values=0.0))
    img = np.concatenate(frames, axis=0)
    path = os.path.join(EVID, "B09_aurora_scroll_strip.png")
    write_png(path, img)
    return path


# =====================================================================================================================
# Blender scene, materials, previews
# =====================================================================================================================
def srgb_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin3(rgb255):
    return tuple(srgb_lin(c / 255.0) for c in rgb255)


def get_image(tname):
    path = os.path.join(OUT_TEX, "ns_%s_%s.png" % (tname, TEXREV))
    key = os.path.basename(path)
    img = bpy.data.images.get(key)
    if img is None:
        img = bpy.data.images.load(path)
    else:
        img.filepath = path
        img.reload()
    img.alpha_mode = "STRAIGHT"
    return img


def fx_material(key, tname, tint255, strength, additive=False):
    """emissive textured material. additive=True mimics a Beam with LightEmission 1; else alpha blend (SpecialMesh)"""
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = get_image(tname)
    tex.interpolation = "Linear"
    mul = nt.nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    mul.inputs[2].default_value = (*lin3(tint255), 1.0)
    nt.links.new(tex.outputs["Color"], mul.inputs[1])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(mul.outputs[0], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    if additive:
        mth = nt.nodes.new("ShaderNodeMath")
        mth.operation = "MULTIPLY"
        mth.inputs[1].default_value = strength
        nt.links.new(tex.outputs["Alpha"], mth.inputs[0])
        nt.links.new(mth.outputs[0], em.inputs["Strength"])
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(tr.outputs[0], add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs["Surface"])
    else:
        em.inputs["Strength"].default_value = strength
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def plain_material(key, rgb, rough=0.9, emit=None, strength=0.0):
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.2
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def blender_mesh(name, tris):
    verts, faces, uvs = [], [], []
    for tr in tris:
        b = len(verts)
        for p, uv in tr:
            verts.append((p[0], -p[2], p[1]))                 # Roblox (x, y, z) -> Blender (x, -z, y)
            uvs.append((uv[0], 1 - uv[1]))
        faces.append((b, b + 1, b + 2))
    me = bpy.data.meshes.new("ns_" + name)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    me.update()
    return me


MESH_CACHE = {}


def piece(coll, name, mat, pos=(0, 0, 0), yaw=0.0, scale=1.0, look_at=None, rot_blender=None):
    """place a kit piece at a ROBLOX position / yaw (degrees about +Y) / uniform scale"""
    if name not in MESH_CACHE:
        MESH_CACHE[name] = blender_mesh(name, MESHES[name]())
    me = MESH_CACHE[name]
    ob = bpy.data.objects.new("ns_%s_%d" % (name, len(coll.objects)), me)
    ob.data = me
    if mat is not None:
        if not me.materials:
            me.materials.append(mat)
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mat
    ob.location = (pos[0], -pos[2], pos[1])
    if look_at is not None:
        d = Vector((look_at[0] - pos[0], -(look_at[2] - pos[2]), look_at[1] - pos[1]))
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = d.to_track_quat("Y", "Z")          # Roblox front (-Z) = Blender +Y
    elif rot_blender is not None:
        ob.rotation_euler = rot_blender
    else:
        ob.rotation_euler = (0, 0, math.radians(yaw))
    ob.scale = (scale, scale, scale)
    ob.visible_shadow = False
    coll.objects.link(ob)
    return ob


def engine_name():
    items = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    return "BLENDER_EEVEE" if "BLENDER_EEVEE" in items else "BLENDER_EEVEE_NEXT"


def new_scene(name, res=(1600, 900)):
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name)
    sc.render.engine = engine_name()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    return sc


def add_bloom(sc, threshold=0.9, strength=0.45, size=7):
    """Blender 5 compositor: a CompositorNodeTree group assigned to scene.compositing_node_group (vault gotchas)"""
    try:
        ng = bpy.data.node_groups.new(sc.name + "_comp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        rl.scene = sc
        gl = ng.nodes.new("CompositorNodeGlare")
        go = ng.nodes.new("NodeGroupOutput")
        for k, v in (("Type", "Bloom"), ("Threshold", threshold), ("Strength", strength), ("Size", size), ("Quality", "Medium")):
            try:
                gl.inputs[k].default_value = v
            except Exception:
                try:
                    setattr(gl, k.lower(), v if k != "Type" else "BLOOM")
                except Exception:
                    pass
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], go.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
    except Exception as e:
        print("bloom skipped:", e)


def night_world(sc, day=False):
    w = bpy.data.worlds.new(sc.name + "_w")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    el = ramp.color_ramp.elements
    if day:
        el[0].position, el[0].color = 0.0, (0.55, 0.68, 0.85, 1)
        el[1].position, el[1].color = 0.45, (0.18, 0.36, 0.72, 1)
    else:   # Roblox-like night: navy, lighter toward the horizon (the A26 / A14 captures)
        el[0].position, el[0].color = 0.0, (0.020, 0.034, 0.075, 1)
        el[1].position, el[1].color = 0.42, (0.0035, 0.0065, 0.022, 1)
    col = ramp.outputs["Color"]
    if not day:  # faint tiny stars standing in for the built-in Sky stars (StarCount)
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 260.0
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.035
        mr.inputs["From Max"].default_value = 0.0
        nt.links.new(vor.outputs["Distance"], mr.inputs["Value"])
        rnd = nt.nodes.new("ShaderNodeMath"); rnd.operation = "GREATER_THAN"; rnd.inputs[1].default_value = 0.82
        nt.links.new(vor.outputs["Color"], rnd.inputs[0])
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
        nt.links.new(mr.outputs["Result"], m1.inputs[0]); nt.links.new(rnd.outputs[0], m1.inputs[1])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 0.18
        nt.links.new(m1.outputs[0], m2.inputs[0])
        add = nt.nodes.new("ShaderNodeMixRGB"); add.blend_type = "ADD"; add.inputs[0].default_value = 1.0
        nt.links.new(col, add.inputs[1])
        cmb = nt.nodes.new("ShaderNodeCombineXYZ")
        for k in "XYZ":
            nt.links.new(m2.outputs[0], cmb.inputs[k])
        nt.links.new(cmb.outputs[0], add.inputs[2])
        col = add.outputs[0]
    nt.links.new(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    sc.world = w


def materials():
    M = {}
    M["aurora_a"] = fx_material("m_aurora_a", "aurora_a_color", (255, 255, 255), 2.2, additive=True)
    M["aurora_b"] = fx_material("m_aurora_b", "aurora_b_color", (225, 245, 255), 1.8, additive=True)
    M["aurora_c"] = fx_material("m_aurora_c", "aurora_a_color", (215, 205, 255), 1.4, additive=True)
    M["aurora_grey"] = fx_material("m_aurora_grey", "aurora_a", TINT["aurora_a"], 2.0, additive=True)
    M["moon"] = fx_material("m_moon", "moon", TINT["moon"], 1.6)
    M["moon_halo"] = fx_material("m_moon_halo", "moon_halo", TINT["moon_halo"], 1.0, additive=True)
    M["starfield"] = fx_material("m_stars", "star_atlas", TINT["starfield"], 2.6, additive=True)
    M["shooting_star"] = fx_material("m_shoot", "shooting_star", TINT["shooting_star"], 3.2, additive=True)
    M["wish_star"] = fx_material("m_wish", "wish_star", TINT["wish_star"], 2.6)
    M["sky_rift"] = fx_material("m_rift", "sky_rift", TINT["sky_rift"], 2.4, additive=True)
    M["falling_motes"] = fx_material("m_motes", "star_atlas", TINT["falling_motes"], 3.0, additive=True)
    M["cloud"] = plain_material("m_cloud", (0.92, 0.93, 0.96), 1.0)
    return M


# ---------------------------------------------------------------------------------------------------- the piece sheet
SHEET = [  # (piece, material key, blender rotation (deg) or None, label)
    ("aurora_a", "aurora_grey", None, "aurora_a (grey tex, tinted)"), ("aurora_b", "aurora_b", None, "aurora_b (colour tex)"),
    ("aurora_c", "aurora_c", None, "aurora_c (colour tex)"), ("moon", "moon", None, "moon + halo"),
    ("starfield", "starfield", (90 + 25, 0, 0), "starfield (dome section)"), ("shooting_star", "shooting_star", (0, 0, 0), "shooting_star"),
    ("wish_star", "wish_star", None, "wish_star"), ("sky_rift", "sky_rift", (90, 0, 0), "sky_rift (seen from below)"),
    ("falling_motes", "falling_motes", None, "falling_motes"), ("cloud_a", "cloud", None, "cloud_a (lit, untextured)"),
    ("cloud_b", "cloud", None, "cloud_b"), ("cloud_c", "cloud", None, "cloud_c"),
]


def label(coll, text, x, z, size=0.16):
    cu = bpy.data.curves.new("lbl_" + text, "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.size = size
    ob = bpy.data.objects.new("lbl_" + text, cu)
    m = bpy.data.materials.get("lbl_mat") or bpy.data.materials.new("lbl_mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.7, 0.7, 0.72, 1)
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    ob.data.materials.append(m)
    ob.location = (x, 5, z)
    ob.rotation_euler = (math.radians(90), 0, math.radians(180))
    coll.objects.link(ob)


def piece_sheet(M):
    sc = new_scene("ns_sheet", (2000, 1500))
    w = bpy.data.worlds.new("ns_sheet_w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0, 0.0, 0.0, 1)
    sc.world = w
    coll = sc.collection
    sun = bpy.data.lights.new("sheet_sun", "SUN")
    sun.energy = 3.0
    so = bpy.data.objects.new("sheet_sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(200))
    coll.objects.link(so)
    cols, sx, sz = 4, 3.4, 3.4
    for k, (nm, mk, rot, txt) in enumerate(SHEET):
        r, c = divmod(k, cols)
        x = (cols - 1 - c) * sx - (cols - 1) * sx / 2        # camera looks along -Y: image right = world -X
        z = -r * sz + sz
        tris = MESHES[nm]()
        xs = [p[0] for tr in tris for p, _ in tr]; ys = [p[1] for tr in tris for p, _ in tr]; zs = [p[2] for tr in tris for p, _ in tr]
        span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
        s = 2.7 / (240.0 if nm == "moon" else span)
        cx, cy, cz = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2
        ob = piece(coll, nm, M[mk], scale=s)
        if rot is not None:
            ob.rotation_euler = tuple(math.radians(a) for a in rot)
            # re-centre: rotate the centre offset with the object
            from mathutils import Euler
            off = Euler(ob.rotation_euler).to_matrix() @ Vector((cx * s, -cz * s, cy * s))
            ob.location = (x - off.x, -off.y, z - off.z)
        else:
            ob.rotation_euler = (0, 0, math.radians(20))     # front (-Z = Blender +Y) faces the camera; a little yaw shows depth
            from mathutils import Euler
            off = Euler(ob.rotation_euler).to_matrix() @ Vector((cx * s, -cz * s, cy * s))
            ob.location = (x - off.x, -off.y, z - off.z)
        if nm == "moon":
            h = piece(coll, "moon_halo", M["moon_halo"], scale=s)
            h.rotation_euler = ob.rotation_euler
            h.location = ob.location
        label(coll, txt, x, z - 1.55)
    cam = bpy.data.cameras.new("sheet_cam")
    cam.type = "ORTHO"
    cam.ortho_scale = cols * sx + 0.2
    co = bpy.data.objects.new("sheet_cam", cam)
    co.location = (0, 30, 0)
    co.rotation_euler = (math.radians(90), 0, math.radians(180))
    coll.objects.link(co)
    sc.camera = co
    add_bloom(sc, 0.85, 0.35, 6)
    path = os.path.join(EVID, "B09_pieces_sheet.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return path


# ---------------------------------------------------------------------------------------------- the composed scenes
EYE = (0.0, 9.0, 30.0)          # player camera: a little above eye height, at the map centre's south edge of the row
MOON_POS = None


def sky_placement():
    """world placement used by the previews AND written into the usage note (Roblox coordinates, map centre = 0,0,0)"""
    az, el, dist = math.radians(42), math.radians(27), 900.0
    moon = (dist * math.sin(az) * math.cos(el), dist * math.sin(el), -dist * math.cos(az) * math.cos(el))
    return {
        "aurora": [("aurora_a", (-40, 95, -820), 0, 1.35), ("aurora_b", (470, 125, -560), -45, 1.1),
                   ("aurora_c", (-420, 105, -660), 32, 1.0)],
        "moon": moon,
        "stars_yaw": [0, 120, 240],
    }


def build_town(coll, M, houses=True):
    ground = plain_material("m_snow", (0.62, 0.66, 0.74), 0.95)
    bpy.ops.mesh.primitive_plane_add(size=6000)
    g = bpy.context.active_object
    for c in g.users_collection:
        c.objects.unlink(g)
    coll.objects.link(g)
    g.data.materials.append(ground)
    hill = plain_material("m_hill", (0.13, 0.16, 0.22), 1.0)
    hill_snow = plain_material("m_hill_snow", (0.45, 0.5, 0.6), 1.0)
    rng = np.random.default_rng(961)
    for k in range(16):                                    # far ridge ring at ~620 studs (B08's mountains stand in)
        az = math.radians(-100 + k * 200 / 15 + rng.uniform(-4, 4))
        d = 620 + rng.uniform(-30, 40)
        h = rng.uniform(55, 105)
        bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=rng.uniform(120, 190), depth=h * 2, location=(d * math.sin(az), d * math.cos(az), 0))
        cone = bpy.context.active_object
        for c in cone.users_collection:
            c.objects.unlink(cone)
        coll.objects.link(cone)
        cone.data.materials.append(hill if k % 3 else hill_snow)
    if not houses:
        return
    wall = plain_material("m_wall", (0.55, 0.42, 0.36), 0.9)
    wall2 = plain_material("m_wall2", (0.40, 0.45, 0.55), 0.9)
    roof = plain_material("m_roof", (0.80, 0.84, 0.92), 0.9)
    win = plain_material("m_win", (0.1, 0.07, 0.03), 0.6, emit=(1.0, 0.62, 0.28), strength=7.0)
    for i, x in enumerate((-46, -24, -2, 20, 42)):
        z = -40 - 6 * (i % 2)
        hb = (x, -z, 0)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, -z, 3.5))
        b = bpy.context.active_object; b.scale = (10, 8, 7)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=8.2, depth=5, location=(x, -z, 9.5), rotation=(0, 0, math.radians(45)))
        r = bpy.context.active_object; r.scale = (1.0, 0.82, 1.0)
        for ob, mat in ((b, wall if i % 2 else wall2), (r, roof)):
            for c in ob.users_collection:
                c.objects.unlink(ob)
            coll.objects.link(ob)
            ob.data.materials.append(mat)
        for wx in (-2.5, 2.5):
            bpy.ops.mesh.primitive_plane_add(size=1, location=(x + wx, -z - 4.02, 3.8), rotation=(math.radians(90), 0, 0))
            wo = bpy.context.active_object; wo.scale = (1.6, 1.8, 1)
            for c in wo.users_collection:
                c.objects.unlink(wo)
            coll.objects.link(wo)
            wo.data.materials.append(win)
        pl = bpy.data.lights.new("porch%d" % i, "POINT")
        pl.energy = 900
        pl.color = (1.0, 0.68, 0.38)
        pl.shadow_soft_size = 1.0
        po = bpy.data.objects.new("porch%d" % i, pl)
        po.location = (x, -z - 7, 4)
        coll.objects.link(po)


def moon_light(coll, moon, strength=0.5):
    sun = bpy.data.lights.new("moonlight", "SUN")
    sun.energy = strength
    sun.color = (0.62, 0.72, 1.0)
    try:
        sun.specular_factor = 0
    except Exception:
        pass
    so = bpy.data.objects.new("moonlight", sun)
    d = Vector((moon[0], -moon[2], moon[1])).normalized()
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    coll.objects.link(so)


def eye_camera(coll, sc, eye, yaw_deg, pitch_deg, fov=70):
    cam = bpy.data.cameras.new(sc.name + "_cam")
    cam.sensor_fit = "VERTICAL"
    cam.angle_y = math.radians(fov)            # Roblox FieldOfView is vertical, default 70
    cam.clip_start = 0.5
    cam.clip_end = 6000
    co = bpy.data.objects.new(sc.name + "_cam", cam)
    co.location = (eye[0], -eye[2], eye[1])
    # yaw 0 = looking north (Roblox -Z = Blender +Y); positive yaw turns toward east (+X)
    co.rotation_euler = (math.radians(90 + pitch_deg), 0, math.radians(-yaw_deg))
    coll.objects.link(co)
    sc.camera = co
    return co


def build_sky(coll, M, eye, with_aurora=True, with_moon=True, with_stars=True):
    pl = sky_placement()
    if with_aurora:
        for nm, pos, yaw, s in pl["aurora"]:
            piece(coll, nm, M[nm], pos=pos, yaw=yaw, scale=s)
    if with_moon:
        mp = pl["moon"]
        piece(coll, "moon", M["moon"], pos=mp, look_at=eye)
        piece(coll, "moon_halo", M["moon_halo"], pos=mp, look_at=eye)
    if with_stars:
        for y in pl["stars_yaw"]:
            piece(coll, "starfield", M["starfield"], pos=(eye[0], 0, eye[2]), yaw=y)
    return pl


def render(sc, name):
    path = os.path.join(EVID, "B09_%s.png" % name)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    print("rendered", path)
    return path


def scene_night(M, name, yaw, pitch, extra=None, res=(1600, 900), eye=EYE):
    sc = new_scene("ns_" + name, res)
    night_world(sc)
    coll = sc.collection
    build_town(coll, M)
    pl = build_sky(coll, M, eye)
    moon_light(coll, pl["moon"], 0.55)
    eye_camera(coll, sc, eye, yaw, pitch)
    if extra:
        extra(coll)
    add_bloom(sc)
    return render(sc, name)


def shooting_extra(M):
    def f(coll):
        # head at upper right moving down-left: local +X (tail) points up-right, scale 70 studs
        for pos, sc_, ang in (((200, 300, -640), 130, 24), ((-310, 410, -560), 45, 20)):
            ob = piece(coll, "shooting_star", M["shooting_star"], pos=pos, scale=sc_)
            ob.rotation_mode = "XYZ"
            ob.rotation_euler = (0, math.radians(-ang), 0)   # in the XZ plane facing the camera; tail up-right
    return f


def scene_rift(M, day):
    name = "scene_rift_day" if day else "scene_rift_night"
    sc = new_scene("ns_" + name)
    night_world(sc, day=day)
    coll = sc.collection
    build_town(coll, M)
    eye = (-2 + 0, 11.0, -40 + 46)
    if day:
        sun = bpy.data.lights.new("daysun", "SUN"); sun.energy = 3.2; sun.color = (1.0, 0.95, 0.88)
        so = bpy.data.objects.new("daysun", sun); so.rotation_euler = (math.radians(40), 0, math.radians(150))
        coll.objects.link(so)
        for nm, pos in (("cloud_a", (-260, 230, -620)), ("cloud_b", (180, 260, -700)), ("cloud_c", (420, 210, -520))):
            piece(coll, nm, M["cloud"], pos=pos, yaw=15)
    else:
        pl = build_sky(coll, M, eye)
        moon_light(coll, pl["moon"], 0.55)
    # the middle house is at x -2, z -40 (roof top ~12): rift 26 studs above the roof, motes from the rift to the roof
    piece(coll, "sky_rift", M["sky_rift"], pos=(-2, 40, -40), yaw=10, scale=1.0)
    piece(coll, "falling_motes", M["falling_motes"], pos=(-2, 10, -40), yaw=0, scale=1.0)
    piece(coll, "wish_star", M["wish_star"], pos=(-2, 15.5, -40), look_at=eye, scale=1.3)
    eye_camera(coll, sc, eye, 0, 27)
    add_bloom(sc)
    return render(sc, name)


def main():
    os.makedirs(EVID, exist_ok=True)
    if MODE in ("all", "export"):
        export_all()
        print("textures:", texture_sheet())
        print("scroll:", scroll_strip())
    M = materials()
    if MODE in ("all", "sheet"):
        print("sheet:", piece_sheet(M))
    if MODE in ("all", "scenes"):
        jobs = {
            "scene_north": lambda: scene_night(M, "scene_north", 0, 14),
            "scene_gate": lambda: scene_night(M, "scene_gate", 72, 12, eye=(-95.0, 9.0, -12.0)),
            "scene_shooting_star": lambda: scene_night(M, "scene_shooting_star", 10, 18, shooting_extra(M)),
            "scene_rift_night": lambda: scene_rift(M, False),
            "scene_rift_day": lambda: scene_rift(M, True),
        }
        for k, fn in jobs.items():
            if ONLY is None or ONLY == k:
                fn()
    # keep a light .blend: the export scene with every piece at the origin row
    sc = bpy.data.scenes.get("Scene")
    if sc:
        for ob in list(sc.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        for k, nm in enumerate(NAMES):
            mk = {"aurora_a": "aurora_grey", "cloud_a": "cloud", "cloud_b": "cloud", "cloud_c": "cloud"}.get(nm, nm)
            piece(sc.collection, nm, M.get(mk, M["cloud"]), pos=(k * 50, 0, 0), scale=0.05 if nm.startswith(("aurora", "starfield", "cloud", "moon")) else 1.0)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("DONE", MODE)


main()
