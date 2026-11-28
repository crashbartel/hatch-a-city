"""Hatch a City - preview renders for the v1 asset set.

Run after hac_set_v1.py in the same Blender session (bridge or headless). Builds a
separate scene "preview" (Eevee, sun + sky ambient) holding linked duplicates (shared mesh data) of the asset
objects, a grass ground, 8-stud grid tiles and a three-quarter top-down camera, and
renders Workbench PNGs to evidence/art_previews. The asset scene is not modified.
"""
import bpy, math, os
from mathutils import Vector

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
PREVIEW_DIR = os.path.join(ROOT, "evidence", "art_previews")
EGG_SEAT_Z = 0.40


def lin(hx):
    hx = hx.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(hx[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def get_scene():
    sc = bpy.data.scenes.get("preview") or bpy.data.scenes.new("preview")
    for ob in list(sc.collection.all_objects):
        bpy.data.objects.remove(ob)
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    w = bpy.data.worlds.get("preview_world") or bpy.data.worlds.new("preview_world")
    sc.world = w
    w.color = lin("#CFE8F5")
    if w.node_tree is None:
        try:
            w.use_nodes = True
        except Exception:
            pass
    if w.node_tree:
        bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            bg.inputs["Color"].default_value = (*lin("#DCEFFA"), 1)
            bg.inputs["Strength"].default_value = 0.9
    sun_d = bpy.data.lights.get("pv_sun") or bpy.data.lights.new("pv_sun", "SUN")
    sun_d.energy = 2.6
    sun_d.angle = math.radians(6)
    sun = bpy.data.objects.new("pv_sun", sun_d)
    # a sun's light travels along its local -Z; point local +Z at the sun (above, front-right)
    sun.rotation_euler = Vector((0.45, 0.4, 0.8)).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    sc.render.film_transparent = False
    sc.frame_set(1)
    return sc


def ground_mat(name, hx):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*lin(hx), 1)
    if m.node_tree is None:
        try:
            m.use_nodes = True
        except Exception:
            pass
    if m.node_tree:
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b:
            b.inputs["Base Color"].default_value = (*lin(hx), 1)
            b.inputs["Roughness"].default_value = 0.9
    return m


def add_box(sc, name, loc, size, mat):
    me = bpy.data.meshes.get(name)
    if me is None:
        import bmesh
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location, ob.scale = loc, size
    sc.collection.objects.link(ob)
    return ob


def place(sc, src_name, offset, rot_z=0.0, z=0.0):
    src = bpy.data.objects[src_name]
    ob = bpy.data.objects.new("pv_" + src_name, src.data)  # shares mesh, no animation
    ob.location = (offset[0], offset[1], z)
    ob.rotation_euler = (0, 0, rot_z)
    sc.collection.objects.link(ob)
    return ob


def ground(sc, cells):
    add_box(sc, "pv_ground", (0, 0, -0.3), (200, 200, 0.4), ground_mat("pv_grass", "#8CC56E"))
    for (x, y) in cells:
        add_box(sc, "pv_tile", (x, y, -0.06), (7.8, 7.8, 0.12), ground_mat("pv_tile", "#B4DE92"))


def camera(sc, target, dist, az=32.0, el=42.0, fov=38.0, res=(1200, 900)):
    cam_d = bpy.data.cameras.get("pv_cam") or bpy.data.cameras.new("pv_cam")
    cam_d.sensor_fit = "VERTICAL"
    cam_d.angle_y = math.radians(fov)
    cam_d.clip_end = 1000
    cam = bpy.data.objects.new("pv_cam", cam_d)
    sc.collection.objects.link(cam)
    t = Vector(target)
    a, e = math.radians(az), math.radians(el)
    cam.location = t + Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))) * dist
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res


def render(sc, name):
    sc.render.filepath = os.path.join(PREVIEW_DIR, name)
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return sc.render.filepath


BUILDINGS = {
    "cozy_cottage": ["cozy_cottage_stage1_lights", "cozy_cottage_stage2_flowers", "cozy_cottage_stage3_resident"],
    "oak_tree": ["oak_tree_stage1_lights", "oak_tree_stage2_flowers", "oak_tree_stage3_resident"],
    "corner_bakery": ["corner_bakery_stage1_lights", "corner_bakery_stage2_flowers", "corner_bakery_stage3_resident"],
}


def run(which=None):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    done = []
    jobs = which or ["cradle", "egg", "cozy_cottage", "oak_tree", "corner_bakery", "lineup"]
    for job in jobs:
        sc = get_scene()
        if job == "cradle":
            ground(sc, [(-4, 0), (4, 0)])
            place(sc, "cradle", (-4, 0))
            place(sc, "cradle", (4, 0))
            place(sc, "egg_Snug", (4, 0), z=EGG_SEAT_Z)
            camera(sc, (0, 0, 1.0), 19, res=(1200, 800))
        elif job == "egg":
            xs = [-7.5, -2.5, 2.5, 7.5]
            ground(sc, [(-4, 0), (4, 0)])
            stages = [["egg_Snug"], ["egg_Crack"], ["egg_Peek", "egg_Peek_rooftip"], ["egg_Ready", "egg_Ready_rooftip"]]
            for x, objs in zip(xs, stages):
                place(sc, "cradle", (x, 0))
                for o in objs:
                    place(sc, o, (x, 0), z=EGG_SEAT_Z)
            camera(sc, (0, 0, 1.6), 24, az=20, el=35, res=(1400, 700))
        elif job in BUILDINGS:
            ground(sc, [(-4.5, 0), (4.5, 0)])
            place(sc, job, (-4.5, 0))
            place(sc, job, (4.5, 0))
            for a in BUILDINGS[job]:
                place(sc, a, (4.5, 0))
            camera(sc, (0, 0, 2.6), 27, res=(1400, 900))
        elif job == "lineup":
            cells = [(-12, 0), (-4, 0), (4, 0), (12, 0)]
            ground(sc, cells)
            place(sc, "cradle", cells[0])
            place(sc, "egg_Peek", cells[0], z=EGG_SEAT_Z)
            place(sc, "egg_Peek_rooftip", cells[0], z=EGG_SEAT_Z)
            for cell, b in zip(cells[1:], BUILDINGS):
                place(sc, b, cell)
                for a in BUILDINGS[b]:
                    place(sc, a, cell)
            camera(sc, (1.5, 0, 2.0), 34, az=28, el=45, fov=40, res=(1600, 900))
        done.append(render(sc, "%s.png" % job))
    return done


if __name__ == "__main__":
    result = {"rendered": run()}
