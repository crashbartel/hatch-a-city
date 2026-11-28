"""Hatch a City - mesh VFX pack v1 (worker 10, Suburban pass). Blender 5.2, deterministic (fixed seeds, no clock).

The seven meshes of docs/SUBURBAN_PASS.md section 3, built the way the vault note "Mesh VFX Packs Built in Blender"
builds good mesh effects: simple chunky meshes whose UVs run along the motion direction, carrying PAINTED ALPHA
TEXTURES (soft falloffs, streaks, a hot leading edge), animated in the game only with scale / transparency /
SpecialMesh.VertexColor (src/client/Fx.luau). Textures are authored WHITE / GREYSCALE so VertexColor tints them.

  ring_soft       flat faceted annulus (24 sides), r 0.55 -> 1.0, outer lip lifted 0.04 (no z-fight when flat on the
                  ground). UV: u around (texture tiles seamlessly), v radial (outer edge = top row). Expands outward:
                  the hot lip is the leading edge.
  ring_stepped    toy crown: a thin wall ring of 12 flat teeth, alternating tall (0.6) / short (0.36). UV: u around,
                  v up (top row = the tips). Rises / grows: the bright base line, streaks fading up to soft tips.
  dust_puff       lumpy faceted puff (8 x 5 sphere, fixed displacement, squashed), diameter ~1. UV: spherical. Soft
                  broken-up cloud, lighter on top (the opaque-ish contrast layer: never bright).
  sparkle_star    faceted 4-point star (front + crossed side copy, reads from any angle), radius 1. UV: planar per
                  copy. White core, thin long rays, soft bloom.
  light_beam      open tapered 12-sided column, r 1 -> 0.6, height 1 (scaled tall in game). UV: u around, v up.
                  Vertical streaks, hot band near the base, fades to nothing at the top.
  confetti_sheet  12 small cards frozen mid-burst in a disc of radius 1 (one draw call). UV: each card = one cell of a
                  4 x 4 atlas (square, dot, star, ribbon). Grown / dropped / faded as one piece.
  crack_glow_arc  a stepped zigzag ribbon around the front half of a radius-1 cylinder (centred on -Z = the camera
                  side of the hatch frame). UV: u along the crack, v across. Hot core line, warm halo, flicker breaks,
                  soft ends.

Every exported mesh is double-sided (the back faces are written as a reversed copy). Roblox axes, studs, 1 unit =
1 stud at SpecialMesh.Scale = 1 (a FileMesh SpecialMesh ignores Part.Size).

Writes:
  art/export/vfx_v1/rbxmesh/vfx_<name>.mesh       .mesh v2.00, 36-byte vertices, with UVs (tools/obj_to_rbxmesh.py writer)
  art/export/vfx_v1/tex/vfx_<name>_t1.png         256 x 256 RGBA (stdlib PNG writer); "_t1" = texture revision: a
                                                  changed texture gets a NEW name (Studio caches by path)
  art/export/vfx_v1/manifest.json                 files, tris, sizes, UV layouts, suggested tints
  art/blender/hac_vfx_v1.blend                    scene `hac_vfx` (export objects) + the contact-sheet scenes
  evidence/2026-11-12/suburban/vfx_pack_sheet.png contact sheet: the seven meshes over mid-grey, over dark, and the
                                                  textures themselves

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
      --python art/blender/hac_vfx_v1.py -- all          (modes: all | export | sheet)
"""
import bpy, math, os, sys, json, struct, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(PROJ, "art", "export", "vfx_v1")
OUT_MESH = os.path.join(OUT, "rbxmesh")
OUT_TEX = os.path.join(OUT, "tex")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")
BLEND = os.path.join(HERE, "hac_vfx_v1.blend")
sys.path.insert(0, os.path.join(PROJ, "tools"))
import obj_to_rbxmesh as rbx  # noqa: E402  verified .mesh v2.00 writer / checker (read-only use)

MODE = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else "all"
TEXREV = "t1"
S = 256
NAMES = ["ring_soft", "ring_stepped", "dust_puff", "sparkle_star", "light_beam", "confetti_sheet", "crack_glow_arc"]


# =====================================================================================================================
# textures (numpy, greyscale value + alpha), [row = v_down (0 = top), col = u]
# =====================================================================================================================
U = np.linspace(0, 1, S)[None, :].repeat(S, 0)
VD = np.linspace(0, 1, S)[:, None].repeat(S, 1)


def fbm(seed, octaves=4, base=4):
    """fractal value noise, periodic in BOTH axes (so a texture wrapped round a ring has no seam)"""
    r = np.random.default_rng(seed)
    out = np.zeros((S, S))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        k = base * 2 ** o
        g = r.random((k + 1, k + 1))
        g[:, -1] = g[:, 0]
        g[-1, :] = g[0, :]
        x = np.linspace(0, k, S, endpoint=False)
        i = np.floor(x).astype(int)
        f = x - i
        f = f * f * (3 - 2 * f)
        a = g[i][:, i]; b = g[i][:, i + 1]; c = g[i + 1][:, i]; d = g[i + 1][:, i + 1]
        fy = f[:, None]; fx = f[None, :]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        tot += amp
        amp *= 0.5
    out /= tot
    return (out - out.min()) / (out.max() - out.min())


def gauss(x, c, w):
    return np.exp(-((x - c) / w) ** 2)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def stepq(a, n=5):
    """quantise alpha to n flat tones (the toy / toon 'stepped' read from the VFX playbook); keeps 0 at 0"""
    return np.where(a < 0.03, 0.0, np.ceil(a * n) / n)


def tex_ring_soft():
    r = 1 - VD                                        # 0 inner edge (bottom row) .. 1 outer edge (top row)
    streak = 0.65 + 0.35 * fbm(11, octaves=3, base=8)[:1, :].repeat(S, 0)
    nz = 0.75 + 0.25 * fbm(12, octaves=4, base=4)
    lip = gauss(r, 0.80, 0.075)                       # the hot leading edge (the ring expands outward)
    body = 0.42 * r ** 1.6 * streak * nz
    a = np.clip((lip * 1.05 + body) * smooth(0.0, 0.32, r) * (1 - smooth(0.9, 1.0, r)), 0, 1)
    val = np.clip(0.72 + 0.28 * lip + 0.06 * nz, 0, 1)
    return val, a


def tex_ring_stepped():
    h = 1 - VD                                        # 0 base .. 1 top of the tall teeth
    streak = fbm(21, octaves=3, base=16)[:1, :].repeat(S, 0)
    base_line = gauss(h, 0.05, 0.05)
    body = (1 - h) ** 1.1 * (0.45 + 0.55 * streak)
    a = np.clip(base_line * 1.2 + body * 0.85, 0, 1) * smooth(0.0, 0.03, h) * (1 - smooth(0.88, 1.0, h))
    a = stepq(a, 5)                                   # chunky toy bands instead of a smooth gradient
    val = np.clip(0.8 + 0.2 * base_line + 0.08 * streak, 0, 1)
    return val, a


def tex_dust_puff():
    n1 = fbm(31, octaves=4, base=4)
    n2 = fbm(32, octaves=3, base=8)
    cloud = np.clip((n1 * 0.7 + n2 * 0.3 - 0.38) * 2.6, 0, 1)
    # soft, holey and see-through (a first pass at 0.9 read as a grey rock on the contact sheet)
    a = np.clip(cloud * (0.35 + 0.4 * VD) * 0.8, 0, 0.62)
    a = stepq(a, 4)
    val = np.clip(0.97 - 0.3 * VD + 0.05 * n2, 0, 1)         # lighter top, shaded underside (never glows)
    return val, a


def tex_sparkle_star():
    x = U * 2 - 1
    y = VD * 2 - 1
    rr = np.sqrt(x * x + y * y) + 1e-6
    rays = np.exp(-np.abs(x) * 16) * np.exp(-np.abs(y) * 2.0) + np.exp(-np.abs(y) * 16) * np.exp(-np.abs(x) * 2.0)
    core = np.exp(-rr * 9)
    bloom = np.exp(-rr * 3.2) * 0.45
    a = np.clip(rays * 1.1 + core + bloom, 0, 1) * (1 - smooth(0.92, 1.0, rr))
    val = np.clip(0.78 + 0.22 * np.clip(core * 2 + rays, 0, 1), 0, 1)
    return val, a


def tex_light_beam():
    h = 1 - VD
    streak = 0.35 + 0.65 * fbm(51, octaves=4, base=12)[:1, :].repeat(S, 0)
    hot = gauss(h, 0.1, 0.07)
    a = np.clip((streak * (1 - h) ** 1.4 * 0.75 + hot * 0.45) * smooth(0.0, 0.07, h), 0, 1)
    val = np.clip(0.78 + 0.22 * hot + 0.1 * streak, 0, 1)
    return val, a


def tex_confetti_sheet():
    val = np.zeros((S, S))
    a = np.zeros((S, S))
    cell = S // 4
    yy, xx = np.mgrid[0:cell, 0:cell]
    cx = (xx + 0.5) / cell * 2 - 1
    cy = (yy + 0.5) / cell * 2 - 1
    shapes = []
    shapes.append((np.abs(cx) < 0.78) & (np.abs(cy) < 0.78))                                   # square
    shapes.append(cx * cx + cy * cy < 0.75)                                                    # dot
    sx, sy = np.abs(cx), np.abs(cy)
    shapes.append(((sx < 0.22) & (sy < 0.85)) | ((sy < 0.22) & (sx < 0.85)) | (sx + sy < 0.55))  # chunky star
    shapes.append((np.abs(cx) < 0.88) & (np.abs(cy) < 0.32))                                   # ribbon strip
    for k in range(16):
        row, col = divmod(k, 4)
        m = shapes[k % 4]
        shade = 0.82 + 0.18 * ((k * 7) % 5) / 4.0
        edge = np.where(m, 1.0, 0.0)
        val[row * cell:(row + 1) * cell, col * cell:(col + 1) * cell] = np.where(m, shade, 0.9)
        a[row * cell:(row + 1) * cell, col * cell:(col + 1) * cell] = edge
    return val, a


def tex_crack_glow_arc():
    core = gauss(VD, 0.5, 0.07)
    halo = gauss(VD, 0.5, 0.3)
    flick = np.clip((fbm(71, octaves=3, base=16)[:1, :].repeat(S, 0) - 0.15) * 2.0, 0.35, 1)
    ends = smooth(0.0, 0.08, U) * (1 - smooth(0.92, 1.0, U))
    a = np.clip((core * 1.4 + halo * 0.5) * flick * ends, 0, 1)
    val = np.clip(0.74 + 0.26 * core, 0, 1)
    return val, a


TEXTURES = {
    "ring_soft": tex_ring_soft, "ring_stepped": tex_ring_stepped, "dust_puff": tex_dust_puff,
    "sparkle_star": tex_sparkle_star, "light_beam": tex_light_beam, "confetti_sheet": tex_confetti_sheet,
    "crack_glow_arc": tex_crack_glow_arc,
}


def write_png_rgba(path, val, alpha):
    """stdlib RGBA PNG (colour type 6); row 0 = top. Greyscale value in R = G = B."""
    v8 = (np.clip(val, 0, 1) * 255 + 0.5).astype(np.uint8)
    a8 = (np.clip(alpha, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w = v8.shape
    rgba = np.dstack([v8, v8, v8, a8])
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(data)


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
    """p, uv: 4 corners in order around the quad; wound so the face normal points along `hint`"""
    for (i, j, k) in ((0, 1, 2), (0, 2, 3)):
        n = cross(sub(p[j], p[i]), sub(p[k], p[i]))
        if dot(n, hint) < 0:
            j, k = k, j
        tris.append(((p[i], uv[i]), (p[j], uv[j]), (p[k], uv[k])))


def tri(tris, p, uv, hint):
    n = cross(sub(p[1], p[0]), sub(p[2], p[0]))
    order = (0, 1, 2) if dot(n, hint) >= 0 else (0, 2, 1)
    tris.append(tuple((p[i], uv[i]) for i in order))


def mesh_ring_soft():
    t, n, ri, ro, lift = [], 24, 0.55, 1.0, 0.04
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        u0, u1 = i / n, (i + 1) / n
        p = [(ri * math.cos(a0), 0, ri * math.sin(a0)), (ro * math.cos(a0), lift, ro * math.sin(a0)),
             (ro * math.cos(a1), lift, ro * math.sin(a1)), (ri * math.cos(a1), 0, ri * math.sin(a1))]
        quad(t, p, [(u0, 1), (u0, 0), (u1, 0), (u1, 1)], (0, 1, 0))
    return t


def mesh_ring_stepped():
    t, n, hmax = [], 12, 0.6
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        h = 0.6 if i % 2 == 0 else 0.36
        u0, u1 = i / n, (i + 1) / n
        p = [(math.cos(a0), 0, math.sin(a0)), (math.cos(a1), 0, math.sin(a1)),
             (math.cos(a1), h, math.sin(a1)), (math.cos(a0), h, math.sin(a0))]
        mid = ((a0 + a1) / 2)
        quad(t, p, [(u0, 1), (u1, 1), (u1, 1 - h / hmax), (u0, 1 - h / hmax)], (math.cos(mid), 0, math.sin(mid)))
    return t


def mesh_dust_puff():
    seg, rings = 8, 5
    disp = [[1.0 + 0.16 * math.sin(i * 2.3 + j * 1.7) * math.cos(i * 1.1 - j * 2.9) for i in range(seg)] for j in range(rings + 1)]

    def P(i, j):
        th = math.pi * j / rings
        ph = 2 * math.pi * (i % seg) / seg
        r = 0.5 * disp[j][i % seg]
        return (r * math.sin(th) * math.cos(ph), 0.38 * math.cos(th) * disp[j][i % seg] + 0.1, r * math.sin(th) * math.sin(ph))
    t = []
    for j in range(rings):
        for i in range(seg):
            p = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            uv = [(i / seg, j / rings), ((i + 1) / seg, j / rings), ((i + 1) / seg, (j + 1) / rings), (i / seg, (j + 1) / rings)]
            c = tuple(sum(q[k] for q in p) / 4 for k in range(3))
            hint = sub(c, (0, 0.1, 0))
            if j == 0:
                tri(t, [p[0], p[3], p[2]], [uv[0], uv[3], uv[2]], hint)   # pole: one triangle
            elif j == rings - 1:
                tri(t, [p[0], p[1], p[2]], [uv[0], uv[1], uv[2]], hint)
            else:
                quad(t, p, uv, hint)
    return t


def mesh_sparkle_star():
    t = []
    pts = []
    for k in range(8):
        a = math.pi / 2 * (k / 2)
        r = 1.0 if k % 2 == 0 else 0.26
        a = math.pi / 4 * k
        pts.append((r * math.cos(a), r * math.sin(a)))
    for plane in ("xy", "zy"):
        for side in (1, -1):
            apex2 = (0.0, 0.0)
            for k in range(8):
                (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 8]
                if plane == "xy":
                    P = [(x0, y0, 0), (x1, y1, 0), (0, 0, -0.18 * side)]
                    hint = (0, 0, -side)
                else:
                    P = [(0, y0, x0), (0, y1, x1), (0.18 * side, 0, 0)]
                    hint = (side, 0, 0)
                uv = [((x0 + 1) / 2, (1 - y0) / 2), ((x1 + 1) / 2, (1 - y1) / 2), (0.5, 0.5)]
                tri(t, P, uv, hint)
    return t


def mesh_light_beam():
    t, n = [], 12
    rows = [0.0, 0.12, 0.55, 1.0]

    def r(y):
        return 1.0 - 0.4 * y
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        mid = (a0 + a1) / 2
        for y0, y1 in zip(rows, rows[1:]):
            p = [(r(y0) * math.cos(a0), y0, r(y0) * math.sin(a0)), (r(y0) * math.cos(a1), y0, r(y0) * math.sin(a1)),
                 (r(y1) * math.cos(a1), y1, r(y1) * math.sin(a1)), (r(y1) * math.cos(a0), y1, r(y1) * math.sin(a0))]
            uv = [(i / n, 1 - y0), ((i + 1) / n, 1 - y0), ((i + 1) / n, 1 - y1), (i / n, 1 - y1)]
            quad(t, p, uv, (math.cos(mid), 0, math.sin(mid)))
    return t


def mesh_confetti_sheet():
    t = []
    rng = np.random.default_rng(7)
    for k in range(12):
        rr = 0.25 + 0.75 * math.sqrt((k + 0.5) / 12)
        ang = k * 2.39996
        c = (rr * math.cos(ang), 0.15 * math.sin(k * 1.7), rr * math.sin(ang))
        hs = 0.13 + 0.05 * ((k * 5) % 3) / 2
        rx, ry, rz = (rng.uniform(-1.2, 1.2), rng.uniform(0, math.pi), rng.uniform(-1.2, 1.2))
        cx_, sx_ = math.cos(rx), math.sin(rx)
        cy_, sy_ = math.cos(ry), math.sin(ry)
        cz_, sz_ = math.cos(rz), math.sin(rz)

        def rot(v):
            x, y, z = v
            y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
            x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
            x, y = x * cz_ - y * sz_, x * sz_ + y * cz_
            return x, y, z
        corners = [rot(v) for v in ((-hs, 0, -hs), (hs, 0, -hs), (hs, 0, hs), (-hs, 0, hs))]
        p = [(c[0] + q[0], c[1] + q[1], c[2] + q[2]) for q in corners]
        cell = k % 16
        row, col = divmod(cell, 4)
        e = 0.01
        u0, u1 = col / 4 + e, (col + 1) / 4 - e
        v0, v1 = row / 4 + e, (row + 1) / 4 - e
        quad(t, p, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], rot((0, 1, 0)))
    return t


def mesh_crack_glow_arc():
    t = []
    angs = [math.radians(a) for a in range(-100, 101, 10)]
    pts = []
    for i, a in enumerate(angs):
        y = 0.07 if i % 2 == 0 else -0.07           # stepped zigzag, like the voxel seam
        pts.append((math.sin(a), y, -math.cos(a)))
    w = 0.1
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        u0, u1 = i / (len(pts) - 1), (i + 1) / (len(pts) - 1)
        p = [(a[0], a[1] + w, a[2]), (b[0], b[1] + w, b[2]), (b[0], b[1] - w, b[2]), (a[0], a[1] - w, a[2])]
        mid = (angs[i] + angs[i + 1]) / 2
        quad(t, p, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], (math.sin(mid), 0, -math.cos(mid)))
    return t


MESHES = {
    "ring_soft": mesh_ring_soft, "ring_stepped": mesh_ring_stepped, "dust_puff": mesh_dust_puff,
    "sparkle_star": mesh_sparkle_star, "light_beam": mesh_light_beam, "confetti_sheet": mesh_confetti_sheet,
    "crack_glow_arc": mesh_crack_glow_arc,
}

INFO = {
    "ring_soft": {"uv": "u around (tiles), v radial: top row = outer lip", "motion": "expand outward (scale XZ), fade",
                  "tint": [255, 214, 150], "use": "place_settle (dust tint), egg_ready_pulse, rarity_ring, estate halo"},
    "ring_stepped": {"uv": "u around, v up: top row = tooth tips", "motion": "grow + rise, spin slowly, fade",
                     "tint": [255, 196, 72], "use": "hatch_pop, rarity_ring (Rare+), place_first_legendary"},
    "dust_puff": {"uv": "spherical: u around, v from the top pole", "motion": "pop up (stepped scale), drift out, fade",
                  "tint": [236, 222, 196], "use": "building_land"},
    "sparkle_star": {"uv": "planar per crossed copy", "motion": "pop (back-out scale), spin, shrink in steps",
                     "tint": [255, 236, 170], "use": "place_first_*, hatch_pop (Legendary+), estate motes"},
    "light_beam": {"uv": "u around, v up: top row = the top (fades out)", "motion": "stretch up (scale Y), fade",
                   "tint": [255, 210, 120], "use": "rarity_ring Legendary (flicker) / Mythic / Celestial, shop_egg_idle"},
    "confetti_sheet": {"uv": "4 x 4 atlas, one cell per card", "motion": "grow outward, fall, tumble, fade",
                       "tint": [255, 160, 120], "use": "hatch_pop by tier"},
    "crack_glow_arc": {"uv": "u along the crack, v across", "motion": "fixed at the seam, VertexColor brightens per step",
                       "tint": [255, 170, 60], "use": "crack_light"},
}


def to_rbx_verts(tris, double):
    """-> verts [(pos, normal, uv, rgb)], faces; flat normals; the back side as a reversed copy"""
    verts, faces = [], []
    sides = [1, -1] if double else [1]
    for s in sides:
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
        "format": "hac-vfx-v1/1", "generator": "art/blender/hac_vfx_v1.py", "blender": bpy.app.version_string,
        "mesh_id_prefix": "rbxasset://HAC/vfx_v1/", "texture_revision": TEXREV,
        "axes": "Roblox axes, studs at SpecialMesh.Scale 1, +Y up, front -Z; origin = the effect's focal point",
        "copy": "content/HAC/vfx_v1/ <- art/export/vfx_v1/rbxmesh/*.mesh + art/export/vfx_v1/tex/*.png",
        "textures": "256 x 256 RGBA, white / greyscale (tint with SpecialMesh.VertexColor), straight alpha",
        "meshes": {},
    }
    for name in NAMES:
        tris = MESHES[name]()
        verts, faces = to_rbx_verts(tris, True)
        mfile = "vfx_%s.mesh" % name
        mpath = os.path.join(OUT_MESH, mfile)
        rbx.write_mesh(mpath, verts, faces, color=False)
        info = rbx.check_mesh(mpath)
        assert info["vertex_size"] == 36 and info["faces"] == len(faces), (name, info)
        val, a = TEXTURES[name]()
        tfile = "vfx_%s_%s.png" % (name, TEXREV)
        write_png_rgba(os.path.join(OUT_TEX, tfile), val, a)
        man["meshes"][name] = dict(INFO[name], mesh=mfile, texture=tfile, tris=info["faces"], verts=info["verts"],
                                   double_sided=True, bbox=[info["bbox_min"], info["bbox_max"]], size=info["size"],
                                   alpha_coverage=round(float((a > 0.03).mean()), 3))
        print("  %-16s tris %4d  size %s  alpha cover %.2f" % (name, info["faces"], info["size"], (a > 0.03).mean()))
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(man, fh, indent=1)
        fh.write("\n")
    return man


# =====================================================================================================================
# Blender scene + contact sheet
# =====================================================================================================================
SHEET_TINT = {  # how Fx tints them in game (linear-ish sRGB 0..1 before the emission strength)
    "ring_soft": (1.0, 0.84, 0.59), "ring_stepped": (1.0, 0.77, 0.28), "dust_puff": (0.93, 0.87, 0.77),
    "sparkle_star": (1.0, 0.93, 0.67), "light_beam": (1.0, 0.82, 0.47), "confetti_sheet": (1.0, 0.63, 0.47),
    "crack_glow_arc": (1.0, 0.67, 0.24),
}
GLOW = {"ring_soft": 1.3, "ring_stepped": 1.5, "dust_puff": 0.9, "sparkle_star": 1.8, "light_beam": 1.4,
        "confetti_sheet": 1.0, "crack_glow_arc": 1.9}


def srgb_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_material(name, img, tint, strength):
    m = bpy.data.materials.get("vfx_" + name) or bpy.data.materials.new("vfx_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    mul = nt.nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    mul.inputs[2].default_value = (srgb_lin(tint[0]), srgb_lin(tint[1]), srgb_lin(tint[2]), 1.0)
    nt.links.new(tex.outputs["Color"], mul.inputs[1])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(mul.outputs[0], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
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


def blender_object(name, tris, mat, coll):
    """single-sided (backface culling off) preview object, Roblox (x, y, z) -> Blender (x, -z, y)"""
    verts, faces, uvs = [], [], []
    for tr in tris:
        b = len(verts)
        for p, uv in tr:
            verts.append((p[0], -p[2], p[1]))
            uvs.append((uv[0], 1 - uv[1]))
        faces.append((b, b + 1, b + 2))
    me = bpy.data.meshes.new("vfx_" + name)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    me.materials.append(mat)
    me.update()
    ob = bpy.data.objects.new("vfx_" + name, me)
    coll.objects.link(ob)
    return ob


def build_scene():
    sc = bpy.data.scenes.get("hac_vfx") or bpy.data.scenes.new("hac_vfx")
    for ob in list(sc.collection.all_objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    objs = {}
    for name in NAMES:
        path = os.path.join(OUT_TEX, "vfx_%s_%s.png" % (name, TEXREV))
        img = bpy.data.images.get(os.path.basename(path))
        if img is None:
            img = bpy.data.images.load(path)
        else:
            img.filepath = path
            img.reload()
        img.alpha_mode = "STRAIGHT"
        mat = make_material(name, img, SHEET_TINT[name], GLOW[name])
        objs[name] = blender_object(name, MESHES[name](), mat, sc.collection)
    return sc, objs


ELEV = 28.0
# per item: (scale (x, y, z) in Blender axes, z offset, extra rotation degrees (x, y, z))
SHEET_POSE = {
    "ring_soft": ((1.25, 1.25, 1.25), 0.15, (0, 0, 0)),
    "ring_stepped": ((1.1, 1.1, 1.3), 0.1, (0, 0, 20)),
    "dust_puff": ((1.9, 1.9, 1.9), 0.1, (0, 0, 15)),
    "sparkle_star": ((1.0, 1.0, 1.0), 1.0, (0, 0, 20)),
    "light_beam": ((0.75, 0.75, 2.6), 0.0, (0, 0, 0)),
    "confetti_sheet": ((1.2, 1.2, 1.2), 0.8, (0, 0, 0)),
    "crack_glow_arc": ((1.2, 1.2, 1.6), 0.9, (0, 0, 0)),
}
SPACING = 3.2


def label(coll, text, x, z, size=0.3, colour=(0.85, 0.85, 0.85)):
    cu = bpy.data.curves.new("lbl_" + text, "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.size = size
    ob = bpy.data.objects.new("lbl_" + text, cu)
    m = bpy.data.materials.get("lbl_mat_%d" % int(colour[0] * 100)) or bpy.data.materials.new("lbl_mat_%d" % int(colour[0] * 100))
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    ob.data.materials.append(m)
    ob.location = (x, 1.5, z)
    ob.rotation_euler = (math.radians(90 - ELEV), 0, math.radians(180))
    coll.objects.link(ob)


def render_row(objs, bg, path, swatches=False, label_col=(0.9, 0.9, 0.9)):
    name = "vfx_sheet_row"
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 2400, 520
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new(name + "_w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (*bg, 1)
    sc.world = w
    coll = sc.collection
    n = len(NAMES)
    for k, nm in enumerate(NAMES):
        x = (n - 1 - k) * SPACING - (n - 1) * SPACING / 2
        if swatches:
            me = bpy.data.meshes.new("sw_" + nm)
            me.from_pydata([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [], [(0, 1, 2, 3)])
            uvl = me.uv_layers.new(name="UVMap")
            # the camera looks along -Y, so image right = world -X: u runs from +X to -X
            for li, uv in zip(range(4), ((1, 0), (0, 0), (0, 1), (1, 1))):
                uvl.data[li].uv = uv
            me.materials.append(objs[nm].data.materials[0])
            ob = bpy.data.objects.new("sw_" + nm, me)
            ob.location = (x, 0, 1.0)
            ob.rotation_euler = (math.radians(ELEV), 0, 0)   # tilt back to face the camera
            ob.scale = (1.25, 1.25, 1.25)
            coll.objects.link(ob)
        else:
            src = objs[nm]
            ob = src.copy()
            sc_, dz, rot = SHEET_POSE[nm]
            ob.location = (x, 0, dz)
            ob.scale = sc_
            ob.rotation_euler = tuple(math.radians(r) for r in rot)
            coll.objects.link(ob)
        label(coll, nm + (" (texture)" if swatches else ""), x, -0.75, colour=label_col)
    cam = bpy.data.cameras.new(name + "_cam")
    cam.type = "ORTHO"
    cam.ortho_scale = n * SPACING + 0.4
    co = bpy.data.objects.new(name + "_cam", cam)
    d = 30.0
    e = math.radians(ELEV)
    co.location = (0, d * math.cos(e), 0.9 + d * math.sin(e))
    co.rotation_euler = (math.radians(90 - ELEV), 0, math.radians(180))
    coll.objects.link(co)
    sc.camera = co
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return path


def stack(paths, dst):
    arrs = []
    for p in paths:
        img = bpy.data.images.load(p, check_existing=False)
        iw, ih = img.size
        a = np.empty(iw * ih * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        arrs.append(a.reshape(ih, iw, 4))
        bpy.data.images.remove(img)
    full = np.concatenate(list(reversed(arrs)), axis=0)
    out = bpy.data.images.new("vfx_stack", full.shape[1], full.shape[0], alpha=False)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    for p in paths:
        os.remove(p)


def sheet(objs):
    os.makedirs(EVID, exist_ok=True)
    rows = [
        render_row(objs, (0.18, 0.18, 0.18), os.path.join(EVID, "_vfx_row_grey.png"), label_col=(0.95, 0.95, 0.95)),
        render_row(objs, (0.008, 0.009, 0.014), os.path.join(EVID, "_vfx_row_dark.png")),
        render_row(objs, (0.05, 0.05, 0.06), os.path.join(EVID, "_vfx_row_tex.png"), swatches=True),
    ]
    dst = os.path.join(EVID, "vfx_pack_sheet.png")
    stack(rows, dst)
    return dst


def main():
    if MODE in ("all", "export"):
        export_all()
    sc, objs = build_scene()
    if MODE in ("all", "sheet"):
        print("sheet:", sheet(objs))
    for s in list(bpy.data.scenes):
        if s.name == "Scene":
            for ob in list(s.collection.all_objects):
                bpy.data.objects.remove(ob, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("DONE", MODE)


main()
