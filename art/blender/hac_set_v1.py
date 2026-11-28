"""Hatch a City - first representative asset set (v1).

Procedural generator for: cradle, egg (4 growth stages + motions), cozy_cottage,
oak_tree, corner_bakery (+ star-stage add-ons), and a 4-stud calibration cube.

Run either through the Blender MCP bridge:
    exec(open(PATH).read(), {"__name__": "__main__", "__file__": PATH})
or headless:
    blender.exe --background --factory-startup --python hac_set_v1.py

Built and tested on Blender 5.2.2 LTS. Conventions:
  * 1 Blender unit = 1 Roblox stud. Z up. Building FRONT faces +Y.
  * Every asset origin is at bottom centre on the ground plane (z = 0).
  * Colour = one material per palette colour (flat Principled base colour,
    viewport colour set to match) AND a baked corner colour attribute "Col"
    (sRGB bytes) so FBX/OBJ consumers can use vertex colours.
WARNING: build() wipes every object/mesh/material/action in the open file. Only
run it in the dedicated asset file, never in someone's working scene.
"""
import bpy, bmesh, math, os, json, random
from mathutils import Vector, Matrix

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
BLEND_DIR = os.path.join(ROOT, "art", "blender")
EXPORT_DIR = os.path.join(ROOT, "art", "export")
PREVIEW_DIR = os.path.join(ROOT, "evidence", "art_previews")
BLEND_PATH = os.path.join(BLEND_DIR, "hac_set_v1.blend")
FPS = 30
EGG_SEAT_Z = 0.40  # egg bottom height when sitting in the cradle (cradle space)

# ---------------------------------------------------------------- palette (sRGB hex)
PALETTE = {
    "wall_cream":     "#F7E4C3",
    "roof_red":       "#D9503F",
    "stone":          "#B9AFA6",
    "wood":           "#9A6235",
    "wood_dark":      "#6B4226",
    "trim_white":     "#FFF8EE",
    "window_dark":    "#4C5D80",
    "window_lit":     "#FFD35C",
    "terracotta":     "#D2774A",
    "leaf":           "#6CC24A",
    "leaf_light":     "#9EDC5E",
    "leaf_dark":      "#3F8F3A",
    "flower_pink":    "#FF7FA8",
    "flower_yellow":  "#FFD23F",
    "awning_blue":    "#58B4E8",
    "awning_pink":    "#FF8FB1",
    "skin":           "#FFC9A0",
    "hair_brown":     "#7A4A2A",
    "shirt_blue":     "#4F8FE6",
    "metal_dark":     "#4A4A57",
    "bird_blue":      "#5AA9F0",
    "beak_orange":    "#FF9A3C",
    "eye_black":      "#2A2230",
    "bakery_peach":   "#F4B79C",
    "bakery_upper":   "#FBE9D7",
    "roof_choc":      "#8C5A3C",
    "bread_tan":      "#E3A857",
    "egg_shell":      "#FFF1D6",
    "egg_spot":       "#FFCF7A",
    "egg_crack":      "#7A5236",
    "roof_tip_tint":  "#E8574A",
    "straw":          "#E8B04A",
    "straw_dark":     "#C98A2E",
    "straw_light":    "#F5D27A",
    "calib_grey":     "#A3A2A5",
}
EMISSIVE = {"window_lit": 1.5}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_materials():
    for name, hx in PALETTE.items():
        srgb = hex_rgb(hx)
        lin = tuple(s2l(c) for c in srgb)
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*lin, 1.0)
        m.roughness = 0.8
        if m.node_tree is None:
            try:
                m.use_nodes = True
            except Exception:
                pass
        if m.node_tree:
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b:
                b.inputs["Base Color"].default_value = (*lin, 1.0)
                if "Roughness" in b.inputs:
                    b.inputs["Roughness"].default_value = 0.8
                if name in EMISSIVE:
                    if "Emission Color" in b.inputs:
                        b.inputs["Emission Color"].default_value = (*lin, 1.0)
                    if "Emission Strength" in b.inputs:
                        b.inputs["Emission Strength"].default_value = EMISSIVE[name]


# ---------------------------------------------------------------- geometry builder
def trs(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    R = rot if rot is not None else Matrix.Identity(3)
    if not isinstance(R, Matrix):
        R = Matrix(R)
    if len(R) == 3:
        R = R.to_4x4()
    return Matrix.Translation(Vector(loc)) @ R @ Matrix.Diagonal((*scale, 1.0))


def rot_xyz(x=0, y=0, z=0):
    return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
            @ Matrix.Rotation(math.radians(x), 3, "X"))


class Builder:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, mat):
        assert mat in PALETTE, mat
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _part(self, verts, mat, bevel=0.0, smooth=False, segs=1):
        idx = self.mi(mat)
        faces = {f for v in verts for f in v.link_faces}
        for f in faces:
            f.material_index = idx
            f.smooth = smooth
        if bevel > 0:
            edges = list({e for v in verts for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges + list(verts), offset=bevel, offset_type="OFFSET",
                                  segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True, material=idx)
            for f in res["faces"]:
                f.smooth = smooth
                f.material_index = idx
        return verts

    def box(self, c, size, mat, bevel=0.0, R=None, smooth=False):
        M = trs(c, R, size)
        v = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)["verts"]
        return self._part(v, mat, bevel, smooth)

    def cyl(self, base, r, h, mat, sides=8, r2=None, R=None, bevel=0.0, smooth=False, scale=(1, 1, 1)):
        Rm = (R if R is not None else Matrix.Identity(3)).to_4x4()
        M = Matrix.Translation(Vector(base)) @ Rm @ Matrix.Translation((0, 0, h / 2)) @ Matrix.Diagonal((*scale, 1))
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r,
                                  radius2=(r if r2 is None else r2), depth=h, matrix=M)["verts"]
        return self._part(v, mat, bevel, smooth)

    def sphere(self, c, r, mat, u=8, vseg=6, scale=(1, 1, 1), R=None, smooth=True):
        v = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=vseg, radius=r, matrix=trs(c, R, scale))["verts"]
        return self._part(v, mat, 0, smooth)

    def ico(self, c, r, mat, sub=1, scale=(1, 1, 1), R=None, smooth=False):
        v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=trs(c, R, scale))["verts"]
        return self._part(v, mat, 0, smooth)

    def prism_x(self, prof, x0, x1, mat, M=None, smooth=False, bevel=0.0):
        """Extrude a closed (y, z) profile along X from x0 to x1, then transform by M."""
        M = M or Matrix.Identity(4)
        bm = self.bm
        a = [bm.verts.new(M @ Vector((x0, y, z))) for y, z in prof]
        b = [bm.verts.new(M @ Vector((x1, y, z))) for y, z in prof]
        n = len(prof)
        bm.faces.new(list(reversed(a)))
        bm.faces.new(b)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
        return self._part(a + b, mat, bevel, smooth)

    def wedge(self, p0, p1, normal, w, h, mat, embed=0.06, extend=0.04):
        """Triangular ridge from p0 to p1 lying on a surface with the given normal."""
        p0, p1 = Vector(p0), Vector(p1)
        X = (p1 - p0)
        L = X.length
        X.normalize()
        Z = Vector(normal)
        Z = (Z - X * Z.dot(X)).normalized()
        Y = Z.cross(X)
        M = Matrix((X, Y, Z)).transposed().to_4x4()
        M.translation = p0
        prof = [(-w / 2, -embed), (w / 2, -embed), (0, h)]
        return self.prism_x(prof, -extend, L + extend, mat, M)

    def torus(self, c, R, r, U, V, mats, smooth=False):
        bm = self.bm
        grid = []
        for i in range(U):
            a = 2 * math.pi * i / U
            ring = []
            for j in range(V):
                b = 2 * math.pi * j / V
                rr = R + r * math.cos(b)
                ring.append(bm.verts.new((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), c[2] + r * math.sin(b))))
            grid.append(ring)
        for i in range(U):
            for j in range(V):
                i2, j2 = (i + 1) % U, (j + 1) % V
                f = bm.faces.new((grid[i][j], grid[i2][j], grid[i2][j2], grid[i][j2]))
                f.material_index = self.mi(mats[(i + j) % len(mats)])
                f.smooth = smooth

    def finish(self, collection, transform_all=None):
        bm = self.bm
        if transform_all is not None:
            bmesh.ops.transform(bm, matrix=transform_all, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(bpy.data.materials[m])
        # baked vertex colour (corner domain, sRGB bytes) = material colour
        ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        uv = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            srgb = hex_rgb(PALETTE[self.mats[p.material_index]])
            n = p.normal
            ax = max(range(3), key=lambda k: abs(n[k]))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            for li in p.loop_indices:
                ca.data[li].color_srgb = (*srgb, 1.0)
                co = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = (co[a] / 8.0 + 0.5, co[b] / 8.0)
        me.color_attributes.active_color = ca
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        collection.objects.link(ob)
        return ob


# ---------------------------------------------------------------- facade helper
def facade(side, dist):
    U, W = {"front": ((1, 0, 0), (0, 1, 0)), "back": ((-1, 0, 0), (0, -1, 0)),
            "right": ((0, -1, 0), (1, 0, 0)), "left": ((0, 1, 0), (-1, 0, 0))}[side]
    U, W, Z = Vector(U), Vector(W), Vector((0, 0, 1))
    R = Matrix((U, W, Z)).transposed()

    def at(u, w, v):
        return W * dist + U * u + W * w + Z * v
    return R, at


def window(b, side, dist, u, v, w=0.9, h=0.9, lit=None, frame="trim_white", mullions=True):
    """Frame + dark pane + mullion cross. Depths (outward from wall face):
    frame -0.06..0.10, pane 0.04..0.14, lit pane 0.145..0.195, mullions 0.16..0.24."""
    R, at = facade(side, dist)
    b.box(at(u, 0.02, v), (w + 0.3, 0.16, h + 0.3), frame, 0, R)
    b.box(at(u, 0.09, v), (w, 0.10, h), "window_dark", 0, R)
    if mullions:
        b.box(at(u, 0.20, v), (0.09, 0.08, h), frame, 0, R)
        b.box(at(u, 0.20, v), (w, 0.07, 0.09), frame, 0, R)
    if lit is not None:
        lit.box(at(u, 0.17, v), (w - 0.04, 0.05, h - 0.04), "window_lit", 0, R)


def door(b, side, dist, u, z0, w=1.1, h=1.9, mat="wood"):
    R, at = facade(side, dist)
    b.box(at(u, 0.02, z0 + h / 2 + 0.05), (w + 0.3, 0.14, h + 0.1), "trim_white", 0, R)
    b.box(at(u, 0.10, z0 + h / 2), (w, 0.12, h), mat, 0.04, R)
    b.box(at(u + w * 0.3, 0.19, z0 + h * 0.48), (0.12, 0.08, 0.12), "flower_yellow", 0, R)  # knob


def flower(b, c, petal, r=0.17):
    b.ico(c, r, petal, sub=1)


def awning(b, side, dist, u0, u1, v_top, depth, drop, colours, stripes):
    R, at = facade(side, dist)
    tilt = math.degrees(math.atan2(drop, depth))
    L = math.hypot(depth, drop)
    sw = (u1 - u0) / stripes
    Rt = R @ Matrix.Rotation(-math.radians(tilt), 3, "X")
    for i in range(stripes):
        uc = u0 + sw * (i + 0.5)
        b.box(at(uc, depth / 2, v_top - drop / 2), (sw, L, 0.1), colours[i % 2], 0, Rt)
        # valance tab at the front edge
        b.box(at(uc, depth + 0.02, v_top - drop - 0.1), (sw - 0.01, 0.08, 0.22), colours[i % 2], 0, R)
    for uu in (u0 + 0.05, u1 - 0.05):  # brackets
        b.box(at(uu, depth / 2, v_top - drop - 0.05), (0.07, depth, 0.07), "metal_dark", 0, R)


def person(b, base, facing_R, shirt="shirt_blue", hat=False, apron=False, wave=True, s=1.0):
    """Tiny figure. base = feet centre (world), facing_R maps local +Y (front) to world."""
    R = facing_R

    def P(x, y, z):
        return Vector(base) + R @ Vector((x * s, y * s, z * s))
    b.box(P(-0.13, 0, 0.22), (0.18 * s, 0.2 * s, 0.44 * s), "wood_dark", 0, R)
    b.box(P(0.13, 0, 0.22), (0.18 * s, 0.2 * s, 0.44 * s), "wood_dark", 0, R)
    b.cyl(P(0, 0, 0.4), 0.3 * s, 0.75 * s, shirt, sides=8, r2=0.24 * s, R=R)
    if apron:
        b.box(P(0, 0.22, 0.75), (0.36 * s, 0.1 * s, 0.6 * s), "trim_white", 0, R)
    b.sphere(P(0, 0, 1.45), 0.32 * s, "skin", u=8, vseg=5)
    if hat:
        b.cyl(P(0, 0, 1.62), 0.24 * s, 0.32 * s, "trim_white", sides=8)
        b.sphere(P(0, 0, 2.0), 0.3 * s, "trim_white", u=8, vseg=5, scale=(1, 1, 0.7))
    else:
        b.sphere(P(0, -0.06, 1.58), 0.3 * s, "hair_brown", u=8, vseg=4, scale=(1.05, 1.0, 0.75))
    # eyes
    for ex in (-0.11, 0.11):
        b.box(P(ex, 0.29, 1.5), (0.07 * s, 0.05 * s, 0.09 * s), "eye_black", 0, R)
    # arms: left down, right waving up
    b.box(P(-0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, 0, R @ rot_xyz(y=-12))
    if wave:
        Ra = R @ rot_xyz(y=35)
        b.box(P(0.48, 0, 1.38), (0.13 * s, 0.13 * s, 0.55 * s), shirt, 0, Ra)
        b.box(P(0.66, 0, 1.68), (0.17 * s, 0.15 * s, 0.17 * s), "skin", 0, Ra)
    else:
        b.box(P(0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, 0, R @ rot_xyz(y=12))


# ---------------------------------------------------------------- assets
def build_cradle(col):
    b = Builder("cradle")
    b.cyl((0, 0, 0), 1.2, 0.45, "straw_dark", sides=12, r2=1.4)
    b.torus((0, 0, 0.6), 1.45, 0.55, 12, 6, ["straw", "straw_dark"])
    for i in range(6):
        a = 2 * math.pi * (i + 0.25) / 6
        d = Vector((math.cos(a), math.sin(a), 0))
        p0 = d * 1.55 + Vector((0, 0, 0.95))
        p1 = d * 2.05 + Vector((0, 0, 1.25))
        b.wedge(p0, p1, (0, 0, 1), 0.22, 0.14, "straw_light", embed=0.05)
    return b.finish(col)


def egg_point(theta, phi):
    x, y, z = math.cos(phi) * math.cos(theta), math.cos(phi) * math.sin(theta), math.sin(phi)
    k = 1.0 - 0.17 * z
    return Vector((x * 1.05 * k, y * 1.05 * k, (z + 1.0) * 1.5))


def egg_normal(theta, phi):
    e = 1e-3
    dt = egg_point(theta + e, phi) - egg_point(theta - e, phi)
    dp = egg_point(theta, phi + e) - egg_point(theta, phi - e)
    n = dt.cross(dp).normalized()
    p = egg_point(theta, phi)
    if n.dot(p - Vector((0, 0, 1.5))) < 0:
        n = -n
    return n


def crack(b, pts, w, h):
    """pts: list of (theta_deg, phi_deg) along the shell."""
    for (t0, f0), (t1, f1) in zip(pts, pts[1:]):
        a = (math.radians(t0), math.radians(f0))
        c = (math.radians(t1), math.radians(f1))
        n = (egg_normal(*a) + egg_normal(*c)).normalized()
        b.wedge(egg_point(*a), egg_point(*c), n, w, h, "egg_crack", embed=0.07)


def zigzag(t0, t1, n, phi, amp):
    return [(t0 + (t1 - t0) * i / (n), phi + (amp if i % 2 else -amp)) for i in range(n + 1)]


def build_egg(col):
    objs = {}
    tilt = Matrix.Rotation(math.radians(-8), 4, "Y")  # Ready: -8 deg about +Y, top leans toward -X
    for stage in ("Snug", "Crack", "Peek", "Ready"):
        b = Builder("egg_" + stage)
        v = bmesh.ops.create_uvsphere(b.bm, u_segments=12, v_segments=7, radius=1.0)["verts"]
        for vv in v:
            x, y, z = vv.co
            k = 1.0 - 0.17 * z
            vv.co = Vector((x * 1.05 * k, y * 1.05 * k, (z + 1.0) * 1.5))
        b._part(v, "egg_shell", smooth=True)
        spot = b.mi("egg_spot")
        for f in list(b.bm.faces):  # one decorative band: the ring of faces around the equator
            if 1.1 < f.calc_center_median().z < 1.9:
                f.material_index = spot
        if stage == "Crack":
            crack(b, zigzag(55, 125, 6, 18, 9), 0.16, 0.10)
        elif stage == "Peek":
            crack(b, zigzag(0, 360, 10, 52, 7), 0.16, 0.10)
            crack(b, [(80, 45), (95, 30), (85, 18), (100, 8)], 0.16, 0.10)
        elif stage == "Ready":
            crack(b, zigzag(0, 360, 10, 50, 9), 0.22, 0.13)
            crack(b, [(70, 43), (95, 25), (75, 10), (100, -8), (85, -22)], 0.22, 0.13)
            crack(b, [(-20, 42), (0, 25), (-25, 8), (-5, -10), (-20, -25)], 0.22, 0.13)
            crack(b, [(170, 42), (195, 22), (175, 2), (200, -15)], 0.22, 0.13)
        objs[stage] = b.finish(col, tilt if stage == "Ready" else None)
        if stage in ("Peek", "Ready"):
            t = Builder("egg_%s_rooftip" % stage)
            t.cyl((0, 0, 2.55), 0.66, 1.05, "roof_tip_tint", sides=4, r2=0.0, R=rot_xyz(z=45))
            t.box((0.22, 0.1, 3.25), (0.18, 0.18, 0.4), "roof_tip_tint", 0.03)  # tiny chimney
            objs[stage + "_rooftip"] = t.finish(col, tilt if stage == "Ready" else None)
    return objs


def build_cottage(col):
    base = Builder("cozy_cottage")
    lights = Builder("cozy_cottage_stage1_lights")
    flowers = Builder("cozy_cottage_stage2_flowers")
    res = Builder("cozy_cottage_stage3_resident")
    WX, WY, Z0, ZT = 2.2, 2.5, 0.4, 3.5     # gable faces the front (+Y); ridge runs along Y
    Ry = rot_xyz(z=90).to_4x4()             # prism_x extrudes along X -> rotate so it runs along Y
    base.box((0, 0, Z0 / 2), (2 * WX + 0.5, 2 * WY + 0.5, Z0), "stone", 0.1)
    base.prism_x([(-WX, Z0), (WX, Z0), (WX, ZT), (0, 5.4), (-WX, ZT)], -WY, WY, "wall_cream", M=Ry, bevel=0.1)
    base.box((0, WY + 0.55, 0.18), (1.6, 0.7, 0.36), "stone", 0.08)  # step
    roof = [(-2.75, 3.3), (0, 5.95), (2.75, 3.3), (2.75, 2.92), (0, 5.5), (-2.75, 2.92)]
    base.prism_x(roof, -2.85, 2.85, "roof_red", M=Ry)
    base.cyl((0, -2.95, 5.85), 0.24, 5.9, "roof_red", sides=6, R=rot_xyz(x=-90))  # ridge roll
    base.box((1.25, -1.2, 5.0), (0.7, 0.7, 1.6), "stone", 0.08)   # chimney on the +X slope
    base.box((1.25, -1.2, 5.85), (0.9, 0.9, 0.22), "stone", 0.06)
    # front gable: door, two windows, round attic window
    door(base, "front", WY, 0.0, Z0)
    window(base, "front", WY, -1.45, 1.95, w=0.75, h=0.85, lit=lights)
    window(base, "front", WY, 1.45, 1.95, w=0.75, h=0.85, lit=lights)
    Rf = rot_xyz(x=-90)
    base.cyl((0, WY - 0.06, 4.3), 0.5, 0.16, "trim_white", sides=8, R=Rf)
    base.cyl((0, WY + 0.04, 4.3), 0.36, 0.10, "window_dark", sides=8, R=Rf)
    base.box((0, WY + 0.17, 4.3), (0.08, 0.08, 0.72), "trim_white", 0)
    lights.cyl((0, WY + 0.14, 4.3), 0.33, 0.05, "window_lit", sides=8, R=Rf)
    # sides and back
    window(base, "right", WX, 0.0, 1.95, w=1.0, lit=lights)
    window(base, "left", WX, 0.0, 1.95, w=1.0, lit=lights, mullions=False)
    window(base, "back", WY, 0.0, 1.95, lit=lights, mullions=False)
    # stage 2: window boxes + flowers + striped door awning
    R, at = facade("front", WY)
    for u in (-1.45, 1.45):
        flowers.box(at(u, 0.3, 1.33), (1.0, 0.45, 0.32), "terracotta", 0.05, R)
        flowers.box(at(u, 0.3, 1.53), (0.88, 0.34, 0.12), "leaf", 0, R)
        for i, du in enumerate((-0.3, 0.0, 0.3)):
            flower(flowers, at(u + du, 0.32, 1.67), ("flower_pink", "flower_yellow", "flower_pink")[i])
    awning(flowers, "front", WY, -0.75, 0.75, 2.85, 0.8, 0.32, ["awning_blue", "trim_white"], 4)
    Rr, atr = facade("right", WX)
    flowers.box(atr(0, 0.3, 1.33), (1.35, 0.45, 0.32), "terracotta", 0.05, Rr)
    flowers.box(atr(0, 0.3, 1.53), (1.2, 0.34, 0.12), "leaf", 0, Rr)
    for i, du in enumerate((-0.4, 0.0, 0.4)):
        flower(flowers, atr(du, 0.32, 1.67), ("flower_yellow", "flower_pink", "flower_yellow")[i])
    # stage 3: resident leaning out of a front window, waving
    person(res, at(1.45, 0.42, 1.0), R, shirt="shirt_blue", s=0.62)
    return [o.finish(col) for o in (base, lights, flowers, res)]


def build_oak(col):
    rng = random.Random("oak_tree")
    base = Builder("oak_tree")
    lights = Builder("oak_tree_stage1_lights")
    flowers = Builder("oak_tree_stage2_flowers")
    res = Builder("oak_tree_stage3_resident")
    base.cyl((0, 0, 0), 0.8, 0.7, "wood", sides=7, r2=0.48)
    base.cyl((0, 0, 0.6), 0.48, 3.4, "wood", sides=7, r2=0.34)
    for sx in (1, -1):
        base.cyl((0.2 * sx, 0, 2.5), 0.17, 1.4, "wood", sides=5, r2=0.11, R=rot_xyz(y=48 * sx))
    clumps = [((0, 0, 5.0), 2.0), ((1.4, 0.25, 4.35), 1.35), ((-1.35, -0.2, 4.45), 1.4),
              ((0.25, -1.15, 4.6), 1.3), ((-0.15, 1.05, 4.3), 1.25)]
    for c, r in clumps:
        v = bmesh.ops.create_icosphere(base.bm, subdivisions=2, radius=r,
                                       matrix=trs(c, None, (1, 1, 0.85)))["verts"]
        for vv in v:
            vv.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.08
        base._part(v, "leaf")
        faces = {f for vv in v for f in vv.link_faces}
        for f in faces:
            n = f.normal if f.normal.length > 0 else Vector((0, 0, 1))
            f.normal_update()
            nz = f.normal.z
            cz = f.calc_center_median().z
            if nz < -0.35 or cz < 3.9:
                f.material_index = base.mi("leaf_dark")
            elif nz > 0.55 and cz > 5.4:
                f.material_index = base.mi("leaf_light")
    # stage 1: fairy lights on the canopy (front/right) + lantern post
    rng2 = random.Random("oak_lights")
    for c, r in clumps:
        for _ in range(2 if r > 1.5 else 1):
            d = Vector((rng2.uniform(0.1, 1), rng2.uniform(0.2, 1), rng2.uniform(-0.3, 0.5))).normalized()
            p = Vector(c) + Vector((d.x * r, d.y * r, d.z * r * 0.85)) * 0.97
            lights.ico(p, 0.16, "window_lit", sub=1)
    lights.cyl((1.75, 1.75, 0), 0.22, 0.15, "metal_dark", sides=6)
    lights.cyl((1.75, 1.75, 0.1), 0.08, 1.9, "metal_dark", sides=6)
    lights.box((1.75, 1.75, 2.0), (0.34, 0.34, 0.08), "metal_dark", 0)
    lights.box((1.75, 1.75, 2.26), (0.32, 0.32, 0.44), "window_lit", 0.04)
    lights.cyl((1.75, 1.75, 2.46), 0.34, 0.3, "metal_dark", sides=4, r2=0.0, R=rot_xyz(z=45))
    # stage 2: flower ring at the base + grass tufts
    cols = ["flower_pink", "flower_yellow", "trim_white", "flower_pink", "flower_yellow", "flower_pink", "trim_white"]
    for i in range(7):
        a = 2 * math.pi * (i + 0.3) / 7
        rr = 1.25 + 0.15 * (i % 2)
        p = Vector((math.cos(a) * rr, math.sin(a) * rr, 0))
        flowers.ico(p + Vector((0, 0, 0.16)), 0.28, "leaf", sub=1, scale=(1, 1, 0.55))
        flower(flowers, p + Vector((0, 0, 0.4)), cols[i], r=0.19)
    for i in range(4):
        a = 2 * math.pi * (i + 0.8) / 4
        p = (math.cos(a) * 2.0, math.sin(a) * 2.0, 0)
        flowers.cyl(p, 0.22, 0.5, "leaf_dark", sides=3, r2=0.0)
    # stage 3: a round bird perched on top of the canopy, waving a wing
    bc = Vector((0.35, 0.55, 6.55))
    res.sphere(bc, 0.45, "bird_blue", u=8, vseg=6, scale=(0.95, 1.0, 0.9))
    res.sphere(bc + Vector((0, 0.33, 0.42)), 0.3, "bird_blue", u=8, vseg=6)
    res.cyl(bc + Vector((0, 0.6, 0.4)), 0.11, 0.28, "beak_orange", sides=4, r2=0.0, R=rot_xyz(x=-90))
    for ex in (-0.13, 0.13):
        res.box(bc + Vector((ex, 0.58, 0.52)), (0.07, 0.05, 0.09), "eye_black", 0)
    res.sphere(bc + Vector((0.5, 0.0, 0.35)), 0.26, "bird_blue", u=6, vseg=4, scale=(0.4, 0.8, 1.2), R=rot_xyz(y=-35))
    res.sphere(bc + Vector((-0.42, 0.0, 0.05)), 0.24, "bird_blue", u=6, vseg=4, scale=(0.4, 0.9, 0.9))
    res.cyl(bc + Vector((0, -0.4, 0.05)), 0.2, 0.42, "bird_blue", sides=3, r2=0.0, R=rot_xyz(x=110))
    for ex in (-0.15, 0.15):
        res.box(bc + Vector((ex, 0.1, -0.42)), (0.06, 0.06, 0.2), "beak_orange", 0)
    return [o.finish(col) for o in (base, lights, flowers, res)]


def build_bakery(col):
    base = Builder("corner_bakery")
    lights = Builder("corner_bakery_stage1_lights")
    flowers = Builder("corner_bakery_stage2_flowers")
    res = Builder("corner_bakery_stage3_resident")
    WX, WY = 2.7, 2.3
    base.box((0, 0, 0.175), (5.8, 5.0, 0.35), "stone", 0.08)
    base.box((0, 0, 1.8), (2 * WX, 2 * WY, 2.9), "bakery_peach", 0.12)
    base.box((0, 0, 3.4), (5.75, 4.95, 0.3), "trim_white", 0.08)
    base.box((0, 0, 4.5), (5.2, 4.4, 1.95), "bakery_upper", 0.1)
    s2 = math.sqrt(2)
    base.cyl((0, 0, 5.35), s2, 1.5, "roof_choc", sides=4, r2=s2 * 0.3, R=rot_xyz(z=45), scale=(3.05, 2.65, 1))
    base.box((0, 0, 6.9), (1.8, 1.55, 0.12), "trim_white", 0.04)  # icing cap
    base.cyl((1.45, -1.0, 5.6), 0.32, 1.9, "stone", sides=6)
    base.cyl((1.45, -1.0, 7.4), 0.4, 0.2, "stone", sides=6)
    # front: door (left), big display window (right), loaf sign above
    door(base, "front", WY, -1.75, 0.35, w=1.0, h=1.95, mat="wood_dark")
    window(base, "front", WY, 0.75, 1.7, w=2.4, h=1.4, lit=lights, frame="trim_white")
    R, at = facade("front", WY)
    base.sphere(at(0.75, 0.32, 3.42), 1.0, "bread_tan", u=8, vseg=5, scale=(0.85, 0.3, 0.32), smooth=False)
    for du in (-0.4, 0.0, 0.4):
        base.box(at(0.75 + du, 0.58, 3.5), (0.09, 0.08, 0.28), "trim_white", 0, R @ rot_xyz(y=25))
    window(base, "front", 2.2, -1.25, 4.55, w=0.8, h=0.8, lit=lights)
    window(base, "front", 2.2, 1.25, 4.55, w=0.8, h=0.8, lit=lights)
    # right side: second display window + upper window
    window(base, "right", WX, 0.0, 1.7, w=2.6, h=1.4, lit=lights)
    window(base, "right", 2.6, 0.0, 4.55, w=0.8, h=0.8, lit=lights)
    window(base, "left", WX, 0.0, 1.8, w=1.0, h=1.0, lit=lights, mullions=False)
    window(base, "back", WY, 0.0, 1.8, w=1.0, h=1.0, lit=lights, mullions=False)
    # stage 2: striped awning over display window + flower pots by the door
    awning(flowers, "front", WY, -0.6, 2.1, 3.05, 0.85, 0.38, ["awning_pink", "trim_white"], 5)
    for u in (-2.6, 2.35):
        p = at(u, 0.45, 0)
        flowers.cyl(p, 0.26, 0.5, "terracotta", sides=8, r2=0.34)
        flowers.ico(p + Vector((0, 0, 0.62)), 0.36, "leaf", sub=1, scale=(1, 1, 0.75))
        for k, (dx, dy) in enumerate(((-0.15, 0.12), (0.17, 0.08), (0.0, -0.15))):
            flower(flowers, p + Vector((dx, dy + 0.1, 0.85)), ("flower_pink", "flower_yellow", "flower_pink")[k], r=0.15)
    # stage 3: baker in hat and apron waving beside the door
    person(res, at(-0.75, 0.75, 0.0), R, shirt="trim_white", hat=True, apron=True, s=0.95)
    return [o.finish(col) for o in (base, lights, flowers, res)]


def build_calib(col):
    b = Builder("calib_cube_4stud")
    b.box((0, 0, 2), (4, 4, 4), "calib_grey", 0)
    return b.finish(col)


# ---------------------------------------------------------------- motions
def _fcurves(act, ob):
    try:
        slot = ob.animation_data.action_slot
        return act.layers[0].strips[0].channelbag(slot).fcurves
    except Exception:
        return act.fcurves


def make_action(ob, name, keys, cyclic=False):
    """keys: list of (frame, loc, rot_deg, scale). Animated on the whole object."""
    ob.animation_data_create()
    ob.animation_data.action = None
    for f, loc, rot, sc in keys:
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        ob.scale = sc
        for path in ("location", "rotation_euler", "scale"):
            ob.keyframe_insert(path, frame=f)
    act = ob.animation_data.action
    act.name = name
    act.use_fake_user = True
    for fc in _fcurves(act, ob):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        if cyclic:
            fc.modifiers.new("CYCLES")
        fc.update()
    ob.location, ob.rotation_euler, ob.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    return act


# Idle rock: 2 s loop (frames 1..61 @ 30 fps), roll about the egg's forward axis.
IDLE_KEYS = [(1, 0.0), (16, 4.0), (31, 0.0), (46, -4.0), (61, 0.0)]
# Hatch: 2.5 s (frames 1..76). Wobble ramps up, squash, pop up/scale, vanish.
HATCH_ROT = [(1, 0), (9, 3), (17, -3), (24, 5), (31, -5), (37, 8), (43, -8), (48, 11), (53, -11),
             (57, 14), (61, -14), (64, 0)]
HATCH_SCALE = [(1, (1, 1, 1)), (58, (1, 1, 1)), (64, (1.15, 1.15, 0.8)), (70, (1.3, 1.3, 1.35)), (76, (0.0, 0.0, 0.0))]
HATCH_LOCZ = [(1, 0.0), (64, 0.0), (70, 0.6), (76, 0.9)]


def _interp(keys, f):
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            t = (f - f0) / (f1 - f0)
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * t for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * t
    return keys[-1][1]


def build_motions(egg_objs):
    lead = egg_objs["Snug"]
    frames = sorted({f for f, _ in HATCH_ROT} | {f for f, _ in HATCH_SCALE} | {f for f, _ in HATCH_LOCZ})
    hatch = make_action(lead, "egg_hatch",
                        [(f, (0, 0, _interp(HATCH_LOCZ, f)), (0, _interp(HATCH_ROT, f), 0), _interp(HATCH_SCALE, f))
                         for f in frames])
    idle = make_action(lead, "egg_idle", [(f, (0, 0, 0), (0, a, 0), (1, 1, 1)) for f, a in IDLE_KEYS], cyclic=True)
    for ob in egg_objs.values():
        ob.animation_data_create()
        ob.animation_data.action = idle
        try:
            if ob.animation_data.action_slot is None and len(idle.slots):
                ob.animation_data.action_slot = idle.slots[0]
        except Exception:
            pass
    return {"hatch": hatch.name, "idle": idle.name}


# ---------------------------------------------------------------- build
ASSETS = ["cradle", "egg", "cozy_cottage", "oak_tree", "corner_bakery", "calibration"]


def wipe():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.actions,
                 bpy.data.cameras, bpy.data.lights, bpy.data.collections):
        for item in list(coll):
            coll.remove(item)
    for sc in list(bpy.data.scenes):
        if sc.name == "preview":
            bpy.data.scenes.remove(sc)


def build():
    wipe()
    scene = bpy.data.scenes[0]
    scene.name = "hac_set"
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, 76
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    make_materials()
    cols = {}
    for a in ASSETS:
        c = bpy.data.collections.new(a)
        scene.collection.children.link(c)
        cols[a] = c
    out = {"cradle": [build_cradle(cols["cradle"])]}
    egg = build_egg(cols["egg"])
    out["egg"] = list(egg.values())
    out["cozy_cottage"] = build_cottage(cols["cozy_cottage"])
    out["oak_tree"] = build_oak(cols["oak_tree"])
    out["corner_bakery"] = build_bakery(cols["corner_bakery"])
    out["calibration"] = [build_calib(cols["calibration"])]
    motions = build_motions(egg)
    scene.frame_set(1)
    return out, motions


# ---------------------------------------------------------------- stats
def obj_stats(ob):
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    # boundary edges (should be 0: every part is a closed shell)
    edge_faces = {}
    for p in me.polygons:
        for ek in p.edge_keys:
            edge_faces[ek] = edge_faces.get(ek, 0) + 1
    boundary = sum(1 for n in edge_faces.values() if n == 1)
    # signed volume (> 0 means normals point outward overall)
    vol = 0.0
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices)
        vol += a.dot(b.cross(c)) / 6.0
    return {"tris": tris, "verts": len(me.vertices),
            "min": [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
            "max": [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)],
            "size_studs": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)],
            "materials": [m.name for m in me.materials], "boundary_edges": boundary,
            "signed_volume": round(vol, 3)}


if __name__ == "__main__":
    OUT, MOTIONS = build()
    STATS = {a: {o.name: obj_stats(o) for o in obs} for a, obs in OUT.items()}
    os.makedirs(BLEND_DIR, exist_ok=True)
    with open(os.path.join(BLEND_DIR, "hac_set_v1_stats.json"), "w") as fh:
        json.dump({"stats": STATS, "motions": MOTIONS}, fh, indent=1)
    result = {"motions": MOTIONS,
              "tris": {a: {n: s["tris"] for n, s in d.items()} for a, d in STATS.items()},
              "problems": {n: (s["boundary_edges"], s["signed_volume"]) for d in STATS.values() for n, s in d.items()
                           if s["boundary_edges"] or s["signed_volume"] <= 0}}
