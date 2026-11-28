"""Blender side of art/blender/hac_santa_v2.py (exec'd into that module's namespace inside Blender; not run on its own).
Builds the GiftEgg, imports Santa's v1 meshes and the two reindeer READ-ONLY (from their exported OBJs), authors every
clip as Blender actions, reads them back, verifies the game's pose formula against Blender, records the matrices for
--check, renders the review images."""

C_BL2RBX = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # rbx = (x, z, -y)
C_RBX2BL = C_BL2RBX.inverted()
rot_xyz = K.rot_xyz


def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_rot(r):  # degrees (CFrame.Angles order) -> radians, Blender euler mode YZX
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def flat_hex(name, hx, rough=0.75):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    rgb = K.hex_rgb(hx.lstrip("#"))
    bs.inputs["Base Color"].default_value = (lin(rgb[0]), lin(rgb[1]), lin(rgb[2]), 1.0)
    bs.inputs["Roughness"].default_value = rough
    nt.links.new(bs.outputs[0], out.inputs["Surface"])
    return m


def import_obj(path, prefix, palette, coll):
    """an exported OBJ (Roblox axes) back into Blender axes, one flat material per palette colour (read-only)"""
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
    new = [o for o in bpy.data.objects if o not in before]
    fix = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    hexes = {c["name"]: c["hex"] for c in palette}
    out = {}
    for ob in new:
        ob.data.transform(fix @ ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        coll.objects.link(ob)
        for slot in ob.material_slots:
            nm = slot.material.name.split(".")[0] if slot.material else None
            if nm in hexes:
                slot.material = flat_hex(prefix + nm, hexes[nm])
        for p in ob.data.polygons:
            p.use_smooth = False
        out[ob.name] = ob
    return out


def set_pivot(ob, piv_rbx):
    piv = Vector(rbx_to_bl_pos(piv_rbx))
    ob.data.transform(Matrix.Translation(-piv))
    ob.location = piv
    ob.rotation_mode = "YZX"


# -------------------------------------------------------------- the new piece
def taper(vs, C):
    """egg shape: the upper half narrows toward the top (applied to the shell and the ribbon bands alike)"""
    for v in vs:
        dz = v.co.z - C.z
        if dz > 0:
            f = 1.0 - 0.17 * min(1.0, dz / EGG_RY)
            v.co.x = C.x + (v.co.x - C.x) * f
            v.co.y = C.y + (v.co.y - C.y) * f


def build_egg(b):
    C = Vector(rbx_to_bl_pos(EGG_C))
    vs = list(b.sphere(C, EGG_RX, "s2_shell", u=8, vseg=6, scale_=(1, 1, EGG_RY / EGG_RX), under="s2_shell_shade"))
    h, out = 0.09, 0.035
    vs += b.cyl(C - Vector((0, h / 2, 0)), 1.0, h, "s2_ribbon", sides=12, R=rot_xyz(x=-90),
                scale_=(EGG_RX + out, EGG_RY + out, 1))
    vs += b.cyl(C - Vector((h / 2, 0, 0)), 1.0, h, "s2_ribbon", sides=12, R=rot_xyz(y=90),
                scale_=(EGG_RY + out, EGG_RX + out, 1))
    taper(vs, C)
    top = C.z + EGG_RY + out
    for s in (-1, 1):   # bow loops, tilted outward
        b.ico((C.x + s * 0.11, C.y, top + 0.03), 0.095, "s2_ribbon", sub=1, scale_=(1.45, 0.55, 0.95),
              R=rot_xyz(y=-s * 32))
    b.box((C.x, C.y, top + 0.01), (0.1, 0.1, 0.09), "s2_gold")


# -------------------------------------------------------------- scene
COLLS = {}
ROOTS = {}
OBS = {}       # OBS[char][piece] = object


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.write_palette(K.PALETTE_PATH)
    mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
    sc = bpy.context.scene
    sc.name = "hac_santa_v2"
    sc.render.fps = FPS
    for name in ("santa", "reindeer_a", "reindeer_b", "santa_ref", "unused"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        COLLS[name] = c
    v1 = json.load(open(V1_MANIFEST, encoding="utf-8"))
    co = json.load(open(CO_MANIFEST, encoding="utf-8"))
    # Santa v1 (read-only OBJ), pivots on the joints
    got = import_obj(V1_OBJ, "v1_", v1["palette"], COLLS["santa"])
    OBS["santa"] = {}
    for oname, ob in got.items():
        p = oname.replace("santa_", "", 1)
        if p in ("Stall", "Eggs"):           # dropped by the game (src/client/Santa.luau): not shown, not keyed
            COLLS["santa"].objects.unlink(ob)
            COLLS["unused"].objects.link(ob)
            continue
        set_pivot(ob, V1_PIVOTS[p][0])
        OBS["santa"][p] = ob
    b = K.Builder("santa_v2_GiftEgg", rbx_to_bl_pos(EGG_C))
    build_egg(b)
    egg = b.finish(COLLS["santa"], mats)
    egg.rotation_mode = "YZX"
    OBS["santa"]["GiftEgg"] = egg
    assert set(OBS["santa"]) == set(SANTA_ORDER), set(OBS["santa"])
    # a second, static v1 Santa for the line-up
    ref = import_obj(V1_OBJ, "v1_", v1["palette"], COLLS["santa_ref"])
    for oname, ob in ref.items():
        if oname.split(".")[0].endswith(("Stall", "Eggs")):
            bpy.data.objects.remove(ob, do_unlink=True)
    # reindeer (read-only OBJ)
    for ch, obj in DEER_OBJ.items():
        got = import_obj(os.path.join(CO_EXPORT, "obj", obj + ".obj"), "co_", co["palette"], COLLS[ch])
        pcs = char_pieces(ch)
        OBS[ch] = {}
        for oname, ob in got.items():
            if "_anim_" in oname:
                p = oname.split("_anim_")[1]
                set_pivot(ob, pcs[p][0])
                OBS[ch][p] = ob
            else:
                OBS[ch]["_static_" + oname] = ob
        assert set(p for p in OBS[ch] if not p.startswith("_")) == set(DEER_ORDER), list(OBS[ch])
    # roots + hierarchy
    for ch in CHARS:
        root = bpy.data.objects.new("root_" + ch, None)
        COLLS[ch].objects.link(root)
        ROOTS[ch] = root
        pcs = char_pieces(ch)
        for p, ob in OBS[ch].items():
            if p.startswith("_static_"):
                ob.parent = root
                continue
            ob["hac_piece"] = p
            par = pcs[p][1]
            if par:
                ob.parent = OBS[ch][par]
                ob.matrix_parent_inverse = Matrix.Translation(Vector(rbx_to_bl_pos(pcs[par][0]))).inverted()
            else:
                ob.parent = root
    return sc


def stats():
    egg = OBS["santa"]["GiftEgg"]
    t = sum(len(f.vertices) - 2 for f in egg.data.polygons)
    print("[santa_v2] GiftEgg %d / %d tris" % (t, BUDGET))
    return t


def export(sc):
    os.makedirs(os.path.dirname(OBJ), exist_ok=True)
    os.makedirs(os.path.dirname(FBX), exist_ok=True)
    vl = sc.view_layers[0]
    for ob in sc.objects:
        ob.select_set(False, view_layer=vl)
    egg = OBS["santa"]["GiftEgg"]
    egg.select_set(True, view_layer=vl)
    vl.objects.active = egg
    bpy.ops.wm.obj_export(filepath=OBJ, export_selected_objects=True, export_animation=False, apply_modifiers=True,
                          export_uv=True, export_normals=True, export_colors=False, export_materials=True,
                          export_triangulated_mesh=True, export_object_groups=False, export_material_groups=False,
                          export_vertex_groups=False, export_smooth_groups=False, forward_axis="NEGATIVE_Z",
                          up_axis="Y", global_scale=1.0, path_mode="STRIP")
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"MESH"}, axis_forward="-Z",
                             axis_up="Y", global_scale=1.0, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE", mesh_smooth_type="FACE", bake_anim=False,
                             path_mode="STRIP", add_leaf_bones=False)
    egg.select_set(False, view_layer=vl)
    return {"blender": bpy.app.version_string}


# -------------------------------------------------------------- clips: author, read back, verify
EASE_TO_BL = {
    "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
    "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
    "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
    "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
}
BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}


def channelbag_fcurves(action):
    try:
        from bpy_extras import anim_utils
        if len(action.slots) > 0:
            cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
            if cb is not None:
                return list(cb.fcurves)
    except Exception:
        pass
    return list(getattr(action, "fcurves", []))


def author():
    for ch in CHARS:
        pcs = char_pieces(ch)
        for clip, fn in CLIPS[ch].items():
            d, loop, tracks = fn()
            for p in char_order(ch):
                ob = OBS[ch][p]
                keys = tracks[p]
                assert keys[0]["t"] == 0 and abs(keys[-1]["t"] - d) < 1e-9, (ch, clip, p)
                act = bpy.data.actions.new("%s.%s.%s" % (ch, clip, p))
                act.use_fake_user = True
                act["hac_duration"] = d
                act["hac_loop"] = loop
                if ob.animation_data is None:
                    ob.animation_data_create()
                ob.animation_data.action = act
                piv = Vector(rbx_to_bl_pos(pcs[p][0]))
                for k in keys:
                    f = k["t"] * FPS
                    assert abs(f - round(f)) < 1e-6, (ch, clip, p, k["t"])
                    ob.location = piv + Vector(rbx_to_bl_pos(k["pos"]))
                    ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
                    s = k["scale"]
                    ob.scale = (s[0], s[2], s[1])
                    for path in ("location", "rotation_euler", "scale"):
                        ob.keyframe_insert(data_path=path, frame=round(f))
                for fc in channelbag_fcurves(act):
                    assert len(fc.keyframe_points) == len(keys), (act.name, fc.data_path)
                    for kp, k in zip(fc.keyframe_points, keys):
                        kp.interpolation, kp.easing = EASE_TO_BL[k["ease"]]
                        if kp.interpolation == "BACK":
                            kp.back = 1.70158
                    fc.update()
    for ch in CHARS:
        assign(ch, next(iter(CLIPS[ch])))


def assign(ch, clip):
    for p in char_order(ch):
        ob = OBS[ch][p]
        act = bpy.data.actions["%s.%s.%s" % (ch, clip, p)]
        ob.animation_data.action = act
        try:
            ob.animation_data.action_slot = act.slots[0]
        except Exception:
            pass


def read_back():
    out = {
        "version": 1, "format": MOTION_FORMAT,
        "source": "art/blender/hac_santa_v2.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
        "axes": "Roblox: +X right, +Y up, -Z front. santa: model space of santa_v1 (+ the santa_v2 GiftEgg); "
                "reindeer_a / reindeer_b: object space of santa_corner_v1 sc_reindeer_a / sc_reindeer_b",
        "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-(scale * pivot)); "
                "SpecialMesh.Scale = scale (scaled pieces only); world[piece] = (world[parent] or modelCFrame) * local",
        "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
        "scale": "about the pivot; 1 everywhere except the scaled piece GiftEgg (0 = hidden)",
        "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
        "characters": {},
    }
    for ch in CHARS:
        pcs = char_pieces(ch)
        c = {"order": char_order(ch),
             "pieces": {p: dict({"pivot": [round(v, 4) + 0.0 for v in pcs[p][0]], "parent": pcs[p][1]},
                                **({"scaled": True} if (ch == "santa" and p in SCALED) else {}))
                        for p in char_order(ch)},
             "clips": {}}
        for clip in CLIPS[ch]:
            tracks, d, loop = {}, None, None
            for p in char_order(ch):
                act = bpy.data.actions["%s.%s.%s" % (ch, clip, p)]
                d, loop = float(act["hac_duration"]), bool(act["hac_loop"])
                fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                loc = [fcs[("location", i)] for i in range(3)]
                rot = [fcs[("rotation_euler", i)] for i in range(3)]
                scl = [fcs[("scale", i)] for i in range(3)]
                piv = [round(v, 4) for v in pcs[p][0]]
                keys = []
                for j in range(len(loc[0].keyframe_points)):
                    kp = loc[0].keyframe_points[j]
                    frame = kp.co[0]
                    ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                    for fc in loc + rot + scl:
                        k2 = fc.keyframe_points[j]
                        assert abs(k2.co[0] - frame) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                    pos = bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])
                    sb = [fc.keyframe_points[j].co[1] for fc in scl]
                    keys.append({
                        "t": round(frame / FPS, 4),
                        "pos": [round(pos[i] - piv[i], 4) + 0.0 for i in range(3)],
                        "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                        "scale": [round(v, 4) + 0.0 for v in (sb[0], sb[2], sb[1])],
                        "ease": ease,
                    })
                for k in keys:
                    for f in ("pos", "rotDeg", "scale"):
                        k[f] = [int(v) if v == int(v) else v for v in k[f]]
                tracks[p] = keys
            c["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks}
        out["characters"][ch] = c
    check_motion(out)
    return out


def bl_vertex_map_rbx(ch, p, piv_rbx):
    ob = OBS[ch][p]
    B = ROOTS[ch].matrix_world.inverted() @ ob.matrix_world @ Matrix.Translation(-Vector(rbx_to_bl_pos(piv_rbx)))
    return C_BL2RBX @ B @ C_RBX2BL


def verify(sc, motion):
    """the game's pose formula on the exported keys == Blender's evaluated matrices, every frame of every clip;
    records Blender's matrices (Roblox axes, vertex maps, 3 x 4) for the plain-Python --check"""
    worst, rec = 0.0, {}
    for ch in CHARS:
        c = motion["characters"][ch]
        pcs = {p: (c["pieces"][p]["pivot"], c["pieces"][p]["parent"]) for p in c["order"]}
        rec[ch] = {}
        for clip, data in c["clips"].items():
            assign(ch, clip)
            n = int(round(data["duration"] * FPS))
            frames = []
            for f in range(n + 1):
                sc.frame_set(f)
                world = pose(ch, data["tracks"], f / FPS, pcs)
                row = {}
                for p in c["order"]:
                    Mb = bl_vertex_map_rbx(ch, p, pcs[p][0])
                    g = world[p]
                    worst = max(worst, max(abs(g[i][j] - Mb[i][j]) for i in range(3) for j in range(4)))
                    row[p] = [round(Mb[i][j], 6) + 0.0 for i in range(3) for j in range(4)]
                frames.append(row)
            rec[ch][clip] = frames
            if data["loop"]:
                gap = max(abs(a - b) for p in c["order"] for a, b in zip(frames[0][p], frames[-1][p]))
                assert gap < 1e-5, (ch, clip, "loop does not close", gap)
    assert worst < 2e-3, ("export does not match Blender evaluation", worst)
    print("[santa_v2] motion: game pose formula matches Blender on every frame (worst %.6f)" % worst)
    sc.frame_set(0)
    return worst, rec


# -------------------------------------------------------------- posing for renders (the game formula, exported keys)
MOTION = {}


def detach():
    """renders pose the pieces from the exported keys with the game's formula: no actions, no parents"""
    for ch in CHARS:
        for p, ob in OBS[ch].items():
            mw = ob.matrix_world.copy()
            if ob.animation_data:
                ob.animation_data.action = None
            ob.parent = None
            ob.matrix_world = mw


def place(ch, clip, t, root=Matrix.Identity(4)):
    c = MOTION["characters"][ch]
    pcs = {p: (c["pieces"][p]["pivot"], c["pieces"][p]["parent"]) for p in c["order"]}
    world = pose(ch, c["clips"][clip]["tracks"], t, pcs) if clip else pose(ch, {}, 0.0, pcs)
    for p in c["order"]:
        g = Matrix(world[p])
        Bb = C_RBX2BL @ g @ C_BL2RBX
        OBS[ch][p].matrix_world = root @ Bb @ Matrix.Translation(Vector(rbx_to_bl_pos(pcs[p][0])))
    for p, ob in OBS[ch].items():
        if p.startswith("_static_"):
            ob.matrix_world = root.copy()
    bpy.context.view_layer.update()


def place_ref(root):
    for ob in COLLS["santa_ref"].objects:
        ob.matrix_world = root.copy()


# -------------------------------------------------------------- renders
def render_scene(name, res, colls, floor=(0.86, 0.9, 0.94)):
    sc = K.new_render_scene(name, res)
    fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))
    fl.data.materials[0] = K.flat_material("va3_floor_%d" % int(floor[0] * 100), floor)
    for c in colls:
        sc.collection.children.link(COLLS[c])
    sc.render.fps = FPS
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    return sc


def cam_text(sc, co, text, half_w, half_h, size):
    cu = bpy.data.curves.new("cap", "FONT")
    cu.body = text
    cu.size = size
    cu.align_x, cu.align_y = "LEFT", "BOTTOM"
    ob = bpy.data.objects.new("cap", cu)
    ob.data.materials.append(K.flat_material("va3_caption", (0.08, 0.1, 0.16), emit=True))
    ob.visible_shadow = False
    ob.parent = co
    ob.location = (-half_w + 0.12, -half_h + 0.1, -3.0)
    sc.collection.objects.link(ob)


def ortho_tile(path, colls, target, scale, az, elev, res, caption, hide=()):
    sc = render_scene("va3_tile", res, colls)
    co = K.persp_camera(sc, target, 40.0, elev, az)
    co.data.type = "ORTHO"
    co.data.ortho_scale = scale
    w_, h_ = res
    hw, hh = (scale / 2, scale * h_ / w_ / 2) if w_ >= h_ else (scale * w_ / h_ / 2, scale / 2)
    cam_text(sc, co, caption, hw, hh, scale * 0.045)
    hidden = []
    for ob in hide:
        if not ob.hide_render:
            ob.hide_render = True
            hidden.append(ob)
    K.do_render(sc, path)
    for ob in hidden:
        ob.hide_render = False
    bpy.data.scenes.remove(sc)
    return path


def load_px(p, remove=True):
    import numpy as np
    img = bpy.data.images.load(p, check_existing=False)
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(img.size[1], img.size[0], 4)
    bpy.data.images.remove(img)
    if remove:
        os.remove(p)
    return a


def grid(rows, path):
    """rows of equally tall tiles (top row first, numpy arrays, bottom-up pixel rows) -> one PNG"""
    import numpy as np
    arr_rows, width = [], 0
    for tiles in rows:
        row = np.concatenate(tiles, axis=1)
        width = max(width, row.shape[1])
        arr_rows.append(row)
    padded = [r if r.shape[1] == width else
              np.concatenate([r, np.ones((r.shape[0], width - r.shape[1], 4), dtype=np.float32)], axis=1)
              for r in arr_rows]
    full = np.concatenate(list(reversed(padded)), axis=0)
    out = bpy.data.images.new("va3_grid", full.shape[1], full.shape[0], alpha=False)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    print("[santa_v2] wrote", path, full.shape[1], "x", full.shape[0])
    return path


SANTA_T = Vector((2.1, 0.9, 2.75))     # Blender: Santa + sack framing target
TILE = (370, 440)


def strip(name, ch, clip, times, target, scale, az, elev=8.0, per_row=4):
    tiles = []
    for i, t in enumerate(times):
        place(ch, clip, t)
        p = os.path.join(EVID, "_tile_%s_%d.png" % (name, i))
        ortho_tile(p, [ch], target, scale, az, elev, TILE, "%s %s %.2fs" % (ch, clip, t))
        tiles.append(load_px(p))
    place(ch, None, 0)
    rows = [tiles[i:i + per_row] for i in range(0, len(tiles), per_row)]
    return grid(rows, os.path.join(EVID, "VA3_strip_%s.png" % name))


STRIPS = {
    "santa_idle_laugh": ("santa", "idle", [0.0, 1.2, 2.4, 2.55, 2.68, 2.8, 3.05, 4.0], 12.0),
    "santa_greet": ("santa", "greet", [0.0, 0.12, 0.22, 0.3, 0.38, 0.54, 0.86, 1.2], 10.0),
    "santa_thanks_gift": ("santa", "thanks", [0.0, T_REACH, T_DIP + 0.04, 0.96, 1.1, T_HOLD + 0.2, T_POP, T_APEX],
                          30.0),
    "santa_thanks_gift_front": ("santa", "thanks", [0.0, T_REACH, 0.96, 1.1, T_HOLD + 0.2, T_GIVE, T_POP, T_APEX],
                                0.0),
    "santa_thanks_gift_closeup": ("santa", "thanks", [0.5, T_APPEAR, 0.68, 0.84, 0.96, 1.04, 1.12, 1.3], -35.0),
    "santa_shrug": ("santa", "shrug", [0.0, 0.1, 0.25, 0.55, 0.85, 1.0, 1.2, 1.4], 10.0),
}
DEER_TIMES = {"reindeer_a": [0.0, 0.2, 0.32, 0.54, 0.76, 0.98, 1.25, 1.6],
              "reindeer_b": [0.0, 0.2, 0.4, 0.55, 0.68, 0.94, 1.2, 1.5]}


def turnaround():
    tiles = []
    place("santa", None, 0)
    for az, lab in ((0, "front"), (40, "three-quarter"), (90, "side (his right)"), (180, "back")):
        p = os.path.join(EVID, "_tile_turn_%d.png" % az)
        ortho_tile(p, ["santa"], SANTA_T, 8.6, az, 6.0, (370, 440), "rest, %s" % lab)
        tiles.append(load_px(p))
    p = os.path.join(EVID, "_tile_turn_xray.png")
    ortho_tile(p, ["santa"], Vector((1.0, 1.75, 0.75)), 2.6, -30.0, 18.0, (370, 440),
               "rest, Sack hidden: egg inside", hide=[OBS["santa"]["Sack"]])
    tiles.append(load_px(p))
    place("santa", "thanks", T_HOLD + 0.2)
    eg = OBS["santa"]["GiftEgg"].matrix_world.translation
    p = os.path.join(EVID, "_tile_turn_egg.png")
    ortho_tile(p, ["santa"], eg + Vector((0, 0, -0.3)), 3.8, -15.0, 10.0, (370, 440), "GiftEgg held (thanks %.1fs)"
               % (T_HOLD + 0.2))
    tiles.append(load_px(p))
    p = os.path.join(EVID, "_tile_turn_egg2.png")
    ortho_tile(p, ["santa"], eg + Vector((0, 0, -0.3)), 3.8, 60.0, 30.0, (370, 440), "GiftEgg held, from the side")
    tiles.append(load_px(p))
    place("santa", None, 0)
    p = os.path.join(EVID, "_tile_turn_sack.png")
    ortho_tile(p, ["santa"], Vector((1.0, 1.75, 0.8)), 2.6, -30.0, 18.0, (370, 440), "rest, sack as seen")
    tiles.append(load_px(p))
    return grid([tiles[:4], tiles[4:]], os.path.join(EVID, "VA3_turnaround_rest_and_egg.png"))


def lineup():
    tiles = []
    hide_v2 = [ob for ob in COLLS["santa"].objects]
    place("santa", None, 0)
    p = os.path.join(EVID, "_tile_line_v1.png")
    ortho_tile(p, ["santa_ref"], SANTA_T, 7.2, 25.0, 6.0, (300, 500), "v1 (santa_v1)")
    tiles.append(load_px(p))
    for clip, t, lab in ((None, 0, "v2 rest"), ("thanks", T_HOLD + 0.2, "v2 gift hold"),
                         ("shrug", 0.25, "v2 shrug"), ("greet", 0.22, "v2 greet")):
        place("santa", clip, t)
        p = os.path.join(EVID, "_tile_line_%s.png" % (clip or "rest"))
        ortho_tile(p, ["santa"], SANTA_T, 7.2, 25.0, 6.0, (300, 500), lab)
        tiles.append(load_px(p))
    place("santa", None, 0)
    return grid([tiles], os.path.join(EVID, "VA3_lineup_v1_v2.png"))


def corner_roots(f=1.2):
    """the game's corner (src/client/Santa.luau): Santa's model at corner (-2.45, 0, 0.55), reindeer A (5.6, 4.75) and
    B (5.2, 2.3) yaw -90; everything x1.2 (T.SCALE). Corner-local Roblox (x, z) -> Blender (x, -z)."""
    S = Matrix.Diagonal((f, f, f, 1))
    def at(x, z, yaw):
        return S @ Matrix.Translation((x, -z, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    return {"santa": at(-2.45, 0.55, 0), "reindeer_a": at(5.6, 4.75, -90), "reindeer_b": at(5.2, 2.3, -90)}


def play_distance():
    """camera 40 studs from Santa's chest, vertical FOV 70 (the game's default), 1280 x 720; each pose cropped
    around the corner group at the SAME pixel size"""
    roots = corner_roots()
    poses = [("rest", None, 0, None, 0), ("idle: belly laugh", "idle", 2.55, None, 0),
             ("greet", "greet", 0.22, None, 0), ("thanks: gift presented + nod up", "thanks", T_HOLD + 0.2, "nod", 0.32),
             ("thanks: hop + nod down", "thanks", T_APEX, "nod", 0.54), ("shrug", "shrug", 0.25, None, 0)]
    tiles = []
    res = (1280, 720)
    tgt = roots["santa"] @ Vector((2.45, 0.55, 2.6))
    for i, (lab, clip, t, dclip, dt) in enumerate(poses):
        place("santa", clip, t, roots["santa"])
        for d in ("reindeer_a", "reindeer_b"):
            place(d, dclip, dt, roots[d])
        sc = render_scene("va3_play", res, ["santa", "reindeer_a", "reindeer_b"], floor=(0.85, 0.88, 0.9))
        co = K.persp_camera(sc, tgt + Vector((2.6, 0, 0)), 40.0, 20.0, 12.0)
        co.data.sensor_fit = "VERTICAL"
        co.data.angle_y = math.radians(70)
        cw, ch_ = 480, 300
        cx, cy = res[0] // 2, res[1] // 2       # the camera looks at the group centre
        x0, y0 = max(0, min(res[0] - cw, cx - cw // 2)), max(0, min(res[1] - ch_, cy - ch_ // 2 + 20))
        dz = 3.0
        hh = dz * math.tan(math.radians(35))
        hw = hh * res[0] / res[1]
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = lab
        cu.size = 0.055
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        cap = bpy.data.objects.new("cap", cu)
        cap.data.materials.append(K.flat_material("va3_caption", (0.08, 0.1, 0.16), emit=True))
        cap.visible_shadow = False
        cap.parent = co
        cap.location = ((x0 + 8) / res[0] * 2 * hw - hw, (y0 + 6) / res[1] * 2 * hh - hh, -dz)
        sc.collection.objects.link(cap)
        p = os.path.join(EVID, "_tile_play_%d.png" % i)
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        a = load_px(p)
        tiles.append(a[y0:y0 + ch_, x0:x0 + cw].copy())
        print("[santa_v2] play tile %d: %s" % (i, lab))
    for ch in CHARS:
        place(ch, None, 0)
    return grid([tiles[:3], tiles[3:]], os.path.join(EVID, "VA3_play_distance_40studs_fov70.png")), \
        [p[0] for p in poses]


def renders():
    os.makedirs(EVID, exist_ok=True)
    detach()
    out = [turnaround()]
    out.append(lineup())
    for name, (ch, clip, times, az) in STRIPS.items():
        tgt, scl = {"thanks": (Vector((1.7, 1.0, 2.6)), 7.4)}.get(
            clip, (SANTA_T, 7.4))
        if name.endswith("closeup"):
            tgt, scl = Vector((1.2, 1.6, 1.5)), 3.4
        out.append(strip(name, ch, clip, times, tgt, scl, az))
    for ch in ("reindeer_a", "reindeer_b"):
        out.append(strip("%s_nod" % ch, ch, "nod", DEER_TIMES[ch], Vector((0, 0.6, 2.6)), 7.8, 70.0))
    out += [play_distance()]
    return out


def save_blend(sc):
    if bpy.context.window:
        bpy.context.window.scene = sc
    sc.frame_start, sc.frame_end = 0, int(7.0 * FPS)
    sc.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)


def main(mode):
    sc = build()
    result = {"tris": stats()}
    if mode == "stats":
        return result
    if mode == "all":
        info = export(sc)
        man = convert(info)
        result["manifest_tris"] = man["tris"]
    author()
    motion = read_back()
    MOTION.update(motion)
    worst, rec = verify(sc, motion)
    result["motionWorst"] = worst
    if mode == "all":
        write_text(MOTION_JSON, json.dumps(motion, indent=1) + "\n")
        write_text(MOTION_LUAU, motion_luau(motion))
        with open(MATRICES, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"note": "Blender's evaluated vertex maps (Roblox axes, 3 x 4 row-major) per clip frame; written "
                               "by hac_santa_v2.py all, read by --check", **rec}, fh, separators=(",", ":"))
        save_blend(sc)      # before renders: the .blend keeps actions + hierarchy
        check()
    if mode in ("all", "look"):
        result["renders"] = renders()
    return result
