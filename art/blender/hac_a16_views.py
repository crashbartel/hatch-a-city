"""A16 (M10) review renders: one candidate between two neighbours of the same set, seen like the game.

Read-only on the generators: imports hac_<set>_v1 as a module (its main() does not run), calls its build, renders.
One Blender process per set (each generator re-points the shared kit's palette at import time).

  blender --background --factory-startup --python art/blender/hac_a16_views.py -- <set> <tag> <cand:left:right> [...]

Writes evidence/2026-11-16/m10/A16_<tag>_<cand>.png: three views stitched left to right. Each is rendered at 1920 x 1080
with FOV 70 (vertical, like the Roblox camera) and the centre 960 x 540 is kept (what a 1080p screen shows, cropped):
  1. three-quarter front, 25 studs from the candidate's mid-height, 20 degrees down (third-person walk-by)
  2. Build view: 56 degrees down from the entrance side, 40 studs, slight yaw (docs: Placement.buildViewTarget)
  3. three-quarter back, 25 studs, 20 degrees down
Candidate in the centre cell, neighbours on the 8-stud cells either side. Blender front = +Y (the porch side).
"""
import os, sys, math, importlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(PROJ, "evidence", "2026-11-16", "m10")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy                      # noqa: E402
import numpy as np              # noqa: E402
from mathutils import Vector    # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
SET, TAG, TRIPLES = argv[0], argv[1], [a.split(":") for a in argv[2:]]
mod = importlib.import_module("hac_%s_v1" % SET)
K = mod.K

if SET.startswith("suburban"):
    sc0, info = K.build_buildings(mod.SCENE, mod.BUILDINGS, mod.BUILD_FN)
else:
    sc0, info = mod.build()
specs = getattr(mod, "BUILDINGS", None) or mod.active_specs()
st, _ = K.building_stats(info, [b for b in specs if b[0] in info], tag=SET, verbose=False)

VIEWS = [("front", 25.0, 20.0, -35.0, 0.45), ("build", 40.0, 56.0, -20.0, 0.2), ("back", 25.0, 20.0, 145.0, 0.45)]


def camera(sc, target, dist, elev, az):
    cam = bpy.data.cameras.new("a16cam")
    cam.sensor_fit = "VERTICAL"
    cam.angle_y = math.radians(70)
    cam.clip_end = 1000
    co = bpy.data.objects.new("a16cam", cam)
    e, a = math.radians(elev), math.radians(az)
    t = Vector(target)
    co.location = t + Vector((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))
    co.rotation_euler = (t - co.location).normalized().to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


def stitch(paths, dst):
    arrs = []
    for p in paths:
        img = bpy.data.images.load(p, check_existing=False)
        a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        arrs.append(a.reshape(img.size[1], img.size[0], 4)[270:810, 480:1440])   # centre crop, 1080p pixel scale
        bpy.data.images.remove(img)
        os.remove(p)
    full = np.concatenate(arrs, axis=1)
    out = bpy.data.images.new("a16stitch", full.shape[1], full.shape[0], alpha=False)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)


os.makedirs(OUT, exist_ok=True)
for cand, left, right in TRIPLES:
    h = st[cand]["height"]
    parts = []
    for vname, dist, elev, az, hf in VIEWS:
        sc = K.new_render_scene("a16_" + vname, (1920, 1080))
        for bid, x in ((left, 8.0), (cand, 0.0), (right, -8.0)):   # camera at +Y: +X is screen left
            K.tile(sc, x, 0, 0)
            K.place_copy(sc, bid, x, 0, 0)
        camera(sc, (0, 0, h * hf), dist, elev, az)
        p = os.path.join(OUT, "_a16_tmp_%s_%s.png" % (cand, vname))
        K.do_render(sc, p)
        for ob in list(sc.collection.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(sc)
        parts.append(p)
    dst = os.path.join(OUT, "A16_%s_%s.png" % (TAG, cand))
    stitch(parts, dst)
    print("[a16] wrote", dst, "tris", st[cand]["tris"], "height", h, "objects", st[cand]["objects"])
