"""Hatch a City - M15 Part B, FK4: the two starter buildings with wider window mullions and recessed panes.

BI2 case 5: the window crosses of `corner_bakery` (and `cozy_cottage`, same `window()`) are 0.09 studs wide
(0.10 at the game's 1.15 render scale), under one pixel from the street at 60 to 80 studs, and appear / vanish as the
camera moves. This file IMPORTS `hac_set_v1.py` read-only (that file, its .blend and its exports are never written)
and overrides only the windows:

Round 1 (`--round 1`): the mullion bars only.
  * `window()`: the vertical bar (0.09 x 0.08 x h) and the horizontal bar (w x 0.07 x 0.09) become MULLION_W wide
    (same centre, same depth, same material `trim_white`, same length);
  * the cottage's round attic window bar (0.08 x 0.08 x 0.72, built inline in build_cottage) becomes MULLION_W wide.
Round 2 (default, final): round 1 plus recessed panes. In v1 the dark pane (window_dark, 0.04..0.14 outward of the
wall) stands 0.04 proud of the frame's front (0.10), so its dark side faces are exposed, and the lit pane (w - 0.04)
leaves a 0.02 dark rim of it: sub-pixel dark slivers at every pane edge. Now:
  * the frame box and the dark pane box become ONE closed "tray": the frame's outer box (-0.06..0.10, w + 0.3 by
    h + 0.3, unchanged outline) with a w by h pocket 0.04 deep; the pocket walls are trim_white, the pocket floor
    (at 0.06) is window_dark. No dark face stands in front of the frame; the pocket walls are frame-coloured.
  * the lit pane (stage1_lights) becomes w + 0.04 by h + 0.04 (it overlaps the frame by 0.02 all round, so no dark rim
    is left) at 0.08..0.13: back 0.02 in front of the floor, front 0.03 in front of the frame face, 0.03 behind the
    mullions' back (0.16 / 0.18). Order from the wall out: pane floor, frame face, lit pane, mullions (as v1).
  * the horizontal mullion is 0.04 deep (0.18..0.22, same centre) instead of 0.07, so where the bars cross no two
    same-facing faces are closer than 0.02 (v1: fronts 0.24 / 0.235, backs 0.16 / 0.165).
  * the cottage's round attic window: same tray with an octagonal outline (frame r 0.5, pocket = the old glass r 0.36,
    floor 0.04 behind the frame face), the lit disc r 0.38 at 0.08..0.12 (its front 0.01 short of the bar's back).
Everything else is built by the original code, unchanged.

Writes (all NEW):
    art/blender/hac_set_v1_fk4_mullions.blend           the editable file (scene hac_set, every v1 asset rebuilt)
    art/export/<OUT_SET>/obj/cozy_cottage.obj/.mtl, corner_bakery.obj/.mtl, and .fbx beside them, mullions.txt
Then run `python art/blender/hac_set_v1_fk4_post.py` (meshes, manifest, assertions).

Headless:
    "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
        --python art\\blender\\hac_set_v1_fk4_mullions.py -- [--round 2] [--width 0.18] [--set classic_fix_m15]
"""
import bpy, bmesh, importlib.util, math, os, sys
from mathutils import Vector

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
BLEND_DIR = os.path.join(ROOT, "art", "blender")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


MULLION_W = float(arg("--width", "0.18"))
ROUND = int(arg("--round", "2"))
OUT_SET = arg("--set", "classic_fix_m15")
BLEND_NAME = arg("--blend", "hac_set_v1_fk4_mullions.blend")
OUT_DIR = os.path.join(ROOT, "art", "export", OUT_SET, "obj")
BUILDINGS = ["cozy_cottage", "corner_bakery"]
# round 2 depths (outward of the wall face)
FRAME_BACK, FRAME_FRONT, FLOOR = -0.06, 0.10, 0.06
LIT_BACK, LIT_FRONT, LIT_GROW = 0.08, 0.13, 0.04

assert OUT_SET not in ("", "rbxmesh", "rbxmesh_split") and not OUT_SET.startswith(".."), OUT_SET
_spec = importlib.util.spec_from_file_location("hac_set_v1", os.path.join(BLEND_DIR, "hac_set_v1.py"))
v1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1)  # import only: __name__ != "__main__", nothing is built or written

MULLIONS = []  # (asset, centre, size, side) of every bar this file changed, for the post-check
WINDOWS = []   # (asset, side, dist, u, v, outer half-width, outer half-height) of every window this file rebuilt


def tray(b, at, outer, inner, frame="trim_white", floor="window_dark"):
    """One closed shell: a prism of the `outer` (u, v) outline from FRAME_BACK to FRAME_FRONT with a pocket of the
    `inner` outline down to FLOOR. at(u, w, v) maps facade coordinates to the asset. Pocket floor = `floor`."""
    bm = b.bm
    n = len(outer)
    ob = [bm.verts.new(at(u, FRAME_BACK, v)) for u, v in outer]
    of = [bm.verts.new(at(u, FRAME_FRONT, v)) for u, v in outer]
    inf = [bm.verts.new(at(u, FRAME_FRONT, v)) for u, v in inner]
    fl = [bm.verts.new(at(u, FLOOR, v)) for u, v in inner]
    fm, flm = b.mi(frame), b.mi(floor)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((bm.faces.new((of[i], of[j], inf[j], inf[i])), fm))   # frame face (annulus)
        faces.append((bm.faces.new((ob[i], ob[j], of[j], of[i])), fm))     # outer side
        faces.append((bm.faces.new((inf[i], inf[j], fl[j], fl[i])), fm))   # pocket wall (frame colour)
    faces.append((bm.faces.new(list(reversed(ob))), fm))                  # back (inside the wall)
    faces.append((bm.faces.new(fl), flm))                                 # pocket floor = the pane
    for f, m in faces:
        f.material_index = m
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=[f for f, _ in faces])


def window(b, side, dist, u, v, w=0.9, h=0.9, lit=None, frame="trim_white", mullions=True):
    """v1.window with MULLION_W-wide bars (v1: 0.09) and, from round 2, the pane recessed in a frame tray."""
    R, at = v1.facade(side, dist)
    if ROUND >= 2:
        ow, oh = (w + 0.3) / 2, (h + 0.3) / 2
        tray(b, at, [(u - ow, v - oh), (u + ow, v - oh), (u + ow, v + oh), (u - ow, v + oh)],
             [(u - w / 2, v - h / 2), (u + w / 2, v - h / 2), (u + w / 2, v + h / 2), (u - w / 2, v + h / 2)], frame)
        WINDOWS.append((b.name, side, dist, u, v, ow, oh))
    else:
        b.box(at(u, 0.02, v), (w + 0.3, 0.16, h + 0.3), frame, 0, R)
        b.box(at(u, 0.09, v), (w, 0.10, h), "window_dark", 0, R)
    if mullions:
        # round 2: the horizontal bar 0.04 deep (v1 / round 1: 0.07), so its front (0.22) and back (0.18) faces stay
        # 0.02 from the vertical bar's (0.24 / 0.16) where they cross; v1's 0.005 gaps break the 0.02 rule
        hd = 0.04 if ROUND >= 2 else 0.07
        for c, s in ((at(u, 0.20, v), (MULLION_W, 0.08, h)), (at(u, 0.20, v), (w, hd, MULLION_W))):
            b.box(c, s, frame, 0, R)
            MULLIONS.append((b.name, tuple(c), s, side))
    if lit is not None:
        if ROUND >= 2:
            lit.box(at(u, (LIT_BACK + LIT_FRONT) / 2, v), (w + LIT_GROW, LIT_FRONT - LIT_BACK, h + LIT_GROW), "window_lit", 0, R)
        else:
            lit.box(at(u, 0.17, v), (w - 0.04, 0.05, h - 0.04), "window_lit", 0, R)


v1.window = window  # build_cottage / build_bakery look the name up in v1's globals

_orig_box, _orig_cyl = v1.Builder.box, v1.Builder.cyl
WY = 2.5  # cozy_cottage front wall (build_cottage: WX, WY = 2.2, 2.5)


def _box(self, c, size, mat, bevel=0.0, R=None, smooth=False):
    # the cottage's round attic window bar, built inline in build_cottage: base.box((0, WY + 0.17, 4.3), (0.08, 0.08, 0.72), "trim_white", 0)
    if self.name == "cozy_cottage" and mat == "trim_white" and tuple(size) == (0.08, 0.08, 0.72) \
            and tuple(round(x, 4) for x in c) == (0.0, 2.67, 4.3):
        size = (MULLION_W, 0.08, 0.72)
        MULLIONS.append((self.name, tuple(c), size, "attic"))
    return _orig_box(self, c, size, mat, bevel, R, smooth)


def _octagon(r):
    """The (u, v) outline v1's cyl(sides=8, R=rot_xyz(x=-90)) gives the attic window, read from a real cone."""
    bm = bmesh.new()
    M = v1.trs((0, 0, 0), v1.rot_xyz(x=-90), (1, 1, 1))
    vs = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=r, radius2=r, depth=0.0, matrix=M)["verts"]
    pts = sorted({(round(x.co.x, 6), round(x.co.z, 6)) for x in vs}, key=lambda p: math.atan2(p[1], p[0]))
    bm.free()
    assert len(pts) == 8, pts
    return pts


def _cyl(self, base, r, h, mat, sides=8, r2=None, R=None, bevel=0.0, smooth=False, scale=(1, 1, 1)):
    key = (self.name, mat, round(r, 4), round(h, 4), tuple(round(x, 4) for x in base))
    if ROUND >= 2 and key == ("cozy_cottage", "trim_white", 0.5, 0.16, (0.0, 2.44, 4.3)):  # attic frame
        _, at = v1.facade("front", WY)
        tray(self, at, [(0 + x, 4.3 + z) for x, z in _octagon(0.5)], [(0 + x, 4.3 + z) for x, z in _octagon(0.36)])
        WINDOWS.append((self.name, "attic", WY, 0.0, 4.3, 0.5, 0.5))
        return []
    if ROUND >= 2 and key == ("cozy_cottage", "window_dark", 0.36, 0.1, (0.0, 2.54, 4.3)):  # attic glass -> tray floor
        return []
    if ROUND >= 2 and key == ("cozy_cottage_stage1_lights", "window_lit", 0.33, 0.05, (0.0, 2.64, 4.3)):  # attic lit disc
        return _orig_cyl(self, (0, WY + LIT_BACK, 4.3), 0.38, 0.04, mat, sides, r2, R, bevel, smooth, scale)
    return _orig_cyl(self, base, r, h, mat, sides, r2, R, bevel, smooth, scale)


v1.Builder.box = _box
v1.Builder.cyl = _cyl

FBX_KW = dict(use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True,
              mesh_smooth_type="FACE", use_triangles=True, colors_type="SRGB",
              apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", global_scale=1.0,
              axis_forward="-Z", axis_up="Y", bake_space_transform=False,
              add_leaf_bones=False, bake_anim=False, path_mode="AUTO", use_custom_props=False)
OBJ_KW = dict(export_selected_objects=True, export_animation=False, apply_modifiers=True,
              export_uv=True, export_normals=True, export_colors=False, export_materials=True,
              export_triangulated_mesh=True, export_object_groups=False, export_material_groups=False,
              export_vertex_groups=False, export_smooth_groups=False,
              forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0, path_mode="AUTO")  # = hac_export_v1.py


def main():
    out, _ = v1.build()
    assert len([m for m in MULLIONS if m[0] == "cozy_cottage"]) == 7  # 3 windows x 2 bars + attic bar
    assert len([m for m in MULLIONS if m[0] == "corner_bakery"]) == 10  # 5 windows x 2 bars
    if ROUND >= 2:
        assert len([x for x in WINDOWS if x[0] == "cozy_cottage"]) == 6, WINDOWS  # 5 rectangular + attic
        assert len([x for x in WINDOWS if x[0] == "corner_bakery"]) == 7, WINDOWS
    os.makedirs(OUT_DIR, exist_ok=True)
    blend = os.path.join(BLEND_DIR, BLEND_NAME)
    assert os.path.abspath(blend) != os.path.abspath(v1.BLEND_PATH)
    sc = bpy.data.scenes["hac_set"]
    sc.frame_set(1)
    for a in BUILDINGS:
        objs = sorted(bpy.data.collections[a].objects, key=lambda o: o.name)
        for o in objs:
            assert tuple(o.location) == (0, 0, 0) and tuple(o.rotation_euler) == (0, 0, 0) and tuple(o.scale) == (1, 1, 1), o.name
            st = v1.obj_stats(o)
            assert st["boundary_edges"] == 0 and st["signed_volume"] > 0, (o.name, st)
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        base = os.path.join(OUT_DIR, a)
        bpy.ops.export_scene.fbx(filepath=base + ".fbx", **FBX_KW)
        bpy.ops.wm.obj_export(filepath=base + ".obj", **OBJ_KW)
        print("FK4 wrote", base + ".obj / .mtl / .fbx", {o.name: v1.obj_stats(o)["tris"] for o in objs})
    with open(os.path.join(OUT_DIR, "mullions.txt"), "w") as fh:
        fh.write(f"MULLION_W {MULLION_W} round {ROUND}\n")
        for m in MULLIONS:
            fh.write(f"{m[0]} {m[3]} centre {tuple(round(x, 4) for x in m[1])} size {m[2]}\n")
    with open(os.path.join(OUT_DIR, "windows.txt"), "w") as fh:
        for x in WINDOWS:
            fh.write(" ".join(str(round(y, 4) if isinstance(y, float) else y) for y in x) + "\n")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("FK4 saved", blend, "bars", len(MULLIONS), "windows", len(WINDOWS), "round", ROUND)


main()
