"""Hatch a City - mesh VFX pack v2 (worker B02, milestone 11). Blender 5.2, deterministic (fixed seeds, no clock).

Meshes for the Mythic "false start" and Celestial "descends from the sky" hatch sequences (docs/m11/HATCH_TIERS_SPEC.md).
Same pipeline as hac_vfx_v1.py (triangles in Roblox axes -> tools/obj_to_rbxmesh.py writer / checker -> manifest), with
ONE difference in the texture: v2 paints NO texture. Every UV lies inside the opaque disc of the engine's built-in
`rbxasset://textures/whiteCircle.png` (the texture World.luau already uses for night window glow, ruling R-W5: an
untextured Neon SpecialMesh renders as flat paint; a white-textured one is multiplied by SpecialMesh.VertexColor, which
may exceed 1, so it glows). All UVs are in [0.30, 0.70] x [0.30, 0.70] (whiteCircle is opaque white to radius ~0.48).
Brightness differences inside a mesh (the trace tip, the ring lip, the star core) come from GEOMETRY: an extra layer of
faces over the bright part, so under Part.Transparency > 0 the overlap reads denser / brighter, and from shape (fatter).

  trace_line    hexagonal rod, across-flats ~0.12, length 1 along +Y from the tail (pivot, y = 0) to the tip (y = 1);
                the last 12 % carries a fatter hex sleeve (the brighter leading tip). Closed, single-sided.
  star_dot      flat 4-point star (radius 0.4) + thin diagonal cross-flare (0.24) + a layered core, in the XY plane,
                front = -Z (the side CFrame.lookAt(pos, camera) turns to the camera). Double-sided.
  star_finial   3D 5-point star, outer radius 0.7 (about 1.4 across), depth 0.36, upright in XY (a point up), pivot at
                its centre. Closed, single-sided.
  ring_thin     flat annulus r 0.96 -> 1.0 (4 %), 32 segments, in XZ at y = 0, pivot at centre. Double-sided.
  ring_wide     flat soft ring r 0.5 -> 1.0, 32 segments, three stacked bands (0.50-1.00 at y 0, 0.68-0.98 at
                y +0.01, 0.82-0.96 at y +0.02): the overlap makes a dense lip near the outer edge fading inward. Outer
                edge lifted 0.03 (no z-fight flat on the ground, as ring_soft). Double-sided.
  shard_orbit   faceted crystal (irregular hexagonal bipyramid with a waist), about 0.6 long along +Y, pivot at the
                centre. Closed, single-sided.
  burst_spikes  12 tapered kite spikes, alternating radius 1.0 / 0.62, round a 12-gon core, in XY, front = -Z, pivot at
                centre. Double-sided.
  trail_ribbon  crossed tapered ribbon (XY and ZY planes), head at y = 0 (pivot, widest 0.32), pointed tail at y = 1,
                plus a narrower layered core. Length axis +Y: point +Y AWAY from the direction of motion. Double-sided.
  motes         20 tiny diamond quads (0.05 - 0.11) scattered in a unit sphere (fixed seed). Double-sided.

Roblox axes, studs, 1 unit = 1 stud at SpecialMesh.Scale = 1 (a FileMesh SpecialMesh ignores Part.Size), +Y up,
front = -Z. The game scales with SpecialMesh.Scale: per-axis, so the length / radius axes are stated above.

Writes:
  art/export/vfx_v2/rbxmesh/vfx_<name>.mesh       .mesh v2.00, 36-byte vertices, UVs (tools/obj_to_rbxmesh.py writer)
  art/export/vfx_v2/manifest.json                 files, tris, sizes, pivots, axes, uses
  art/blender/hac_vfx_v2.blend                    scene `hac_vfx2` (one object per mesh, built from the exported tris)
  evidence/2026-11-16/m11/B02_*.png               sheet, scales, three mock-ups

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
      --python art/blender/hac_vfx_v2.py -- all          (modes: all | export | sheet)
"""
import bpy, math, os, sys, json
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(PROJ, "art", "export", "vfx_v2")
OUT_MESH = os.path.join(OUT, "rbxmesh")
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m11")
BLEND = os.path.join(HERE, "hac_vfx_v2.blend")
sys.path.insert(0, os.path.join(PROJ, "tools"))
import obj_to_rbxmesh as rbx  # noqa: E402  verified .mesh v2.00 writer / checker (read-only use)

MODE = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else "all"
NAMES = ["trace_line", "star_dot", "star_finial", "ring_thin", "ring_wide", "shard_orbit", "burst_spikes",
         "trail_ribbon", "motes"]
TEXTURE = "rbxasset://textures/whiteCircle.png"


# =====================================================================================================================
# geometry helpers: triangles [((x, y, z), (u, v_down)) x 3] in ROBLOX axes (+Y up, front = -Z)  (as v1)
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


def UV(a, b):
    """a, b in 0..1 -> a UV inside whiteCircle's opaque centre ([0.30, 0.70]^2)"""
    return (0.30 + 0.40 * min(max(a, 0.0), 1.0), 0.30 + 0.40 * min(max(b, 0.0), 1.0))


def tri(tris, p, uv, hint):
    n = cross(sub(p[1], p[0]), sub(p[2], p[0]))
    order = (0, 1, 2) if dot(n, hint) >= 0 else (0, 2, 1)
    tris.append(tuple((p[i], uv[i]) for i in order))


def quad(tris, p, uv, hint):
    tri(tris, [p[0], p[1], p[2]], [uv[0], uv[1], uv[2]], hint)
    tri(tris, [p[0], p[2], p[3]], [uv[0], uv[2], uv[3]], hint)


def outward(tris, p, uv, centre):
    """closed solids: wind each face so its normal points away from `centre`"""
    c = tuple(sum(q[k] for q in p) / len(p) for k in range(3))
    (quad if len(p) == 4 else tri)(tris, p, uv, sub(c, centre))


def ring_band(t, n, r0, r1, y0, y1):
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = [(r0 * math.cos(a0), y0, r0 * math.sin(a0)), (r1 * math.cos(a0), y1, r1 * math.sin(a0)),
             (r1 * math.cos(a1), y1, r1 * math.sin(a1)), (r0 * math.cos(a1), y0, r0 * math.sin(a1))]
        quad(t, p, [UV(i / n, 1), UV(i / n, 0), UV((i + 1) / n, 0), UV((i + 1) / n, 1)], (0, 1, 0))


def hex_prism(t, r, y0, y1, taper_to=None, caps=(True, True)):
    """closed hexagonal rod round the Y axis; taper_to = radius at y1 (cap shrinks to a point when 0)"""
    r1 = r if taper_to is None else taper_to
    ring = lambda rr, y: [(rr * math.cos(math.pi / 3 * k + math.pi / 6), y, rr * math.sin(math.pi / 3 * k + math.pi / 6)) for k in range(6)]
    lo, hi = ring(r, y0), ring(r1, y1)
    ctr = (0, (y0 + y1) / 2, 0)
    for k in range(6):
        k2 = (k + 1) % 6
        if r1 > 1e-6:
            outward(t, [lo[k], lo[k2], hi[k2], hi[k]], [UV(k / 6, 1), UV(k2 / 6, 1), UV(k2 / 6, 0), UV(k / 6, 0)], ctr)
        else:
            outward(t, [lo[k], lo[k2], (0, y1, 0)], [UV(k / 6, 1), UV(k2 / 6, 1), UV(0.5, 0)], ctr)
    for k in range(1, 5):  # flat caps as fans (4 tris each)
        if caps[0]:
            tri(t, [lo[0], lo[k], lo[k + 1]], [UV(0.5, 1)] * 3, (0, -1, 0))
        if r1 > 1e-6 and caps[1]:
            tri(t, [hi[0], hi[k], hi[k + 1]], [UV(0.5, 0)] * 3, (0, 1, 0))


def star_outline(n, ro, ri, phase=math.pi / 2):
    return [((ro if k % 2 == 0 else ri) * math.cos(phase + math.pi * k / n),
             (ro if k % 2 == 0 else ri) * math.sin(phase + math.pi * k / n)) for k in range(2 * n)]


def flat_fan(t, pts, z, front=-1):
    """fan of a closed 2D outline in the XY plane at depth z, facing `front` along Z"""
    m = max(max(abs(x), abs(y)) for x, y in pts) or 1
    for k in range(len(pts)):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % len(pts)]
        tri(t, [(0, 0, z), (x0, y0, z), (x1, y1, z)],
            [UV(0.5, 0.5), UV(0.5 + x0 / m / 2, 0.5 - y0 / m / 2), UV(0.5 + x1 / m / 2, 0.5 - y1 / m / 2)], (0, 0, front))


# =====================================================================================================================
# meshes
# =====================================================================================================================
def mesh_trace_line():
    t = []
    hex_prism(t, 0.06, 0.0, 0.95)                       # core rod: across corners 0.12, across flats ~0.104
    hex_prism(t, 0.085, 0.86, 0.97, caps=(True, False))  # the brighter leading sleeve (layered over the core)
    hex_prism(t, 0.085, 0.97, 1.0, taper_to=0.0, caps=(False, False))  # ... closed by a short point at y = 1
    return t


def mesh_star_dot():
    t = []
    flat_fan(t, star_outline(4, 0.40, 0.085), 0.0)                       # main 4-point star (points up / side)
    flat_fan(t, star_outline(4, 0.24, 0.03, phase=math.pi / 4), 0.004)   # thin diagonal cross-flare
    flat_fan(t, [(0.09 * math.cos(math.pi * k / 4), 0.09 * math.sin(math.pi * k / 4)) for k in range(8)], -0.004)  # core
    return t


def mesh_star_finial():
    t = []
    pts = star_outline(5, 0.70, 0.30)
    d = 0.18
    for k in range(10):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 10]
        for z in (-d, d):
            outward(t, [(x0, y0, 0), (x1, y1, 0), (0, 0, z)],
                    [UV(0.5 + x0 / 1.4, 0.5 - y0 / 1.4), UV(0.5 + x1 / 1.4, 0.5 - y1 / 1.4), UV(0.5, 0.5)], (0, 0, 0))
    return t


def mesh_ring_thin():
    t = []
    ring_band(t, 32, 0.96, 1.0, 0.0, 0.0)
    return t


def mesh_ring_wide():
    t = []
    ring_band(t, 32, 0.50, 1.00, 0.0, 0.03)     # the soft body (one layer: faint)
    ring_band(t, 32, 0.68, 0.98, 0.01, 0.035)   # second layer: denser toward the rim
    ring_band(t, 32, 0.82, 0.96, 0.02, 0.04)    # third layer: the hot lip
    return t


def mesh_shard_orbit():
    t = []
    # irregular hexagonal bipyramid with a waist ring: top point longer than the bottom, a little lean
    rs = [0.11, 0.095, 0.12, 0.09, 0.115, 0.1]
    waist = [(rs[k] * math.cos(math.pi / 3 * k), 0.03 + 0.02 * (k % 2), rs[k] * math.sin(math.pi / 3 * k) * 0.8) for k in range(6)]
    top, bot = (0.03, 0.33, 0.01), (-0.02, -0.27, 0.0)
    for k in range(6):
        k2 = (k + 1) % 6
        outward(t, [waist[k], waist[k2], top], [UV(k / 6, 0.5), UV(k2 / 6, 0.5), UV(0.5, 0)], (0, 0.03, 0))
        outward(t, [waist[k], waist[k2], bot], [UV(k / 6, 0.5), UV(k2 / 6, 0.5), UV(0.5, 1)], (0, 0.03, 0))
    return t


def mesh_burst_spikes():
    t = []
    n, rc = 12, 0.16
    for i in range(n):
        a = math.pi / 2 + 2 * math.pi * i / n
        r = 1.0 if i % 2 == 0 else 0.62
        hw = math.pi / n * 0.55                                           # half-width of the base (angle)
        base_l = (rc * math.cos(a - hw), rc * math.sin(a - hw), 0)
        base_r = (rc * math.cos(a + hw), rc * math.sin(a + hw), 0)
        mid = (0.38 * r * math.cos(a), 0.38 * r * math.sin(a), 0)            # kite shoulder: tapered spike
        sh_l = (mid[0] + 0.05 * math.cos(a - math.pi / 2), mid[1] + 0.05 * math.sin(a - math.pi / 2), 0)
        sh_r = (mid[0] + 0.05 * math.cos(a + math.pi / 2), mid[1] + 0.05 * math.sin(a + math.pi / 2), 0)
        tip = (r * math.cos(a), r * math.sin(a), 0)
        f = lambda p: UV(0.5 + p[0] / 2, 0.5 - p[1] / 2)
        quad(t, [base_l, sh_l, sh_r, base_r], [f(base_l), f(sh_l), f(sh_r), f(base_r)], (0, 0, -1))
        tri(t, [sh_l, tip, sh_r], [f(sh_l), f(tip), f(sh_r)], (0, 0, -1))
    flat_fan(t, [(rc * 1.05 * math.cos(math.pi / 2 + 2 * math.pi * (k + 0.5) / n), rc * 1.05 * math.sin(math.pi / 2 + 2 * math.pi * (k + 0.5) / n)) for k in range(n)], 0.0)
    return t


def mesh_trail_ribbon():
    t = []
    ys = [0.0, 0.25, 0.5, 0.75, 1.0]

    def ribbon(w0, plane):
        def P(x, y):
            return (x, y, 0) if plane == "xy" else (0, y, x)
        hint = (0, 0, -1) if plane == "xy" else (1, 0, 0)
        w = lambda y: w0 * (1 - y) ** 1.3                          # widest at the head, pointed tail
        for j in range(len(ys) - 1):
            y0, y1 = ys[j], ys[j + 1]
            a, b = w(y0), w(y1)
            if b < 1e-4:
                tri(t, [P(-a, y0), P(a, y0), P(0, y1)], [UV(0, y0), UV(1, y0), UV(0.5, y1)], hint)
            else:
                quad(t, [P(-a, y0), P(a, y0), P(b, y1), P(-b, y1)], [UV(0, y0), UV(1, y0), UV(1, y1), UV(0, y1)], hint)
        # rounded head: a small fan cap below y = 0
        cap = [P(w0 * math.cos(math.pi + math.pi * k / 4), 0.5 * w0 * math.sin(math.pi + math.pi * k / 4)) for k in range(5)]
        for k in range(4):
            tri(t, [P(0, 0), cap[k], cap[k + 1]], [UV(0.5, 0), UV(0, 0), UV(1, 0)], hint)
    for plane in ("xy", "zy"):
        ribbon(0.16, plane)        # the ribbon (0.32 wide at the head)
        ribbon(0.06, plane)        # layered core line (brighter centre)
    return t


def mesh_motes():
    t = []
    rng = np.random.default_rng(20261116)
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(20):
        # even-ish spread in the unit sphere: golden-angle direction, cube-root radius, a little jitter
        yv = 1 - 2 * (k + 0.5) / 20
        rr = math.sqrt(1 - yv * yv)
        d = (rr * math.cos(golden * k), yv, rr * math.sin(golden * k))
        rad = 0.25 + 0.7 * ((k * 7 % 20) / 19) ** (1 / 3)
        c = tuple(d[i] * rad + rng.uniform(-0.06, 0.06) for i in range(3))
        s = 0.025 + 0.03 * ((k * 3) % 5) / 4                    # half-diagonal 0.025 .. 0.055 (0.05 .. 0.11 across)
        rx, ry = rng.uniform(-0.9, 0.9), rng.uniform(0, math.pi)
        cx_, sx_, cy_, sy_ = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry)

        def rot(v):
            x, y, z = v
            y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
            x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
            return x, y, z
        corners = [rot(v) for v in ((0, s, 0), (s * 0.6, 0, 0), (0, -s, 0), (-s * 0.6, 0, 0))]   # diamond
        p = [(c[0] + q[0], c[1] + q[1], c[2] + q[2]) for q in corners]
        quad(t, p, [UV(0.5, 0), UV(1, 0.5), UV(0.5, 1), UV(0, 0.5)], rot((0, 0, -1)))
    return t


MESHES = {n: globals()["mesh_" + n] for n in NAMES}
DOUBLE = {"trace_line": False, "star_dot": True, "star_finial": False, "ring_thin": True, "ring_wide": True,
          "shard_orbit": False, "burst_spikes": True, "trail_ribbon": True, "motes": True}

INFO = {
    "trace_line": {"pivot": "tail end (0, 0, 0)", "axes": "length +Y (1 stud at scale 1); width X / Z",
                   "scale": "Scale = (w, L, w): L = segment length, w = 1 (0.12 thick) .. 3",
                   "use": "Mythic outline traces (2.45-3.45: base corners -> eaves -> roof peak); Celestial constellation lines (1.80-3.00)"},
    "star_dot": {"pivot": "centre", "axes": "flat in XY, front -Z (billboard: CFrame.lookAt(pos, camera) turns -Z to the camera)",
                 "scale": "uniform; 0.8 across at 1, use 2-4 at 9-14 studs above the nest so it reads from ~30 studs",
                 "use": "Celestial constellation stars at the building's key points (1.80-3.00), scattered at the pop (3.00)"},
    "star_finial": {"pivot": "centre", "axes": "upright in XY (one point +Y), depth along Z; spin about Y",
                    "scale": "uniform; 1.4 across at 1",
                    "use": "Celestial: the star above the roof from touchdown (4.21) for 10 s after the sequence"},
    "ring_thin": {"pivot": "centre", "axes": "flat in XZ (normal +Y), radius 1",
                  "scale": "Scale = (R, 1, R); thickness scales with R (4 % of R)",
                  "use": "Mythic real pop: 3 shock rings across the plot, staggered 0.12 s (2.45); false-pop ring (1.60); land (4.60)"},
    "ring_wide": {"pivot": "centre", "axes": "flat in XZ (normal +Y), outer radius 1, inner 0.5",
                  "scale": "Scale = (R, 1, R)", "use": "Celestial touchdown ring (4.21); Mythic land shock (4.60)"},
    "shard_orbit": {"pivot": "centre", "axes": "long axis +Y (about 0.6), point +Y along the motion for trails",
                    "scale": "uniform", "use": "Mythic false-pop sparks hanging in the air (1.60); Celestial orbiting shards (0.60-1.80)"},
    "burst_spikes": {"pivot": "centre", "axes": "flat in XY, front -Z (billboard like star_dot), radius 1",
                     "scale": "uniform; pop with Fx's 'pop' / 'back' ease",
                     "use": "Mythic real pop (2.45); Celestial pop aloft (3.00)"},
    "trail_ribbon": {"pivot": "head (0, 0, 0)", "axes": "length +Y (head -> tail), crossed ribbons in XY and ZY",
                     "scale": "Scale = (w, L, w): L = trail length",
                     "use": "Celestial orbit trails (0.60-1.80) and the thin trail above the descending building (3.40-4.20)"},
    "motes": {"pivot": "centre", "axes": "20 quads in a unit sphere (radius ~1)",
              "scale": "uniform R; spin slowly about Y, drift up, fade",
              "use": "Celestial descent sparkles (3.40-4.20) and touchdown hold; Mythic presentation shimmer"},
}


def to_rbx_verts(tris, double):
    """-> verts [(pos, normal, uv, rgb)], faces; flat normals; the back side as a reversed copy (as v1)"""
    verts, faces = [], []
    for s in ([1, -1] if double else [1]):
        for tr in tris:
            pts = [tr[i] for i in ((0, 1, 2) if s > 0 else (0, 2, 1))]
            n = norm(cross(sub(pts[1][0], pts[0][0]), sub(pts[2][0], pts[0][0])))
            base = len(verts)
            for p, uv in pts:
                verts.append((p, n, uv, (255, 255, 255)))
            faces.append((base, base + 1, base + 2))
    return verts, faces


def closed_check(tris):
    """every edge of a closed solid is shared by exactly two triangles in opposite directions"""
    edges = {}
    key = lambda p: tuple(round(c, 5) for c in p)
    for tr in tris:
        for i in range(3):
            a, b = key(tr[i][0]), key(tr[(i + 1) % 3][0])
            edges[(a, b)] = edges.get((a, b), 0) + 1
    bad = [e for e, c in edges.items() if c != 1 or edges.get((e[1], e[0]), 0) != 1]
    return len(bad)


# =====================================================================================================================
# export
# =====================================================================================================================
def export_all():
    os.makedirs(OUT_MESH, exist_ok=True)
    man = {
        "format": "hac-vfx-v2/1", "generator": "art/blender/hac_vfx_v2.py", "blender": bpy.app.version_string,
        "mesh_id_prefix": "rbxasset://HAC/vfx_v2/", "texture": TEXTURE,
        "texture_note": "no painted texture: engine whiteCircle.png, every UV inside [0.30, 0.70]^2 (its opaque white "
                        "centre); tint and brightness through SpecialMesh.VertexColor (may exceed 1)",
        "axes": "Roblox axes, studs at SpecialMesh.Scale 1, +Y up, front -Z",
        "copy": "content/HAC/vfx_v2/ <- art/export/vfx_v2/rbxmesh/*.mesh",
        "meshes": {},
    }
    total = 0
    for name in NAMES:
        tris = MESHES[name]()
        uvs = [uv for tr in tris for _, uv in tr]
        assert all(0.3 - 1e-9 <= u <= 0.7 + 1e-9 and 0.3 - 1e-9 <= v <= 0.7 + 1e-9 for u, v in uvs), name
        holes = None if DOUBLE[name] else closed_check(tris)
        assert holes in (None, 0), (name, holes)
        verts, faces = to_rbx_verts(tris, DOUBLE[name])
        mfile = "vfx_%s.mesh" % name
        mpath = os.path.join(OUT_MESH, mfile)
        rbx.write_mesh(mpath, verts, faces, color=False)
        info = rbx.check_mesh(mpath)
        assert info["vertex_size"] == 36 and info["faces"] == len(faces), (name, info)
        total += info["faces"]
        man["meshes"][name] = dict(INFO[name], mesh=mfile, tris=info["faces"], verts=info["verts"],
                                   double_sided=DOUBLE[name], closed=holes == 0 if holes is not None else False,
                                   bbox=[info["bbox_min"], info["bbox_max"]], size=info["size"])
        print("  %-14s tris %4d  %s  size %s  bbox %s..%s" % (name, info["faces"], "double" if DOUBLE[name] else "closed",
                                                         info["size"], info["bbox_min"], info["bbox_max"]))
    man["total_tris"] = total
    print("  TOTAL tris", total)
    assert total < 1800
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(man, fh, indent=1)
        fh.write("\n")
    return man


# =====================================================================================================================
# Blender scene + previews (emissive look: tinted emission x alpha = 1 - a typical Part.Transparency, bloom)
# =====================================================================================================================
TINT = {  # Mythic magenta-violet / Celestial pale gold-cyan stand-ins (the game uses UI.RARITY colours)
    "trace_line": (1.0, 0.45, 0.95), "star_dot": (1.0, 0.93, 0.7), "star_finial": (1.0, 0.85, 0.45),
    "ring_thin": (0.85, 0.55, 1.0), "ring_wide": (0.6, 0.9, 1.0), "shard_orbit": (0.75, 0.9, 1.0),
    "burst_spikes": (1.0, 0.8, 0.5), "trail_ribbon": (0.7, 0.85, 1.0), "motes": (1.0, 0.95, 0.75),
}
ALPHA = {"trace_line": 0.75, "star_dot": 0.8, "star_finial": 0.9, "ring_thin": 0.8, "ring_wide": 0.45,
         "shard_orbit": 0.85, "burst_spikes": 0.7, "trail_ribbon": 0.5, "motes": 0.9}
GLOW = 2.2


def srgb_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_material(key, tint, alpha, strength=GLOW):
    m = bpy.data.materials.get("vfx2_" + key) or bpy.data.materials.new("vfx2_" + key)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (srgb_lin(tint[0]), srgb_lin(tint[1]), srgb_lin(tint[2]), 1.0)
    em.inputs["Strength"].default_value = strength
    # facet shading (Roblox lights a textured SpecialMesh by its normals): strength x (0.55 .. 1.0) by a key direction
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dp = nt.nodes.new("ShaderNodeVectorMath")
    dp.operation = "DOT_PRODUCT"
    dp.inputs[1].default_value = (0.35, 0.55, 0.76)
    nt.links.new(geo.outputs["Normal"], dp.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = strength * 0.5
    mr.inputs["To Max"].default_value = strength * 1.05
    nt.links.new(dp.outputs["Value"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    m.use_backface_culling = True        # Roblox culls back faces: the double-sided meshes carry their reversed copy
    return m


def solid_material(key, col):
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.8
    return m


def blender_mesh(name):
    """mesh datablock from the EXPORTED vertex / face lists, Roblox (x, y, z) -> Blender (x, -z, y)"""
    me = bpy.data.meshes.get("vfx2_" + name)
    if me:
        return me
    verts, faces = to_rbx_verts(MESHES[name](), DOUBLE[name])
    me = bpy.data.meshes.new("vfx2_" + name)
    me.from_pydata([(p[0], -p[2], p[1]) for p, _, _, _ in verts], [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv = verts[me.loops[li].vertex_index][2]
            uvl.data[li].uv = (uv[0], 1 - uv[1])
    me.update()
    return me


def place(coll, name, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), tint=None, alpha=None, strength=GLOW, tag=""):
    me = blender_mesh(name)
    ob = bpy.data.objects.new("vfx2_%s%s" % (name, tag), me)
    tint = tint or TINT[name]
    a = ALPHA[name] if alpha is None else alpha
    mk = "%s_%d_%d_%d_%d_%d" % (name, tint[0] * 99, tint[1] * 99, tint[2] * 99, a * 99, strength * 10)
    mat = make_material(mk, tint, a, strength)
    if not me.materials:
        me.materials.append(mat)
    ob.material_slots[0].link = "OBJECT"     # one shared mesh, a material per object
    ob.material_slots[0].material = mat
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    ob.visible_shadow = False
    coll.objects.link(ob)
    return ob


def line(coll, a, b, width=1.0, tint=None, alpha=None, strength=GLOW):
    """trace_line from a to b (Blender coords): +Z of the object (= Roblox +Y) along b - a, Scale Z = length"""
    a, b = Vector(a), Vector(b)
    d = b - a
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return place(coll, "trace_line", a, q.to_euler(), (width, width, d.length), tint=tint, alpha=alpha, strength=strength)


def label(coll, text, loc, rot, size=0.3, colour=(0.85, 0.85, 0.85)):
    cu = bpy.data.curves.new("lbl", "FONT")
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
    e.inputs["Color"].default_value = (*colour, 1)
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    cu.materials.append(m)
    ob.location = loc
    ob.rotation_euler = rot
    coll.objects.link(ob)
    return ob


def new_scene(name, res, bg):
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name)
    items = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in items else "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new(name + "_w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (*bg, 1)
    sc.world = w
    bloom(sc)
    return sc


def bloom(sc):
    try:
        ng = bpy.data.node_groups.new(sc.name + "_comp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        rl.scene = sc
        gl = ng.nodes.new("CompositorNodeGlare")
        for k, v in (("Type", "Bloom"), ("Threshold", 0.8), ("Strength", 0.6), ("Size", 0.5), ("Quality", "High")):
            try:
                gl.inputs[k].default_value = v
            except Exception:
                pass
        go = ng.nodes.new("NodeGroupOutput")
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], go.inputs[0])
        sc.compositing_node_group = ng
    except Exception as ex:  # a preview without bloom is still a preview
        print("bloom skipped:", ex)


def camera(sc, loc, look, ortho=None, lens=50):
    cam = bpy.data.cameras.new(sc.name + "_cam")
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    else:
        cam.lens = lens
    co = bpy.data.objects.new(sc.name + "_cam", cam)
    co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


def render(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def save_png(arr, dst):
    out = bpy.data.images.new("vfx2_out", arr.shape[1], arr.shape[0], alpha=False)
    out.pixels.foreach_set(arr.ravel())
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)


def grid(panels, cols):
    """panels: arrays (Blender pixel order, row 0 = bottom); first panel = top-left"""
    rows = [panels[i:i + cols] for i in range(0, len(panels), cols)]
    blank = np.zeros_like(panels[0])
    blank[..., 3] = 1
    lines = [np.concatenate(r + [blank] * (cols - len(r)), axis=1) for r in rows]
    return np.concatenate(list(reversed(lines)), axis=0)


# per mesh: Blender rotation for the sheet pose and a fit size (ortho scale)
VIEW = {  # (rotation degrees, ortho scale, z offset) in a 3/4 view; flat XY meshes stay facing the camera
    "trace_line": ((0, 0, 0), 1.6, -0.5), "star_dot": ((0, 0, 0), 1.2, 0), "star_finial": ((0, 0, 25), 2.0, 0),
    "ring_thin": ((0, 0, 0), 2.9, 0), "ring_wide": ((0, 0, 0), 2.9, 0), "shard_orbit": ((0, 0, 30), 1.0, 0),
    "burst_spikes": ((0, 0, 0), 2.6, 0), "trail_ribbon": ((0, 0, 30), 1.6, -0.5), "motes": ((0, 0, 0), 2.7, 0),
}
FACING = {"star_dot", "burst_spikes"}   # billboards: shown straight from the front (-Z Roblox = +Y Blender)


def panel(name, bg, path, copies=((1.0, 0.0),), size=(800, 600), ortho=None, note=""):
    sc = new_scene("vfx2_panel", size, bg)
    rot, osc, dz = VIEW[name]
    ortho = ortho or osc
    for s, dx in copies:
        place(sc.collection, name, (dx, 0, dz * s), tuple(math.radians(r) for r in rot), (s, s, s))
    elev = 0 if name in FACING else 25
    e = math.radians(elev)
    d = 20
    hh = ortho * 1.25 * min(1.0, size[1] / size[0]) / 2           # half the visible height
    look = (0, 0, -hh * 0.12)
    camera(sc, (look[0], look[1] + d * math.cos(e), look[2] + d * math.sin(e)), look, ortho=ortho * 1.25)
    ly = -hh * 0.92
    label(sc.collection, name + note, (0, 0, ly),
          (math.radians(90 - elev), 0, math.radians(180)), size=ortho * 0.075, colour=(0.8, 0.8, 0.85))
    return render(sc, path)


def sheet():
    os.makedirs(EVID, exist_ok=True)
    tmp = os.path.join(EVID, "_b02_tmp.png")
    bg = (0.006, 0.007, 0.014)
    tris = {n: len(to_rbx_verts(MESHES[n](), DOUBLE[n])[1]) for n in NAMES}
    panels = [panel(n, bg, tmp, note="  (%d tris)" % tris[n]) for n in NAMES]
    save_png(grid(panels, 3), os.path.join(EVID, "B02_vfx2_sheet.png"))
    # three scales side by side: 0.5, 1, 2 (spaced by the largest)
    panels = []
    for n in NAMES:
        osc = VIEW[n][1]
        panels.append(panel(n, bg, tmp, copies=((0.5, osc * 1.55), (1.0, osc * 0.75), (2.0, -osc * 0.9)),
                            size=(1200, 640), ortho=osc * 3.3, note="  x0.5  x1  x2"))
    save_png(grid(panels, 3), os.path.join(EVID, "B02_vfx2_scales.png"))
    os.remove(tmp)


MYTHIC = (0.85, 0.35, 1.0)
CELEST = (0.55, 0.85, 1.0)


def mock_outline():
    sc = new_scene("vfx2_mock_outline", (1200, 900), (0.01, 0.008, 0.02))
    c = sc.collection
    # a house front 6 wide, walls 4, roof peak 6.6 (Blender X across, Z up, front face at y = -2)
    y = -2.0
    # the two traces of the spec: front base corner -> eave -> roof peak, meeting at the peak
    for x in (-3, 3):
        line(c, (x, y, 0), (x, y, 4), tint=MYTHIC)
        line(c, (x, y, 4), (0, y, 6.6), tint=MYTHIC)
    line(c, (-3, y, 0), (3, y, 0), width=0.8, tint=MYTHIC, alpha=0.4)
    # back edges, fainter (the outline drawn round the silhouette's depth)
    for x in (-3, 3):
        line(c, (x, y, 0), (x, 2, 0), width=0.8, tint=MYTHIC, alpha=0.3)
        line(c, (x, 2, 0), (x, 2, 4), width=0.8, tint=MYTHIC, alpha=0.3)
        line(c, (x, 2, 4), (0, 2, 6.6), width=0.8, tint=MYTHIC, alpha=0.3)
    place(c, "burst_spikes", (0, y - 0.1, 6.6), (0, 0, 0), (0.9, 0.9, 0.9), tint=(1, 0.75, 1.0), alpha=0.8)
    place(c, "ring_thin", (0, 0, 0.02), (0, 0, 0), (5.5, 5.5, 5.5), tint=MYTHIC, alpha=0.6)
    for k, (x, z) in enumerate(((-3.6, 1.4), (3.7, 2.2), (-2.0, 6.2), (2.2, 5.9), (0.5, 7.8))):
        place(c, "shard_orbit", (x, y - 0.3, z), (0.3 * k, 0.5, 0.8 * k), (1.2, 1.2, 1.2), tint=(1, 0.7, 1.0), tag=str(k))
    camera(sc, (7, -17, 6.5), (0, 0, 3.3), lens=45)
    return render(sc, os.path.join(EVID, "B02_mock_house_outline.png"))


def mock_constellation():
    sc = new_scene("vfx2_mock_constellation", (1000, 1200), (0.004, 0.008, 0.03))
    c = sc.collection
    base = 9.0   # 9 to 14 studs above the nest
    # a small tower: tall body, a band of eaves, a narrower top storey and a spire
    P = {"bl": (-1.2, 0, base), "br": (1.2, 0, base), "ml": (-1.2, 0, base + 2.6), "mr": (1.2, 0, base + 2.6),
         "el": (-1.7, 0, base + 2.9), "er": (1.7, 0, base + 2.9), "tl": (-0.8, 0, base + 3.6), "tr": (0.8, 0, base + 3.6),
         "pk": (0, 0, base + 5.0)}
    edges = [("bl", "br"), ("bl", "ml"), ("br", "mr"), ("ml", "el"), ("mr", "er"), ("el", "er"), ("el", "tl"),
             ("er", "tr"), ("tl", "pk"), ("tr", "pk")]
    for a, b in edges:
        line(c, P[a], P[b], width=0.7, tint=CELEST, alpha=0.55, strength=1.6)
    for n, p in P.items():
        s_ = 2.4 if n == "pk" else 1.6
        place(c, "star_dot", p, (0, 0, 0), (s_, s_, s_), tint=(1.0, 0.95, 0.78), tag=n)
    place(c, "motes", (0, 0.5, base + 2.5), (0, 0, 0), (3.6, 3.6, 3.6), tint=(0.8, 0.9, 1.0), alpha=0.7)
    camera(sc, (0, -13, base - 1.5), (0, 0, base + 2.4), lens=40)
    return render(sc, os.path.join(EVID, "B02_mock_constellation_tower.png"))


def mock_touchdown():
    sc = new_scene("vfx2_mock_touchdown", (1200, 900), (0.012, 0.014, 0.03))
    c = sc.collection
    # ground and a box building stand-in (the only non-pack shapes, for scale)
    def box(nm, lo, hi, col):
        v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me = bpy.data.meshes.new(nm)
        me.from_pydata(v, [], f)
        me.materials.append(solid_material(nm, col))
        ob = bpy.data.objects.new(nm, me)
        c.objects.link(ob)
    box("mock_ground", (-20, -20, -0.2), (20, 20, 0), (0.05, 0.06, 0.08))
    box("mock_box", (-2, -2, 0), (2, 2, 5), (0.35, 0.33, 0.42))
    sun = bpy.data.lights.new("mock_sun", "SUN")
    sun.energy = 1.2
    so = bpy.data.objects.new("mock_sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(30))
    c.objects.link(so)
    place(c, "ring_wide", (0, 0, 0.02), (0, 0, 0), (7.5, 7.5, 7.5), tint=CELEST, alpha=0.5)
    place(c, "ring_thin", (0, 0, 0.03), (0, 0, 0), (10.5, 10.5, 10.5), tint=(0.85, 0.95, 1.0), alpha=0.5)
    place(c, "burst_spikes", (0, 2.6, 3.0), (0, 0, 0), (5.0, 5.0, 5.0), tint=(1.0, 0.9, 0.6), alpha=0.45)
    place(c, "motes", (0, 0, 3.5), (0, 0, 0), (5.0, 5.0, 4.0), tint=(1.0, 0.95, 0.75))
    place(c, "star_finial", (0, 0, 6.6), (0, 0, math.radians(20)), (1.2, 1.2, 1.2), tint=(1.0, 0.85, 0.4), strength=2.6)
    place(c, "trail_ribbon", (0, 0, 7.3), (0, 0, math.radians(30)), (1.0, 1.0, 1.6), tint=(0.8, 0.9, 1.0), alpha=0.35)
    camera(sc, (11, -20, 7.5), (0, 0, 3.8), lens=40)
    return render(sc, os.path.join(EVID, "B02_mock_touchdown.png"))


def build_scene():
    sc = bpy.data.scenes.get("hac_vfx2") or bpy.data.scenes.new("hac_vfx2")
    for ob in list(sc.collection.all_objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for k, n in enumerate(NAMES):
        place(sc.collection, n, (k * 2.5, 0, 0))
    return sc


def main():
    if MODE in ("all", "export"):
        export_all()
    build_scene()
    if MODE in ("all", "sheet"):
        sheet()
        for f in (mock_outline, mock_constellation, mock_touchdown):
            f()
        print("previews in", EVID)
    for s in list(bpy.data.scenes):
        if s.name.startswith("vfx2_mock") or s.name == "vfx2_panel" or s.name == "Scene":
            for ob in list(s.collection.all_objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            if s.name != "Scene" and len(bpy.data.scenes) > 1:
                bpy.data.scenes.remove(s)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("DONE", MODE)


main()
