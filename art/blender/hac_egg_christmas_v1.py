"""Hatch a City - Christmas Egg shell (M10, worker A23): egg type `christmas`.

Deep-red shell, white snow cap with drips, green ribbon on the lid seam (the ShellTop / ShellBottom split falls inside
it), a green bow with a gold bell knot on the front, a gold star on top, snowy foot. Peek: a tiny snowy cottage with a
lit (warm) window looks out of the hole, the same way the v3 eggs show a lit motif.

Reuses art/blender/hac_eggs_v2.py READ-ONLY as a library, exactly as art/blender/hac_eggs_v3.py does (importlib under
another module name, its main() never runs; module globals re-pointed in THIS process only), so stage construction
(Snug / Crack / Peek / Ready / ShellTop / ShellBottom / Shard1-3 / CrackGlow), the 0.2-stud lattice, the zigzag seam
(y 1.9), the 5 degree Ready lean, the greedy mesher, the UVs and the OBJ export are the unmodified v2 code.
hac_eggs_v3.py itself is NOT imported: it runs main() at import time (no __name__ guard) and would rebuild and re-export
eggs_v3. Its small helpers (export_and_convert, render3, flat_material, make_suburban_objects) are COPIED below and
re-pointed at this egg's folder. The .mesh conversion reuses tools/vox_to_rbxmesh.py read-only (convert_egg + checks).

Writes (own new files only):
  art/blender/hac_egg_christmas_v1.blend
  art/export/egg_christmas_v1/hac_egg_palette_christmas_v1.png     256 x 256, 32 columns x 8 px (band 0 only used)
  art/export/egg_christmas_v1/obj/christmas.obj/.mtl
  art/export/egg_christmas_v1/egg_christmas_v1_build.json
  art/export/egg_christmas_v1/rbxmesh/christmas_<Role>.mesh          textured, 36-byte vertices
  art/export/egg_christmas_v1/rbxmesh_split/christmas_<Role>__<colour>.mesh
  art/export/egg_christmas_v1/manifest.json, _tri_summary.json
  docs/m10/drafts/EggChristmasManifest.luau                          (draft; NOT under studio/)
  evidence/2026-11-16/m10/A23_*.png

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
      --python art/blender/hac_egg_christmas_v1.py -- all       (build + export + convert + renders + save)
  modes: all | export (no renders) | look (renders only, nothing exported or saved)
"""
import bpy, math, os, sys, json, glob, importlib.util

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"D:\Vault\Roblox\Hatch a City Dev\art\blender"
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
V2_PATH = os.path.join(HERE, "hac_eggs_v2.py")
SET = "egg_christmas_v1"
EGG = "christmas"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m10")
BLEND = os.path.join(HERE, "hac_egg_christmas_v1.blend")
LUAU = os.path.join(PROJ, "studio", "EggChristmasManifest.luau")  # lead M10: promoted from drafts
MODE = "all"
if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1:
    MODE = sys.argv[sys.argv.index("--") + 1]

_spec = importlib.util.spec_from_file_location("hac_eggs_v2_lib", V2_PATH)
v2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v2)          # defines functions only (main() is guarded by __name__ == "__main__")

put, front_j, theta_of = v2.put, v2.front_j, v2.theta_of

# ---- the existing suburban egg (shop #1), rebuilt in memory with the UNCHANGED v2 configuration (scale reference)
SUB_DATA = v2.build_egg("suburban")
SUB_HEX = dict(v2.HEX)

# ------------------------------------------------------------------ palette (sRGB); one texture column each, band 0
PALX = [
    ("crack_dark", "4A2C2A", False),     # crack lines, interior, cut faces (same as v2 / v3)
    ("crack_glow", "FFA62B", True),      # CrackGlow seam (Neon, same as v2 / v3)
    ("xm_red", "C8283A", False),         # deep festive red shell
    ("xm_red_dark", "8E1A2A", False),    # lower course under the ribbon
    ("xm_snow", "F7FAFC", False),        # snow cap / snowy foot
    ("xm_snow_shade", "D3E2EE", False),  # snow cap top layer (cool shade, so the cap reads as a mound)
    ("xm_green", "2E9A52", False),       # ribbon
    ("xm_green_dark", "1D6B3A", False),  # bow loops
    ("xm_gold", "F2BE3A", False),        # star, bell knot
    ("xm_window", "FFCF4F", False),      # warm lit window (Peek cottage)
    ("xm_wood", "7A4A30", False),        # cottage door / stalk
    ("xm_crack", "FFE9C2", False),       # light crack lines on the shell (dark-on-deep-red read poorly)
]
assert len(PALX) <= 32 and len({n for n, _, _ in PALX}) == len(PALX)

RIBBON_K = (8, 9, 10)          # z 1.6 .. 2.2: covers every seam row (SEAM_K = 9 / 10 / 9 / 8), so the lid cut lies in it


def sec(th, w):
    return int(math.floor((th + 180.0) / w))


def paint_christmas(i, j, k, th, z):
    if k <= 1:
        return "xm_snow"                                   # snowy foot
    if k in RIBBON_K:
        return "xm_green"                                  # ribbon on the seam
    if k >= 14:
        return "xm_snow_shade" if k == 15 else "xm_snow"
    if k >= 12:
        return "xm_snow" if (k == 13 or sec(th, 30.0) % 2 == 0) else "xm_red"    # snow cap edge with drips
    if k == 11:
        return "xm_snow" if sec(th, 30.0) % 4 == 0 else "xm_red"                 # a few longer drips
    if k == 7:
        return "xm_red_dark"                               # shadow course under the ribbon
    return "xm_red"


def feat_christmas(grid, shape, surf):
    # gold star on a short stem on top: front-facing, two voxels thick, five points (two legs, two arms, a tip)
    rows = {16: (0,), 17: (-2, 0, 2), 18: (-2, -1, 0, 1, 2), 19: (-3, -2, -1, 0, 1, 2, 3), 20: (-1, 0, 1), 21: (0,)}
    for k, xs in rows.items():
        for i in xs:
            for j in (-1, 0):
                grid[(i, j, k)] = "xm_gold"
    # bow on the front, low on the ribbon (clear of the Peek hole at k 12): dark-green loops, gold bell knot, tails
    for i, k, col in ((-3, 8, "xm_green_dark"), (-2, 8, "xm_green_dark"), (-2, 9, "xm_green_dark"),
                      (-1, 9, "xm_green_dark"), (-3, 7, "xm_green_dark"), (-2, 7, "xm_green_dark"),
                      (3, 8, "xm_green_dark"), (2, 8, "xm_green_dark"), (2, 9, "xm_green_dark"),
                      (1, 9, "xm_green_dark"), (3, 7, "xm_green_dark"), (2, 7, "xm_green_dark"),
                      (-1, 7, "xm_green_dark"), (1, 7, "xm_green_dark"),
                      (0, 8, "xm_gold"), (0, 7, "xm_gold"),
                      (-1, 6, "xm_green"), (1, 6, "xm_green"), (-2, 5, "xm_green"), (2, 5, "xm_green")):
        jf = front_j(shape, i, k)
        if jf is not None:
            grid[(i, jf + 1, k)] = col
    jf = front_j(shape, 0, 8)
    grid[(0, jf + 2, 8)] = "xm_gold"                       # the bell stands out a little further


def motif_snow_cottage():
    """a tiny red cottage with a warm lit window and a snow roof looks out of the Peek hole"""
    m = {}
    for di in (-1, 0, 1):
        for dj in (1, 2, 3):
            m[(di, dj, 0)] = "xm_window" if (dj == 3 and di == 0) else "xm_red"
            m[(di, dj, 1)] = "xm_window" if (dj == 3 and di == 0) else "xm_red"
    for di in (-2, -1, 0, 1, 2):
        for dj in (1, 2, 3, 4):
            m[(di, dj, 2)] = "xm_snow"
    for dj in (1, 2, 3, 4):
        m[(0, dj, 3)] = "xm_snow"
    m[(0, 0, 0)] = "xm_wood"
    return m


def add_features_x(egg, grid, shape, surf):
    feat_christmas(grid, shape, surf)


# ------------------------------------------------------------------ light crack lines (as v3 does for cyberpunk)
_v2_build_egg = v2.build_egg
LIGHT_CRACK = "xm_crack"


def build_egg_x(egg):
    out = _v2_build_egg(egg)
    snug = out["Snug"]
    for role in ("Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3"):
        g = out[role]
        for c, col in g.items():
            if col == "crack_dark" and snug.get(c) not in (None, "crack_dark"):
                g[c] = LIGHT_CRACK if snug[c] in ("xm_red", "xm_red_dark", "xm_green") else "crack_dark"
    return out


def configure_v2():
    v2.PALETTE = list(PALX)
    v2.PALETTE2 = []
    v2.PIDX = {n: i for i, (n, _, _) in enumerate(PALX)}
    v2.BAND = {n: 0 for n, _, _ in PALX}
    v2.ALL_COLOURS = list(PALX)
    v2.HEX = {n: h for n, h, _ in PALX}
    v2.EMISSIVE = {n for n, _, e in PALX if e}
    v2.PALETTE_FILE = "hac_egg_palette_christmas_v1.png"
    v2.EXPORT = EXPORT
    v2.EVID = EVID
    v2.BLEND = BLEND
    v2.EGGS = [EGG]
    v2.FAMILY = {EGG: EGG}
    v2.SPECS = {EGG: dict(paint=paint_christmas, extra=None, ring=False)}
    v2.MOTIF = {EGG: motif_snow_cottage}
    v2.add_features = add_features_x
    v2.build_egg = build_egg_x


configure_v2()


# ------------------------------------------------------------------ copied from hac_eggs_v3.py (re-pointed)
def srgb_lin(hx):
    r, g, b = v2.hex_rgb(hx)
    return (v2.srgb_to_lin(r), v2.srgb_to_lin(g), v2.srgb_to_lin(b), 1.0)


def flat_material(name, hx):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb_lin(hx)
    b.inputs["Roughness"].default_value = 0.65
    return m


def make_suburban_objects():
    coll = bpy.data.collections.get("ref_suburban_v2") or bpy.data.collections.new("ref_suburban_v2")
    sc = bpy.data.scenes["hac_eggs"]
    if coll.name not in sc.collection.children:
        sc.collection.children.link(coll)
    for ob in list(coll.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for role in ("Snug", "Ready", "CrackGlow"):
        q = v2.mesh_for(role, SUB_DATA[role])
        me = bpy.data.meshes.new("suburban_%s" % role)
        verts, faces = [], []
        for pts, _ in q:
            b = len(verts)
            verts.extend(pts)
            faces.append((b, b + 1, b + 2, b + 3))
        me.from_pydata(verts, [], faces)
        cols = sorted({c for _, c in q})
        for c in cols:
            me.materials.append(flat_material("v2flat_" + c, SUB_HEX[c]))
        for poly, (_, c) in zip(me.polygons, q):
            poly.material_index = cols.index(c)
        ob = bpy.data.objects.new("suburban_%s" % role, me)
        coll.objects.link(ob)
    return coll


def export_and_convert():
    sc = bpy.data.scenes["hac_eggs"]
    build = v2.export(sc)                     # selects the egg collection only (the suburban reference is not exported)
    old = os.path.join(EXPORT, "eggs_v2_build.json")
    build["format"] = "hac-egg-christmas-v1-build/1"
    build["generator"] = "art/blender/hac_egg_christmas_v1.py (library: art/blender/hac_eggs_v2.py, read-only)"
    with open(os.path.join(EXPORT, SET + "_build.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(build, fh, indent=1)
        fh.write("\n")
    if os.path.exists(old):
        os.remove(old)

    sys.path.insert(0, os.path.join(PROJ, "tools"))
    import vox_to_rbxmesh as vox
    vox.EXPORT = EXPORT
    vox.OUT_TEX = os.path.join(EXPORT, "rbxmesh")
    vox.OUT_SPLIT = os.path.join(EXPORT, "rbxmesh_split")
    for d in (vox.OUT_TEX, vox.OUT_SPLIT):
        os.makedirs(d, exist_ok=True)
        for f in glob.glob(os.path.join(d, "*.mesh")):
            os.remove(f)
    pal = build["palette"]
    palette = {c["name"]: c for c in pal["colours"]}
    prefix, split_prefix = "rbxasset://HAC/%s/" % SET, "rbxasset://HAC/%s_split/" % SET
    manifest = {
        "format": "hac-eggs-v2/1",          # same shape as eggs_v2 / eggs_v3
        "set": SET,
        "generator": "art/blender/hac_egg_christmas_v1.py + tools/vox_to_rbxmesh.py convert_egg (Blender %s)"
                     % build["blender"],
        "axes": "Roblox axes, studs: +Y up, egg front faces -Z (LookVector); origin = egg bottom centre; "
                "geometry is stored relative to the egg origin (not recentred)",
        "mesh_id_prefix": prefix,
        "split_mesh_id_prefix": split_prefix,
        "texture": prefix + pal["file"],
        "vertex_size": 36,
        "voxel": build["voxel"], "seam_y": build["seam_y"], "ready_lean_deg": build["lean_deg"],
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "band": c.get("band", 0),
                     "emissive": c["emissive"]} for c in pal["colours"]],
        "eggs": {},
    }
    for egg, e in build["eggs"].items():
        print("==", egg)
        manifest["eggs"][egg] = vox.convert_egg(egg, e, palette, pal["columns"])
    base = vox.base
    n = 0
    for egg, e in manifest["eggs"].items():
        for role, o in e["objects"].items():
            p = os.path.join(vox.OUT_TEX, o["mesh"])
            with open(p, "rb") as fh:
                head = fh.read(13)
            assert head == b"version 2.00\n", (p, head)
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (egg, role)
            assert vox.signed_volume(p) > 0, (egg, role)
            assert sum(base.check_mesh(os.path.join(vox.OUT_SPLIT, f["mesh"]))["faces"] for f in o["fallback"]) == o["tris"]
            n += 1 + len(o["fallback"])
    files = len(glob.glob(os.path.join(vox.OUT_TEX, "*.mesh"))) + len(glob.glob(os.path.join(vox.OUT_SPLIT, "*.mesh")))
    assert files == n, (files, n)
    # contract checks HatchSequence / World rely on
    o = manifest["eggs"][EGG]["objects"]
    for role in ("Snug", "Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "CrackGlow"):
        assert role in o, role
    assert o["ShellTop"]["pivot"] == [0.0, 1.9, 0.0]
    assert o["CrackGlow"]["emissive"] and not o["Snug"]["emissive"]
    text = json.dumps(manifest, indent=1)
    with open(os.path.join(EXPORT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(manifest, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(os.path.dirname(LUAU), exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- DRAFT. Generated by art/blender/hac_egg_christmas_v1.py from art/export/egg_christmas_v1/manifest.json."
                 " Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    summary = {}
    for egg, e in manifest["eggs"].items():
        summary[egg] = {"total": e["tris"], "shell": e["shell_tris"],
                        **{r: e["objects"][r]["tris"] for r in v2.OBJ_ORDER if r in e["objects"]},
                        "Snug_size": e["objects"]["Snug"]["size"], "Ready_size": e["objects"]["Ready"]["size"],
                        "pivots": {r: e["objects"][r]["pivot"] for r in e["objects"]}}
    print("RE-READ OK: %d .mesh files" % n)
    print(json.dumps(summary, indent=1))
    with open(os.path.join(EXPORT, "_tri_summary.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=1)
    return summary


def render3(name, items, labels, out_path, res, ortho=None, elev=24.0, cam_center=None, zc=1.45,
            label_y=2.2, label_size=0.36, persp=None):
    """copied from hac_eggs_v3.render3 (trimmed): per-item scale, camera height, optional perspective camera"""
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    v2.purge_orphans()
    sc = bpy.data.scenes.new(name)
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in
                                                               bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] \
        else "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    w = bpy.data.worlds.get("hac_world") or bpy.data.worlds.new("hac_world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.30, 0.48, 0.68, 1.0)
        bg.inputs["Strength"].default_value = 0.6
    sc.world = w
    coll = sc.collection
    xs = []
    for it in items:
        src, loc, rz = it[0], it[1], it[2]
        ob = src.copy()
        ob.name = "%s__%s" % (name, src.name)
        ob.location = loc
        ob.rotation_euler = (0.0, 0.0, math.radians(rz))
        coll.objects.link(ob)
        xs.append(loc[0])
    lm = v2.label_material()
    for lab in labels:
        text, x = lab[0], lab[1]
        cu = bpy.data.curves.new("%s_label_%d" % (name, len(coll.objects)), "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.size = label_size
        ob = bpy.data.objects.new(cu.name, cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, label_y, 0.28)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        coll.objects.link(ob)
    me = bpy.data.meshes.new(name + "_floor")
    s = 80.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(v2.floor_material())
    coll.objects.link(bpy.data.objects.new(name + "_floor", me))
    sun = bpy.data.lights.new(name + "_sun", "SUN")
    sun.energy = 2.4
    sun.angle = math.radians(8)
    so = bpy.data.objects.new(name + "_sun", sun)
    so.rotation_euler = (math.radians(50), 0.0, math.radians(150))
    coll.objects.link(so)
    fill = bpy.data.lights.new(name + "_fill", "SUN")
    fill.energy = 0.5
    fill.specular_factor = 0.0
    fo = bpy.data.objects.new(name + "_fill", fill)
    fo.rotation_euler = (math.radians(60), 0.0, math.radians(-120))
    coll.objects.link(fo)
    cam = bpy.data.cameras.new(name + "_cam")
    cx = cam_center if cam_center is not None else (min(xs) + max(xs)) / 2.0
    co = bpy.data.objects.new(name + "_cam", cam)
    e = math.radians(elev)
    if persp:
        cam.type = "PERSP"
        cam.lens = persp[0]
        d = persp[1]
    else:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho or ((max(xs) - min(xs)) + 3.6)
        d = 30.0
    co.location = (cx, d * math.cos(e), zc + d * math.sin(e))
    co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
    coll.objects.link(co)
    sc.camera = co
    sc.render.filepath = out_path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return out_path


def obj(n):
    return bpy.data.objects[n]


SP = 3.7
RZ = 35.0


def render_stages():
    """Suburban (shop #1, reference) Snug | christmas Snug, Crack, Peek, Ready + CrackGlow, at the same scale"""
    items, labels = [], []
    row = [("suburban_Snug", "Suburban (ref)"), (EGG + "_Snug", "Snug"), (EGG + "_Crack", "Crack"),
           (EGG + "_Peek", "Peek"), (EGG + "_Ready", "Ready + CrackGlow")]
    N = len(row)
    for n, (name, lab) in enumerate(row):
        x = (N - 1 - n) * SP
        items.append((obj(name), (x, 0.0, 0.0), RZ))
        if name == EGG + "_Ready":
            items.append((obj(EGG + "_CrackGlow"), (x, 0.0, 0.0), RZ))
        labels.append((lab, x))
    p = os.path.join(EVID, "A23_christmas_stages.png")
    render3("r_stages", items, labels, p, res=(2000, 640), zc=2.0, ortho=N * SP + 1.2, label_size=0.3,
            cam_center=(N - 1) * SP / 2.0)
    return p


def render_pieces():
    """Ready | ShellBottom + raised ShellTop + three shards pushed out from their own centres | ShellTop alone"""
    items, labels = [], []
    x0 = 2 * SP
    items += [(obj(EGG + "_Ready"), (x0, 0, 0), RZ), (obj(EGG + "_CrackGlow"), (x0, 0, 0), RZ)]
    labels.append(("Ready", x0))
    items.append((obj(EGG + "_ShellBottom"), (0, 0, 0), RZ))
    items.append((obj(EGG + "_ShellTop"), (0, 0, 1.3), RZ))
    for m, th in enumerate((50.0, 170.0, 290.0), 1):
        a = math.radians(th - RZ)
        items.append((obj("%s_Shard%d" % (EGG, m)), (0.9 * math.sin(a), 0.9 * math.cos(a), 0.6), RZ))
    labels.append(("ShellTop / ShellBottom / Shard1-3", 0.0))
    items.append((obj(EGG + "_ShellBottom"), (-2 * SP, 0, 0), 180.0 + RZ))
    labels.append(("ShellBottom (back)", -2 * SP))
    p = os.path.join(EVID, "A23_christmas_pieces.png")
    render3("r_pieces", items, labels, p, res=(2000, 760), zc=2.2, ortho=5 * SP + 1.0, label_size=0.3,
            cam_center=0.0)
    return p


def render_closeup():
    """Snug and Peek close (perspective, a cradle-like 3/4 view from slightly above)"""
    items = [(obj(EGG + "_Snug"), (1.9, 0, 0), RZ - 15), (obj(EGG + "_Peek"), (-1.9, 0, 0), RZ - 50)]
    p = os.path.join(EVID, "A23_christmas_closeup.png")
    render3("r_close", items, [], p, res=(1600, 1000), zc=2.0, elev=18.0, cam_center=0.0, persp=(50.0, 16.0))
    return p


def render_shop():
    """shop-row read: suburban and christmas Snug at 80 % scale, small (as Boards shows them)"""
    items = [(obj("suburban_Snug"), (SP / 2, 0, 0), 0.0), (obj(EGG + "_Snug"), (-SP / 2, 0, 0), 0.0)]
    p = os.path.join(EVID, "A23_christmas_shop_small.png")
    render3("r_shop", items, [("Suburban", SP / 2), ("Christmas", -SP / 2)], p, res=(360, 220), zc=2.0,
            elev=14.0, ortho=2 * SP + 1.0, label_size=0.4, label_y=2.0)
    return p


# ------------------------------------------------------------------ main
def main():
    os.makedirs(EVID, exist_ok=True)
    sc, info = v2.build()
    make_suburban_objects()
    coll = bpy.data.collections["egg_" + EGG]
    r = {o.name[len(EGG) + 1:]: 2 * len(o.data.polygons) for o in coll.objects}
    print("christmas blender tris:", r, "total", sum(r.values()))
    if MODE in ("all", "export"):
        export_and_convert()
    if MODE in ("all", "look"):
        render_stages()
        render_pieces()
        render_closeup()
        render_shop()
    if MODE in ("all", "export"):
        v2.tidy_and_save()


main()
