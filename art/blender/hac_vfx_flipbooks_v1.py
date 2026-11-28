"""Hatch a City: particle textures and flipbook sheets, vfx_flip_v1 (worker B15, milestone 11).

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_vfx_flipbooks_v1.py -- all
Modes: all | sheets (textures + checks + flashing) | mockups (needs the textures) | check (self-check only)

Technique: every frame is a real Cycles (CPU) render of an orthographic camera looking at emission-only geometry on a
black world: camera-facing sprite quads with procedural shader-node falloffs (gaussian dot, ring, tapered 4-point star,
streak, 4D noise) and bmesh meshes (the swirl ribbon, the snowflake). Additive (Emission + Transparent) materials, so
overlaps add like LightEmission 1. Each render is written as linear EXR, read back through bpy.data.images, turned into
a white texture whose alpha is 1 - exp(-k * luminance) (RGB = 1 everywhere: no dark fringes when tinted), passed through
a radial safety window, and assembled with numpy into the sheet, which is saved with Blender's own image API (PNG,
straight alpha). Frame order: left to right, top row first. Outputs: art/export/vfx_flip_v1/*.png; previews and the
flashing table: evidence/2026-11-16/m11/B15_*. Temporary renders: %TEMP%/B15_vfx_frames.
Built with Blender 5.2.
"""
import bpy, bmesh, math, os, sys, json, random, zlib, time
import numpy as np
from mathutils import Vector, Quaternion, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "art", "export", "vfx_flip_v1")
EVID = os.path.join(ROOT, "evidence", "2026-11-16", "m11")
TMP = os.path.join(os.environ.get("TEMP", HERE), "B15_vfx_frames")
BLEND = os.path.join(HERE, "hac_vfx_flipbooks_v1.blend")
for d in (OUT, EVID, TMP):
    os.makedirs(d, exist_ok=True)

SHEET = 1024
ALPHA_K = 1.25          # alpha = 1 - exp(-ALPHA_K * L)
THREADS = 8             # other workers share this machine


def rng_for(name):
    return random.Random(zlib.crc32(name.encode()))


def ease_out(x, p=3.0):
    x = min(1.0, max(0.0, x))
    return 1.0 - (1.0 - x) ** p


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------------------------------------------------------------
# scene
# ---------------------------------------------------------------------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_cycles(sc, res, samples):
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_denoising = False
    try:
        c.use_adaptive_sampling = False
    except Exception:
        pass
    c.transparent_max_bounces = 160
    c.max_bounces = 4
    sc.render.threads_mode = "FIXED"
    sc.render.threads = THREADS
    sc.render.resolution_x = res[0]
    sc.render.resolution_y = res[1]
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.use_compositing = False
    sc.render.use_sequencer = False


def frames_scene():
    sc = bpy.context.scene
    sc.name = "B15_frames"
    setup_cycles(sc, (256, 256), 24)
    try:
        sc.render.image_settings.media_type = "IMAGE"
    except Exception:
        pass
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "32"
    w = bpy.data.worlds.new("B15_black")
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    bg.inputs["Strength"].default_value = 0.0
    sc.world = w
    cam = bpy.data.cameras.new("B15_ortho")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new("B15_ortho", cam)
    sc.collection.objects.link(co)
    co.location = (0, 0, 10)
    sc.camera = co
    return sc


# ---------------------------------------------------------------------------------------------------------------------
# shader expression helper
# ---------------------------------------------------------------------------------------------------------------------
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()

    def node(self, t):
        return self.nt.nodes.new(t)

    def _in(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        else:
            self.nt.links.new(v, sock)

    def m(self, op, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self._in(n.inputs[i], v)
        return n.outputs[0]

    def add(self, a, b): return self.m("ADD", a, b)
    def sub(self, a, b): return self.m("SUBTRACT", a, b)
    def mul(self, a, b): return self.m("MULTIPLY", a, b)
    def div(self, a, b): return self.m("DIVIDE", a, b)
    def sq(self, a): return self.m("MULTIPLY", a, a)
    def exp(self, a): return self.m("EXPONENT", a)
    def abs(self, a): return self.m("ABSOLUTE", a)
    def mx(self, a, b): return self.m("MAXIMUM", a, b)
    def mn(self, a, b): return self.m("MINIMUM", a, b)
    def pw(self, a, b): return self.m("POWER", a, b)

    def clamp01(self, a):
        return self.mn(self.mx(a, 0.0), 1.0)

    def val(self, name, v):
        n = self.node("ShaderNodeValue")
        n.name = name
        n.outputs[0].default_value = v
        return n.outputs[0]

    def uv(self):
        tc = self.node("ShaderNodeTexCoord")
        sep = self.node("ShaderNodeSeparateXYZ")
        self.nt.links.new(tc.outputs["UV"], sep.inputs[0])
        u = self.sub(self.mul(sep.outputs[0], 2.0), 1.0)
        v = self.sub(self.mul(sep.outputs[1], 2.0), 1.0)
        return u, v, tc

    def attr(self, name):
        a = self.node("ShaderNodeAttribute")
        a.attribute_type = "OBJECT"
        a.attribute_name = name
        return a.outputs["Fac"]

    def out_additive(self, strength):
        em = self.node("ShaderNodeEmission")
        em.inputs["Color"].default_value = (1, 1, 1, 1)
        self._in(em.inputs["Strength"], strength)
        tr = self.node("ShaderNodeBsdfTransparent")
        ad = self.node("ShaderNodeAddShader")
        self.nt.links.new(em.outputs[0], ad.inputs[0])
        self.nt.links.new(tr.outputs[0], ad.inputs[1])
        o = self.node("ShaderNodeOutputMaterial")
        self.nt.links.new(ad.outputs[0], o.inputs["Surface"])


def new_mat(name):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    return mat


def gauss_expr(nb, u, v, sigma):
    r2 = nb.add(nb.sq(u), nb.sq(v))
    return nb.exp(nb.mul(r2, -1.0 / (sigma * sigma)))


def mat_gauss(sigma=0.42):
    """soft dot: exp(-r^2/s^2), zero-ish at the quad edge"""
    mat = new_mat("B15_gauss")
    nb = NB(mat)
    u, v, _ = nb.uv()
    nb.out_additive(nb.mul(gauss_expr(nb, u, v, sigma), nb.attr("hac_i")))
    return mat


def star4_expr(nb, u, v, w=0.11, core=1.4):
    au, av = nb.abs(u), nb.abs(v)
    tu = nb.clamp01(nb.sub(1.0, au))          # taper along the u ray
    tv = nb.clamp01(nb.sub(1.0, av))
    wu = nb.add(nb.sq(nb.mul(tu, w)), 1e-5)
    wv = nb.add(nb.sq(nb.mul(tv, w)), 1e-5)
    ray_u = nb.mul(nb.exp(nb.mul(nb.div(nb.sq(v), wu), -1.0)), nb.pw(tu, 2.2))
    ray_v = nb.mul(nb.exp(nb.mul(nb.div(nb.sq(u), wv), -1.0)), nb.pw(tv, 2.2))
    r2 = nb.add(nb.sq(u), nb.sq(v))
    c1 = nb.mul(nb.exp(nb.mul(r2, -1.0 / 0.012)), core)
    c2 = nb.mul(nb.exp(nb.mul(r2, -1.0 / 0.09)), 0.45)
    return nb.add(nb.add(ray_u, ray_v), nb.add(c1, c2))


def mat_star4():
    mat = new_mat("B15_star4")
    nb = NB(mat)
    u, v, _ = nb.uv()
    nb.out_additive(nb.mul(star4_expr(nb, u, v), nb.attr("hac_i")))
    return mat


def mat_streak():
    """streak along local +u (head at u = +1 side), tapered tail"""
    mat = new_mat("B15_streak")
    nb = NB(mat)
    u, v, _ = nb.uv()
    s = nb.clamp01(nb.mul(nb.add(u, 1.0), 0.5))          # 0 tail .. 1 head
    w = nb.add(0.03, nb.mul(nb.pw(s, 1.4), 0.22))
    across = nb.exp(nb.mul(nb.div(nb.sq(v), nb.sq(w)), -1.0))
    along = nb.mul(nb.pw(s, 1.3), nb.clamp01(nb.mul(nb.sub(1.0, s), 6.0)))
    nb.out_additive(nb.mul(nb.mul(across, along), nb.attr("hac_i")))
    return mat


def mat_ring(name, noise=0.0):
    """ring exp(-((r-R)/W)^2) with values R, W, NW (noise W) and optional 4D noise modulation"""
    mat = new_mat(name)
    nb = NB(mat)
    u, v, tc = nb.uv()
    R = nb.val("R", 0.5)
    W = nb.val("W", 0.1)
    r = nb.m("SQRT", nb.add(nb.sq(u), nb.sq(v)))
    f = nb.exp(nb.mul(nb.sq(nb.div(nb.sub(r, R), W)), -1.0))
    if noise > 0:
        nz = nb.node("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nb.nt.links.new(tc.outputs["UV"], nz.inputs["Vector"])
        nb.nt.links.new(nb.val("NW", 0.0), nz.inputs["W"])
        nz.inputs["Scale"].default_value = 4.0
        nz.inputs["Detail"].default_value = 3.0
        nz.inputs["Roughness"].default_value = 0.55
        mod = nb.add(1.0 - noise, nb.mul(nb.clamp01(nb.mul(nb.sub(nz.outputs["Fac"], 0.3), 2.5)), noise))
        f = nb.mul(f, mod)
    nb.out_additive(nb.mul(f, nb.attr("hac_i")))
    return mat


def mat_cloud():
    """soft gaussian blob broken up by 4D noise (snow powder base)"""
    mat = new_mat("B15_cloud")
    nb = NB(mat)
    u, v, tc = nb.uv()
    g = gauss_expr(nb, u, v, 0.45)
    nz = nb.node("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nb.nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nb.nt.links.new(nb.val("NW", 0.0), nz.inputs["W"])
    nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 4.0
    mod = nb.add(0.35, nb.mul(nb.clamp01(nb.mul(nb.sub(nz.outputs["Fac"], 0.35), 2.2)), 0.9))
    nb.out_additive(nb.mul(nb.mul(g, mod), nb.attr("hac_i")))
    return mat


def mat_ribbon():
    """ribbon mesh: UV x = 0 tail .. 1 head, UV y across"""
    mat = new_mat("B15_ribbon")
    nb = NB(mat)
    tc = nb.node("ShaderNodeTexCoord")
    sep = nb.node("ShaderNodeSeparateXYZ")
    nb.nt.links.new(tc.outputs["UV"], sep.inputs[0])
    s, a = sep.outputs[0], nb.sub(nb.mul(sep.outputs[1], 2.0), 1.0)
    across = nb.exp(nb.mul(nb.sq(nb.div(a, 0.5)), -1.0))
    along = nb.mul(nb.pw(s, 1.8), nb.clamp01(nb.mul(nb.sub(1.0, s), 9.0)))
    nb.out_additive(nb.mul(nb.mul(across, along), nb.attr("hac_i")))
    return mat


def mat_solid():
    mat = new_mat("B15_solid")
    nb = NB(mat)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    nb.nt.links.new(nb.attr("hac_i"), em.inputs["Strength"])
    o = nb.node("ShaderNodeOutputMaterial")
    nb.nt.links.new(em.outputs[0], o.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------------------------------------------------
# sprite objects
# ---------------------------------------------------------------------------------------------------------------------
QUADS = {}


def quad_mesh(mat):
    if mat.name in QUADS:
        return QUADS[mat.name]
    me = bpy.data.meshes.new("Q_" + mat.name)
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap")
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uvl.data[i].uv = c
    me.materials.append(mat)
    QUADS[mat.name] = me
    return me


class Frame:
    """objects for one frame; cleared after the render"""

    def __init__(self, sc):
        self.sc = sc
        self.objs = []
        self.meshes = []

    def sprite(self, mat, x, y, size, inten, rot=0.0, sx=1.0, sy=1.0, z=0.0):
        o = bpy.data.objects.new("s", quad_mesh(mat))
        o.location = (x, y, z + 0.004 * len(self.objs))   # no coplanar quads (Cycles skips or doubles them)
        o.rotation_euler = (0, 0, rot)
        o.scale = (size * sx, size * sy, 1)
        o["hac_i"] = float(inten)
        self.sc.collection.objects.link(o)
        self.objs.append(o)
        return o

    def mesh(self, me, mat, inten, matrix=None):
        me.materials.append(mat)
        o = bpy.data.objects.new("m", me)
        o["hac_i"] = float(inten)
        if matrix is not None:
            o.matrix_world = matrix
        self.sc.collection.objects.link(o)
        self.objs.append(o)
        self.meshes.append(me)
        return o

    def clear(self):
        for o in self.objs:
            bpy.data.objects.remove(o, do_unlink=True)
        for me in self.meshes:
            bpy.data.meshes.remove(me)
        self.objs, self.meshes = [], []


def render_lum(sc, res, tag):
    sc.render.resolution_x = sc.render.resolution_y = res
    path = os.path.join(TMP, tag + ".exr")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    a = np.empty(res * res * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(res, res, 4)[::-1]                                   # top row first
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def blur(img, sigma):
    if sigma <= 0:
        return img
    r = int(math.ceil(sigma * 3))
    k = np.exp(-(np.arange(-r, r + 1) ** 2) / (2 * sigma * sigma))
    k /= k.sum()
    p = np.pad(img, r, mode="constant")
    t = np.apply_along_axis(lambda m: np.convolve(m, k, mode="valid"), 0, p)
    return np.apply_along_axis(lambda m: np.convolve(m, k, mode="valid"), 1, t)


def window(res):
    """radial safety window: 1 inside r 0.80, 0 beyond r 0.90 (cell units, r = 1 at the cell edge)"""
    c = (np.arange(res) + 0.5) / res * 2 - 1
    r = np.sqrt(c[None, :] ** 2 + c[:, None] ** 2)
    x = np.clip((0.90 - r) / 0.10, 0, 1)
    return x * x * (3 - 2 * x), r


def to_alpha(L, glow=0.0, glow_sigma=0.0, k=ALPHA_K):
    if glow > 0:
        L = L + glow * blur(L, glow_sigma)
    a = 1.0 - np.exp(-k * np.maximum(L, 0))
    a[a < 1.0 / 600] = 0.0
    w, r = window(L.shape[0])
    clipped = float((a * (1 - w)).max())
    return a * w, clipped


# ---------------------------------------------------------------------------------------------------------------------
# effect designs: each returns a function(frame_obj, i, n) that places geometry for frame i
# ---------------------------------------------------------------------------------------------------------------------
M = {}


def mats():
    M["gauss"] = mat_gauss()
    M["star"] = mat_star4()
    M["streak"] = mat_streak()
    M["ring_shock"] = mat_ring("B15_ring_shock", noise=0.75)
    M["ring_halo"] = mat_ring("B15_ring_halo", noise=0.0)
    M["ring_plain"] = mat_ring("B15_ring_plain", noise=0.0)
    M["cloud"] = mat_cloud()
    M["ribbon"] = mat_ribbon()
    M["solid"] = mat_solid()


def setval(mat, name, v):
    mat.node_tree.nodes[name].outputs[0].default_value = v


def fx_spark_burst():
    rr = rng_for("spark_burst")
    rays = [(k * math.tau / 8 + rr.uniform(-0.12, 0.12), rr.uniform(0.85, 1.0)) for k in range(8)]
    glints = []
    for k in range(15):
        a = k * math.tau / 15 + rr.uniform(-0.18, 0.18)
        glints.append(dict(a=a, d=rr.uniform(0.52, 0.74), s=rr.uniform(0.07, 0.11),
                           ph=rr.uniform(0, math.tau), sp=rr.uniform(1.4, 2.2), i=rr.uniform(0.8, 1.2)))

    def place(F, i, n):
        # size snaps open in frames 0-3; mean brightness peaks at frame 4 (0.15 s at 26.7 fps)
        open_ = ease_out((i + 1) / 4.0, 2.5)
        if i <= 4:
            ci = 0.7 + 1.4 * (i / 4.0)
        else:
            ci = 2.1 * math.exp(-(i - 4) / 2.0)
        F.sprite(M["gauss"], 0, 0, 0.16 + 0.22 * open_, ci)
        F.sprite(M["star"], 0, 0, 0.30 + 0.25 * open_, 0.5 * ci, rot=math.radians(45 * 0))
        ray_i = (0.4 + 0.6 * i / 4.0) if i <= 4 else max(0.0, 1.0 - (i - 4) / 3.0)
        if ray_i > 0:
            for a, l in rays:
                L = 0.62 * l * open_
                F.sprite(M["streak"], math.cos(a) * L * 0.5, math.sin(a) * L * 0.5, L * 0.5, 1.1 * ray_i,
                         rot=a, sy=0.22)
        if i >= 3:
            t = (i - 3) / (n - 4)
            for g in glints:
                d = 0.22 + (g["d"] - 0.22) * ease_out(t, 2.2)
                fade = max(0.12, (1 - t) ** 1.2)
                tw = 0.8 + 0.2 * math.sin(g["ph"] + i * g["sp"])
                grow = min(1.0, (i - 2) / 2.0)
                F.sprite(M["star"], math.cos(g["a"]) * d, math.sin(g["a"]) * d, g["s"] * grow * (1.1 - 0.35 * t),
                         g["i"] * 1.6 * fade * tw, rot=g["ph"] * 0.1)
    return place


def fx_magic_swirl():
    rr = rng_for("magic_swirl")
    motes = [(rr.uniform(0.15, 0.85), rr.uniform(-0.5, 0.5), rr.uniform(0.03, 0.05)) for _ in range(5)]
    tilt = Matrix.Rotation(math.radians(32), 4, "X")

    def ribbon(theta0):
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        N = 72
        span = math.radians(250)
        rows = []
        for k in range(N + 1):
            s = k / N
            r = 0.78 - 0.42 * s ** 1.15
            th = theta0 + span * s
            w = 0.035 + 0.11 * s ** 1.3
            c = Vector((math.cos(th) * r, math.sin(th) * r, 0))
            nrm = Vector((math.cos(th), math.sin(th), 0))
            rows.append((bm.verts.new(c - nrm * w), bm.verts.new(c + nrm * w), s))
        for k in range(N):
            a0, b0, s0 = rows[k]
            a1, b1, s1 = rows[k + 1]
            f = bm.faces.new((a0, a1, b1, b0))
            for lp, uvc in zip(f.loops, [(s0, 0), (s1, 0), (s1, 1), (s0, 1)]):
                lp[uvl].uv = uvc
        me = bpy.data.meshes.new("ribbon")
        bm.to_mesh(me)
        bm.free()
        return me

    def place(F, i, n):
        rot = math.pi * i / n                    # 2 arms: half a turn per loop -> seamless
        F.sprite(M["gauss"], 0, 0, 0.42, 0.45)
        for arm in range(2):
            th0 = rot + arm * math.pi
            F.mesh(ribbon(th0), M["ribbon"], 1.5, tilt)
            # head sparkle at s = 0.93 and trailing motes, all rigid with the arm (loops with it)
            for s, off, sz in [(0.93, 0.0, 0.09)] + motes:
                r = 0.78 - 0.42 * s ** 1.15 + off * 0.12
                th = th0 + math.radians(250) * s
                p = tilt @ Vector((math.cos(th) * r, math.sin(th) * r, 0))
                if s == 0.93:
                    F.sprite(M["star"], p.x, p.y, 0.16, 1.2, rot=math.radians(15), z=1.0)
                else:
                    F.sprite(M["gauss"], p.x, p.y, sz * 2.2, 0.9 * s, z=1.0)
    return place


def fx_shock_puff():
    rr = rng_for("shock_puff")
    blobs = [(k * math.tau / 11 + rr.uniform(-0.2, 0.2), rr.uniform(0.85, 1.15), rr.uniform(0.6, 1.0)) for k in range(11)]

    def place(F, i, n):
        t = i / (n - 1)
        R = 0.16 + 0.58 * ease_out(t, 2.6)
        W = 0.035 + 0.15 * (1 - t) ** 1.4
        inten = (0.55 + 0.45 * i / 4.0) if i <= 4 else max(0.16, (1 - (i - 4) / (n - 4)) ** 1.25)   # ramp >= 0.15 s
        m = M["ring_shock"]
        setval(m, "R", R / 0.95)
        setval(m, "W", W / 0.95)
        setval(m, "NW", t * 1.4)
        F.sprite(m, 0, 0, 0.95, 1.3 * inten)
        for a, k, bi in blobs:
            d = R * k * 0.98
            F.sprite(M["gauss"], math.cos(a) * d, math.sin(a) * d, W * 1.6 + 0.03, 0.35 * bi * inten)
        F.sprite(M["gauss"], 0, 0, R * 0.9 + 0.05, 0.42 * (1 - t) ** 2.2 + 0.02)
    return place


def fx_star_twinkle():
    def place(F, i, n):
        if i <= 5:
            k = smooth((i + 1) / 6.0)
            s, inten = 0.28 + 0.56 * k, 0.35 + 0.65 * k
        elif i <= 10:
            s, inten = 0.84, 1.0 - 0.04 * math.sin(math.pi * (i - 5) / 5.0)
        else:
            k = (i - 10) / 5.0
            s, inten = 0.84 - 0.30 * k, 1.0 - 0.86 * smooth(k)
        rot = math.radians(6 * math.sin(math.pi * i / 15.0))
        F.sprite(M["star"], 0, 0, s, inten, rot=rot)
        tw = math.sin(math.pi * min(1, max(0, (i - 5) / 6.0)))
        if tw > 0:
            F.sprite(M["star"], 0, 0, 0.50 * s, 0.75 * tw * inten, rot=rot + math.pi / 4)
        F.sprite(M["gauss"], 0, 0, 0.30 * s + 0.05, 0.35 * inten)
    return place


def fx_snow_puff():
    rr = rng_for("snow_puff")
    grains = []
    N = 34
    for k in range(N):
        xn = (k + 0.5) / N * 2 - 1                                  # stratified, so the puff stays symmetric
        xn = max(-1.0, min(1.0, xn + rr.uniform(-0.04, 0.04)))
        grains.append(dict(x0=rr.gauss(0, 0.05), vx=xn * rr.uniform(0.40, 0.60),
                           vy=(0.25 + 0.65 * (1 - abs(xn) ** 1.6)) * rr.uniform(0.35, 1.0),
                           s=rr.uniform(0.035, 0.075), i=rr.uniform(0.45, 0.9), k=rr.uniform(2.2, 4.6)))

    def place(F, i, n):
        t = i / (n - 1)
        rise = (0.6 + 0.4 * i / 2.0) if i <= 2 else 1.0
        fade = max(0.16, (1 - t) ** 1.1) * rise
        for g in grains:
            e = 1 - math.exp(-g["k"] * t)
            x = g["x0"] + g["vx"] * e
            y = -0.42 + g["vy"] * 0.80 * e - 0.20 * t * t             # lift, then settle
            sz = g["s"] * (1 + 1.1 * t)
            F.sprite(M["gauss"], x, y, sz * 1.7, g["i"] * 0.65 * fade)
        m = M["cloud"]
        setval(m, "NW", t * 0.9)
        F.sprite(m, 0, -0.36 + 0.10 * ease_out(t), 0.30 + 0.28 * ease_out(t), 0.35 * fade, sy=0.55)
    return place


def fx_ember_rise():
    def place(F, i, n):
        t = i / (n - 1)
        y = -0.16 + 0.34 * ease_out(t, 1.6)                       # small drift: the emitter moves it
        x = 0.07 * math.sin(math.tau * 0.9 * t + 0.4)
        if i <= 7:
            inten = 0.35 + 0.65 * smooth((i + 1) / 8.0)
        else:
            k = (i - 7) / 8.0
            inten = 1.0 - 0.82 * smooth(k)
            inten *= 1.0 + (0.035 if i % 2 else -0.035)          # gutter flicker, well under the swing limit
        F.sprite(M["gauss"], x, y, 0.16, 2.4 * inten)
        F.sprite(M["gauss"], x, y, 0.52 * (0.7 + 0.3 * inten), 0.30 * inten)
        F.sprite(M["streak"], x, y - 0.24, 0.26, 0.6 * inten, rot=math.pi / 2, sy=0.30)
    return place


def fx_halo_pulse():
    def place(F, i, n):
        t = i / (n - 1)
        k = math.sin(math.pi * min(1.0, t / 0.45)) if t < 0.45 else 1.0
        swell = smooth(t / 0.45) if t < 0.45 else 1.0 - 0.28 * smooth((t - 0.45) / 0.55)
        R = 0.26 + 0.36 * swell
        W = 0.13 - 0.05 * swell
        inten = 0.25 + 0.75 * math.sin(math.pi * min(1.0, (t + 0.06) / 1.06)) ** 1.3
        m = M["ring_halo"]
        setval(m, "R", R / 0.95)
        setval(m, "W", W / 0.95)
        F.sprite(m, 0, 0, 0.95, 1.1 * inten)
        F.sprite(M["gauss"], 0, 0, R * 1.05, 0.40 * inten)
        F.sprite(M["gauss"], 0, 0, 0.16, 0.30 * inten)
    return place


SHEETS = [
    # name, grid, design, alpha gain, glow, glow sigma (px), suggested playback for the flashing check
    ("spark_burst_4x4", 4, fx_spark_burst, 1.25, 0.0, 0, dict(mode="OneShot", lifetime=0.6)),
    ("magic_swirl_8x8", 8, fx_magic_swirl, 1.25, 0.0, 0, dict(mode="Loop", fps=24)),
    ("shock_puff_4x4", 4, fx_shock_puff, 1.3, 0.0, 0, dict(mode="OneShot", lifetime=0.7)),
    ("star_twinkle_4x4", 4, fx_star_twinkle, 1.25, 0.0, 0, dict(mode="OneShot", lifetime=1.4)),
    ("snow_puff_4x4", 4, fx_snow_puff, 1.2, 0.0, 0, dict(mode="OneShot", lifetime=0.9)),
    ("ember_rise_4x4", 4, fx_ember_rise, 1.25, 0.0, 0, dict(mode="OneShot", lifetime=1.6)),
    ("halo_pulse_4x4", 4, fx_halo_pulse, 1.25, 0.0, 0, dict(mode="OneShot", lifetime=1.2)),
]


def single_flake(F):
    bm = bmesh.new()

    def bar(p0, p1, w):
        d = (p1 - p0).normalized()
        nrm = Vector((-d.y, d.x, 0)) * (w / 2)
        vs = [bm.verts.new(p0 - nrm), bm.verts.new(p1 - nrm), bm.verts.new(p1 + nrm), bm.verts.new(p0 + nrm)]
        bm.faces.new(vs)
        cap = [bm.verts.new(p1 + Vector((math.cos(a) * w / 2, math.sin(a) * w / 2, 0))) for a in
               [k * math.tau / 8 for k in range(8)]]
        bm.faces.new(cap)

    for k in range(6):
        a = math.pi / 2 + k * math.tau / 6
        d = Vector((math.cos(a), math.sin(a), 0))
        bar(Vector((0, 0, 0)), d * 0.70, 0.13)
        for pos, ln in [(0.40, 0.22)]:
            base = d * pos
            for sgn in (1, -1):
                b = a + sgn * math.radians(55)
                bar(base, base + Vector((math.cos(b), math.sin(b), 0)) * ln, 0.10)
    hexv = [bm.verts.new((math.cos(math.pi / 2 + k * math.tau / 6) * 0.17, math.sin(math.pi / 2 + k * math.tau / 6) * 0.17, 0))
            for k in range(6)]
    bm.faces.new(hexv)
    me = bpy.data.meshes.new("flake")
    bm.to_mesh(me)
    bm.free()
    F.mesh(me, M["solid"], 1.0)


def single_streak(F):
    # vertical, head at the top (v up), tail tapering downward
    F.sprite(M["streak"], 0, -0.06, 0.80, 2.0, rot=math.pi / 2, sy=0.30)
    F.sprite(M["gauss"], 0, 0.62, 0.16, 1.6)


SINGLES = [
    ("soft_dot", lambda F: F.sprite(M["gauss"], 0, 0, 0.80, 2.4, ), 1.25, 0.0, 0),
    ("soft_star4", lambda F: F.sprite(M["star"], 0, 0, 0.86, 1.5), 1.25, 0.0, 0),
    ("soft_flake", single_flake, 1.6, 1.1, 5.0),
    ("soft_streak", single_streak, 1.25, 0.0, 0),
    ("soft_ring", None, 1.25, 0.0, 0),
]


def single_ring(F):
    m = M["ring_plain"]
    setval(m, "R", 0.62 / 0.95)
    setval(m, "W", 0.085 / 0.95)
    F.sprite(m, 0, 0, 0.95, 1.6)
    F.sprite(M["gauss"], 0, 0, 0.55, 0.12)


SINGLES[4] = ("soft_ring", single_ring, 1.25, 0.0, 0)


# ---------------------------------------------------------------------------------------------------------------------
# image IO
# ---------------------------------------------------------------------------------------------------------------------
def save_png(path, rgba):
    """rgba: (H, W, 4) float, top row first"""
    h, w = rgba.shape[:2]
    name = os.path.basename(path)
    img = bpy.data.images.new(name, w, h, alpha=True)
    try:
        img.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    img.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def load_png(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    ch = img.channels
    depth = img.depth
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1], ch, depth


def white(alpha):
    out = np.ones(alpha.shape + (4,), np.float32)
    out[..., 3] = alpha
    return out


# ---------------------------------------------------------------------------------------------------------------------
# contact check (numpy, with a tiny 3x5 digit font)
# ---------------------------------------------------------------------------------------------------------------------
FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111", "x": "000101010101000", "p": "110101110100100",
}


def draw_text(img, x, y, s, col, scale=3):
    for ch in s:
        g = FONT.get(ch)
        if g:
            for k, b in enumerate(g):
                if b == "1":
                    r, c = divmod(k, 3)
                    img[y + r * scale:y + (r + 1) * scale, x + c * scale:x + (c + 1) * scale, :3] = col
        x += 4 * scale


def composite(alpha, bg, tint):
    a = alpha[..., None]
    return bg * (1 - a) + np.array(tint) * a


def contact_panel(alpha, grid, bg, tint, label_col, line_col):
    n = alpha.shape[0]
    cell = n // grid
    img = np.zeros((n, n, 3), np.float32) + np.array(bg)
    img[:] = composite(alpha, np.array(bg), tint)
    for k in range(grid + 1):
        p = min(n - 1, k * cell)
        img[p, :, :] = line_col
        img[:, p, :] = line_col
    pad = 12 if cell >= 256 else 8
    for r in range(grid):
        for c in range(grid):
            x0, y0 = c * cell, r * cell
            cx, cy = x0 + cell // 2, y0 + cell // 2
            img[cy, cx - 6:cx + 7] = np.array(line_col) * 0.6 + np.array(bg) * 0.4
            img[cy - 6:cy + 7, cx] = np.array(line_col) * 0.6 + np.array(bg) * 0.4
            # dotted padding guide
            for q in range(x0 + pad, x0 + cell - pad, 6):
                img[y0 + pad, q] = img[y0 + cell - pad, q] = line_col
            for q in range(y0 + pad, y0 + cell - pad, 6):
                img[q, x0 + pad] = img[q, x0 + cell - pad] = line_col
            draw_text(img, x0 + 4, y0 + 4, str(r * grid + c), label_col, 2 if grid == 8 else 3)
    return img


def contact_check(name, alpha, grid):
    dark = contact_panel(alpha, grid, (0.07, 0.08, 0.11), (1, 1, 1), (1.0, 0.85, 0.3), (0.32, 0.34, 0.40))
    light = contact_panel(alpha, grid, (0.87, 0.89, 0.93), (0.30, 0.22, 0.62), (0.75, 0.2, 0.1), (0.62, 0.64, 0.70))
    gap = 16
    n = alpha.shape[0]
    out = np.zeros((n + 2 * gap, 2 * n + 3 * gap, 4), np.float32) + np.array([0.5, 0.5, 0.5, 1.0])
    out[gap:gap + n, gap:gap + n, :3] = dark
    out[gap:gap + n, 2 * gap + n:2 * gap + 2 * n, :3] = light
    out[..., 3] = 1
    save_png(os.path.join(EVID, "B15_%s_check.png" % name), out)


def downsample(a, size):
    n = a.shape[0]
    f = n // size
    return a[:f * size, :f * size].reshape(size, f, size, f).mean(axis=(1, 3))


def singles_check(alphas):
    names = [s[0] for s in SINGLES]
    cw, ch = 300, 256 + 16 + 120
    W = cw * len(names) + 16
    H = 2 * ch + 16
    out = np.zeros((H, W, 4), np.float32) + np.array([0.5, 0.5, 0.5, 1.0])
    for row, (bg, tint) in enumerate([((0.07, 0.08, 0.11), (1, 1, 1)), ((0.87, 0.89, 0.93), (0.30, 0.22, 0.62))]):
        for k, nm in enumerate(names):
            a = alphas[nm]
            x0, y0 = 16 + k * cw, 16 + row * ch
            out[y0:y0 + 256, x0:x0 + 256, :3] = composite(a, np.array(bg), tint)
            out[y0 + 128, x0 + 122:x0 + 135, :3] = 0.5
            out[y0 + 122:y0 + 135, x0 + 128, :3] = 0.5
            # downsampled views: 32, 16, 8 px at 1:1, then the 8 px one enlarged x8 (nearest)
            yy = y0 + 264
            xx = x0
            for s in (32, 16, 8):
                d = downsample(a, s)
                out[yy:yy + s, xx:xx + s, :3] = composite(d, np.array(bg), tint)
                xx += s + 8
            d8 = np.kron(downsample(a, 8), np.ones((12, 12)))
            out[yy:yy + 96, xx:xx + 96, :3] = composite(d8, np.array(bg), tint)
            d16 = np.kron(downsample(a, 16), np.ones((6, 6)))
            out[yy:yy + 96, xx + 104:xx + 200, :3] = composite(d16, np.array(bg), tint)
    save_png(os.path.join(EVID, "B15_singles_check.png"), out)


# ---------------------------------------------------------------------------------------------------------------------
# flashing measurement
# ---------------------------------------------------------------------------------------------------------------------
def flashing(means, play):
    m = np.array(means, dtype=float)
    peak = m.max()
    rel = m / peak
    loop = play["mode"] == "Loop"
    seq = np.append(rel, rel[0]) if loop else rel
    d = np.diff(seq)
    fps = play["fps"] if loop else len(means) / play["lifetime"]
    duration = len(d) / fps if loop else play["lifetime"]
    # reversals: direction changes, ignoring steps under 1 % of the peak
    dirs = [np.sign(x) for x in d if abs(x) >= 0.01]
    rev = sum(1 for a, b in zip(dirs, dirs[1:]) if a != b)
    # large swings: monotone excursions between turning points of >= 10 % of the peak
    pts = [seq[0]]
    last_dir = 0
    for k in range(1, len(seq)):
        step = seq[k] - seq[k - 1]
        dr = np.sign(step) if abs(step) >= 1e-6 else 0
        if dr != 0 and last_dir != 0 and dr != last_dir:
            pts.append(seq[k - 1])
        if dr != 0:
            last_dir = dr
    pts.append(seq[-1])
    swings = [abs(b - a) for a, b in zip(pts, pts[1:])]
    big = sum(1 for s in swings if s >= 0.10)
    # rise time to the peak (s)
    ipk = int(np.argmax(rel))
    return dict(frames=len(means), mode=play["mode"], fps=round(fps, 2), duration_s=round(duration, 3),
                mean_alpha=[round(float(x), 4) for x in m], peak_mean_alpha=round(float(peak), 4),
                max_step_rel=round(float(np.abs(d).max()), 3), reversals=rev, large_swings=big,
                large_swings_per_s=round(big / max(duration, 1.0) if loop else big / max(duration, 1.0), 2),
                peak_frame=ipk, rise_to_peak_s=round(ipk / fps, 3),
                passes=bool(big / max(duration, 1.0) <= 3.0))


# ---------------------------------------------------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------------------------------------------------
def build_sheets():
    sc = frames_scene()
    mats()
    report = {"sheets": {}, "singles": {}}
    single_alphas = {}
    for name, place, k, glow, gs in SINGLES:
        t0 = time.time()
        F = Frame(sc)
        place(F)
        L = render_lum(sc, 256, name)
        F.clear()
        a, clipped = to_alpha(L, glow, gs, k)
        single_alphas[name] = a
        save_png(os.path.join(OUT, name + ".png"), white(a))
        report["singles"][name] = dict(size=256, window_clipped_max=round(clipped, 4), seconds=round(time.time() - t0, 1))
        print("B15 single", name, "%.1fs" % (time.time() - t0), "clip %.4f" % clipped, flush=True)
    singles_check(single_alphas)
    for name, grid, design, k, glow, gs, play in SHEETS:
        t0 = time.time()
        place = design()
        cell = SHEET // grid
        n = grid * grid
        sheet = np.zeros((SHEET, SHEET), np.float32)
        means, clip = [], 0.0
        for i in range(n):
            F = Frame(sc)
            place(F, i, n)
            L = render_lum(sc, cell, "%s_%02d" % (name, i))
            F.clear()
            a, c = to_alpha(L, glow, gs, k)
            clip = max(clip, c)
            r, col = divmod(i, grid)
            sheet[r * cell:(r + 1) * cell, col * cell:(col + 1) * cell] = a
            means.append(float(a.mean()))
        save_png(os.path.join(OUT, name + ".png"), white(sheet))
        contact_check(name, sheet, grid)
        fl = flashing(means, play)
        fl["window_clipped_max"] = round(clip, 4)
        fl["seconds"] = round(time.time() - t0, 1)
        report["sheets"][name] = fl
        print("B15 sheet", name, "%.1fs" % (time.time() - t0), "swings", fl["large_swings"], "rev", fl["reversals"],
              "maxstep", fl["max_step_rel"], "clip %.4f" % clip, flush=True)
    with open(os.path.join(EVID, "B15_flashing.json"), "w") as f:
        json.dump(report, f, indent=1)
    return report


# ---------------------------------------------------------------------------------------------------------------------
# self-check
# ---------------------------------------------------------------------------------------------------------------------
def self_check():
    problems = []
    rows = []
    expect = {s[0]: (SHEET, s[1]) for s in SHEETS}
    expect.update({s[0]: (256, 1) for s in SINGLES})
    for name, (size, grid) in expect.items():
        p = os.path.join(OUT, name + ".png")
        if not os.path.exists(p):
            problems.append(name + ": missing")
            continue
        a, ch, depth = load_png(p)
        h, w = a.shape[:2]
        if h != w:
            problems.append(name + ": not square")
        if (w, h) != (size, size):
            problems.append("%s: size %dx%d, want %d" % (name, w, h, size))
        if ch != 4:
            problems.append(name + ": no alpha channel (%d channels)" % ch)
        if w % grid:
            problems.append(name + ": cells unequal")
        cell = w // grid
        pad = 12 if cell >= 256 else 8
        rgb_min = float(a[..., :3].min())
        empties, touches = [], []
        for i in range(grid * grid):
            r, c = divmod(i, grid)
            al = a[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell, 3]
            if al.max() < 0.04:
                empties.append(i)
            band = al.copy()
            band[pad:cell - pad, pad:cell - pad] = 0
            if band.max() > 0:
                touches.append(i)
        if empties:
            problems.append("%s: empty frames %s" % (name, empties))
        if touches:
            problems.append("%s: frames reach the %d px border band %s" % (name, pad, touches))
        if rgb_min < 0.99:
            problems.append("%s: RGB not white (min %.3f)" % (name, rgb_min))
        rows.append(dict(name=name, size=w, grid=grid, cell=cell, channels=ch, depth=depth, pad_px=pad,
                         empty=empties, touching=touches, rgb_min=round(rgb_min, 3),
                         bytes=os.path.getsize(p)))
    for r in rows:
        print("B15 check", r, flush=True)
    print("B15 SELF-CHECK", "PASS" if not problems else "FAIL", problems, flush=True)
    with open(os.path.join(EVID, "B15_selfcheck.json"), "w") as f:
        json.dump(dict(passed=not problems, problems=problems, files=rows), f, indent=1)
    return not problems


# ---------------------------------------------------------------------------------------------------------------------
# mock-ups: the textures on camera-facing quads, the way particles draw them
# ---------------------------------------------------------------------------------------------------------------------
IMGS = {}
FXMATS = {}


def tex(name):
    if name not in IMGS:
        img = bpy.data.images.load(os.path.join(OUT, name + ".png"), check_existing=True)
        try:
            img.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        img.alpha_mode = "STRAIGHT"
        IMGS[name] = img
    return IMGS[name]


def fx_mat(name, grid, frame, tint, bright, additive):
    key = (name, frame, tuple(round(x, 3) for x in tint), round(bright, 3), additive)
    if key in FXMATS:
        return FXMATS[key]
    mat = new_mat("FX_%s_%d" % (name, frame))
    nb = NB(mat)
    tc = nb.node("ShaderNodeTexCoord")
    vm = nb.node("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY_ADD"
    r, c = divmod(frame, grid)
    vm.inputs[1].default_value = (1.0 / grid, 1.0 / grid, 1.0)
    vm.inputs[2].default_value = (c / grid, 1.0 - (r + 1) / grid, 0.0)
    nb.nt.links.new(tc.outputs["UV"], vm.inputs[0])
    it = nb.node("ShaderNodeTexImage")
    it.image = tex(name)
    it.interpolation = "Linear"
    it.extension = "CLIP"
    nb.nt.links.new(vm.outputs[0], it.inputs["Vector"])
    alpha = it.outputs["Alpha"]
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (tint[0], tint[1], tint[2], 1)
    tr = nb.node("ShaderNodeBsdfTransparent")
    o = nb.node("ShaderNodeOutputMaterial")
    if additive:                                     # LightEmission 1: colour * alpha added
        nb.nt.links.new(nb.mul(alpha, bright), em.inputs["Strength"])
        ad = nb.node("ShaderNodeAddShader")
        nb.nt.links.new(em.outputs[0], ad.inputs[0])
        nb.nt.links.new(tr.outputs[0], ad.inputs[1])
        nb.nt.links.new(ad.outputs[0], o.inputs["Surface"])
    else:                                            # LightEmission 0: normal blend
        em.inputs["Strength"].default_value = bright
        mx = nb.node("ShaderNodeMixShader")
        nb.nt.links.new(alpha, mx.inputs[0])
        nb.nt.links.new(tr.outputs[0], mx.inputs[1])
        nb.nt.links.new(em.outputs[0], mx.inputs[2])
        nb.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    FXMATS[key] = mat
    return mat


def principled(name, col, emit=None, strength=0.0):
    mat = new_mat(name)
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit and "Emission Color" in b.inputs:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return mat


def add_box(sc, name, loc, size, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = loc
    sc.collection.objects.link(o)
    return o


def add_roof(sc, name, loc, w, d, h, mat):
    bm = bmesh.new()
    hw, hd = w / 2, d / 2
    vs = [bm.verts.new(p) for p in [(-hw, -hd, 0), (hw, -hd, 0), (hw, hd, 0), (-hw, hd, 0), (-hw, 0, h), (hw, 0, h)]]
    for f in [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]:
        bm.faces.new([vs[k] for k in f])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = loc
    sc.collection.objects.link(o)
    return o


def house(sc, at, snow=False, lit=False):
    wall = principled("wall", (0.85, 0.62, 0.45))
    roof = principled("roof", (0.92, 0.94, 0.97) if snow else (0.55, 0.22, 0.2))
    win = principled("win", (0.2, 0.25, 0.35), (1.0, 0.78, 0.4), 6.0 if lit else 0.0)
    x, y, z = at
    add_box(sc, "house", (x, y, z + 2.0), (6, 5, 4), wall)
    add_roof(sc, "roof", (x, y, z + 4.0), 6.8, 5.8, 2.6, roof)
    for wx in (-1.5, 1.5):
        add_box(sc, "win", (x + wx, y - 2.52, z + 2.3), (1.0, 0.08, 1.1), win)
    add_box(sc, "door", (x, y - 2.52, z + 1.0), (1.0, 0.08, 2.0), principled("door", (0.35, 0.2, 0.15)))


def mock_scene(name, res=(1280, 720), samples=48):
    sc = bpy.data.scenes.new(name)
    setup_cycles(sc, res, samples)
    try:
        sc.render.image_settings.media_type = "IMAGE"
    except Exception:
        pass
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.cycles.max_bounces = 3
    return sc


def set_world(sc, top, horizon, strength=1.0):
    w = bpy.data.worlds.new(sc.name + "_w")
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    bg = nt.nodes.get("Background")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (*horizon, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    sc.world = w


def camera(sc, loc, target, lens=40):
    cd = bpy.data.cameras.new(sc.name + "_cam")
    cd.lens = lens
    co = bpy.data.objects.new(sc.name + "_cam", cd)
    sc.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    return co


def sun(sc, energy, rot, col=(1, 1, 1)):
    ld = bpy.data.lights.new(sc.name + "_sun", "SUN")
    ld.energy = energy
    ld.color = col
    ld.angle = math.radians(8)
    o = bpy.data.objects.new(sc.name + "_sun", ld)
    o.rotation_euler = [math.radians(a) for a in rot]
    sc.collection.objects.link(o)


def ground(sc, col):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=200)
    me = bpy.data.meshes.new("ground")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(principled("ground", col))
    o = bpy.data.objects.new("ground", me)
    sc.collection.objects.link(o)


FXQUAD = None


def particle(sc, cam, name, grid, frame, pos, size, tint, bright=1.0, additive=True, roll=0.0):
    global FXQUAD
    if FXQUAD is None:
        FXQUAD = bpy.data.meshes.new("fxquad")
        FXQUAD.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        uvl = FXQUAD.uv_layers.new(name="UVMap")
        for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
            uvl.data[i].uv = c
    me = FXQUAD.copy()
    me.materials.append(fx_mat(name, grid, frame, tint, bright, additive))
    o = bpy.data.objects.new("fx_" + name, me)
    o.location = pos
    q = (cam.location - Vector(pos)).to_track_quat("Z", "Y")
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q @ Quaternion((0, 0, 1), roll)
    o.scale = (size / 2, size / 2, 1)
    o.visible_shadow = False
    sc.collection.objects.link(o)
    return o


def nest(sc, at):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=2.6, radius2=3.2, depth=0.8)
    me = bpy.data.meshes.new("nest")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(principled("nest", (0.55, 0.40, 0.25)))
    o = bpy.data.objects.new("nest", me)
    o.location = (at[0], at[1], at[2] + 0.4)
    sc.collection.objects.link(o)


def mock_mythic():
    sc = mock_scene("B15_mock_mythic")
    set_world(sc, (0.18, 0.22, 0.42), (0.55, 0.50, 0.62))
    sun(sc, 1.6, (50, 0, 30), (1.0, 0.9, 0.85))
    sc.view_settings.exposure = -0.4
    ground(sc, (0.30, 0.55, 0.32))
    nest(sc, (0, 0, 0))
    cam = camera(sc, (0, -19, 7.5), (0, 0, 3.4), 40)
    violet, gold, ember = (0.62, 0.32, 1.0), (1.0, 0.78, 0.32), (1.0, 0.62, 0.25)
    particle(sc, cam, "shock_puff_4x4", 4, 6, (0, 0, 2.6), 12.0, violet, 0.9)
    particle(sc, cam, "shock_puff_4x4", 4, 3, (0, 0.2, 2.8), 7.0, (0.85, 0.7, 1.0), 0.45)
    particle(sc, cam, "spark_burst_4x4", 4, 5, (0, -0.5, 3.0), 8.0, gold, 0.95)
    particle(sc, cam, "spark_burst_4x4", 4, 8, (0, -0.4, 3.0), 11.0, violet, 0.9, roll=0.4)
    rr = rng_for("mock_mythic")
    for k in range(9):
        a = rr.uniform(0, math.tau)
        d = rr.uniform(1.5, 4.0)
        particle(sc, cam, "ember_rise_4x4", 4, rr.randint(3, 11),
                 (math.cos(a) * d, math.sin(a) * d * 0.5 - 1, rr.uniform(2.5, 6.5)), rr.uniform(1.2, 2.0), ember, 1.3)
    return sc


def mock_celestial():
    sc = mock_scene("B15_mock_celestial", samples=128)
    set_world(sc, (0.035, 0.05, 0.13), (0.22, 0.20, 0.32))
    sun(sc, 0.35, (70, 0, -40), (0.7, 0.75, 1.0))
    ground(sc, (0.80, 0.84, 0.90))
    house(sc, (0, 0, 0), snow=True, lit=True)
    cam = camera(sc, (0, -24, 6.0), (0, 0, 4.2), 38)
    cool, teal = (0.82, 0.90, 1.0), (0.45, 0.95, 0.90)
    particle(sc, cam, "halo_pulse_4x4", 4, 7, (0, 3.0, 2.2), 16.0, teal, 1.3)
    particle(sc, cam, "halo_pulse_4x4", 4, 4, (0, 3.0, 2.0), 10.0, cool, 0.8)
    particle(sc, cam, "star_twinkle_4x4", 4, 7, (0, 0, 9.6), 3.2, cool, 2.0)
    pts = [(-3.4, -2.6, 0.2), (3.4, -2.6, 0.2), (-3.4, -2.6, 4.0), (3.4, -2.6, 4.0), (-3.4, 2.6, 4.2), (3.4, 2.6, 4.2)]
    for k, p in enumerate(pts):
        particle(sc, cam, "star_twinkle_4x4", 4, 4 + k, (p[0], p[1] - 0.6, p[2] + 0.3), 1.6, cool if k % 2 else teal, 1.6)
    for k, (x, y) in enumerate([(-3.6, -2.4), (3.6, -2.4), (-1.0, -3.2), (1.4, -3.0)]):
        particle(sc, cam, "snow_puff_4x4", 4, 5 + k, (x, y, 0.9), 3.6, (0.92, 0.95, 1.0), 1.1, additive=False)
    rr = rng_for("mock_celestial")
    for k in range(10):
        particle(sc, cam, "soft_star4", 1, 0, (rr.uniform(-9, 9), rr.uniform(4, 10), rr.uniform(9, 13)),
                 rr.uniform(0.5, 0.9), cool, 1.2, roll=rr.uniform(0, 0.4))
    return sc


def mock_snowfall(tex_name, out_name):
    sc = mock_scene(out_name)
    set_world(sc, (0.28, 0.52, 0.85), (0.72, 0.84, 0.95))
    sun(sc, 2.0, (45, 0, 35), (1.0, 0.97, 0.92))
    sc.view_settings.exposure = -0.5
    ground(sc, (0.30, 0.62, 0.36))
    house(sc, (0, 0, 0), snow=True)
    cam = camera(sc, (0, -22, 8.0), (0, 0, 3.6), 40)
    rr = rng_for("mock_snowfall")
    for k in range(170):
        x, y, z = rr.uniform(-14, 14), rr.uniform(-12, 12), rr.uniform(0.5, 16)
        particle(sc, cam, tex_name, 1, 0, (x, y, z), rr.uniform(0.25, 0.5), (1, 1, 1), 1.3, additive=False,
                 roll=rr.uniform(0, math.tau))
    return sc


def build_mockups():
    for builder, out in [(mock_mythic, "B15_mock_mythic_pop"), (mock_celestial, "B15_mock_celestial_touchdown"),
                         (lambda: mock_snowfall("soft_flake", "B15_mock_snowfall_flake"), "B15_mock_snowfall_flake"),
                         (lambda: mock_snowfall("soft_dot", "B15_mock_snowfall_dot"), "B15_mock_snowfall_dot")]:
        t0 = time.time()
        sc = builder()
        sc.render.filepath = os.path.join(EVID, out + ".png")
        with bpy.context.temp_override(scene=sc):
            bpy.ops.render.render(write_still=True, scene=sc.name)
        print("B15 mock", out, "%.1fs" % (time.time() - t0), flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = argv[0] if argv else "all"
    t0 = time.time()
    reset()
    if mode in ("all", "sheets"):
        build_sheets()
    if mode in ("all", "sheets", "check"):
        ok = self_check()
    if mode in ("all", "mockups"):
        build_mockups()
    if mode in ("all", "sheets", "mockups"):
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("B15 done", mode, "%.1fs" % (time.time() - t0), flush=True)


main()
