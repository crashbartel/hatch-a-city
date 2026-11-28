"""Hatch a City - city wall kit `walls_v3`, tier 3 "Royal Marble" (worker B75, M13 Part 3 Phase B). Report:
docs/m13/B75_wall_tiers_art.md. The pipeline (build, stats, export, .mesh conversion, manifest, envelope check against
walls_v1, renders) is art/blender/hac_walls_v2.py's engine, imported READ-ONLY and configured here; this file only adds
the Royal Marble colours and builders, plus the three-tier comparison sheet.

Same seven piece kinds, pivots, nominal boxes and envelope as walls_v1 (studs):

  bay_low   8 x 3   x 1   a marble BALUSTRADE: plinth with a blue inlay line, gold base band, 8 vase balusters, a
                           moulded rail with gold faces and three blue diamonds on its top (reads from the Build
                           camera; eggs stay visible through it from the street)
  bay_high  8 x 5   x 1   marble wall on a darker plinth, gold line, two gold-framed panels per face: a blue roundel
                           in one, a hanging blue banner in the other (swapped on the other face), corniche with gold
  post_low  2 x 3.6 x 2   marble pier, blue banner on the inner face, gold ball finial
  post_high 2 x 5.6 x 2   the same, a gold belt at the balustrade's gold line (2.62..2.82), blue inlay on the outer face
  gate_post 2 x 6.5 x 2   the same, long banner, flat marble cap with a gold band (the arch sits on it)
  arch      12 x (6.5..9.5) x 2   marble legs, 6 voussoirs with a gold intrados line, a straight gold-banded cornice,
                           a blue shield keystone with a small gold crown, and gold CROWNS over both gate posts
  lantern   gold lantern with a deep blue roof and a gold drop finial; glass = <id>_stage1_lights (lit)

Posts' shafts are set in 0.12 from base / cornice: lanternMount sits on the shaft face (local Z -1.88).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_walls_v3.py -- <mode>
Modes: stats | renders | all | tiers (the three-tier sheet from the EXPORTED walls_v1 / v2 / v3 OBJs, read-only)
Plain Python 3:  python art/blender/hac_walls_v3.py --check
"""
import os, sys, math

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_walls_v2 as E              # noqa: E402  (shared wall engine, read-only)

V3_COLOURS = [
    ("w3_marble", "DCD3C2", False),       # warm marble (faces)
    ("w3_marble_b", "C4B9A5", False),     # plinths, legs, shade
    ("w3_marble_top", "E8E1D2", False),   # tops (warm; the snow is the cooler E6ECF3)
    ("w3_vein", "A99F8D", False),         # veins
    ("w3_gold", "D6A733", False),
    ("w3_gold_dark", "A57C1E", False),
    ("w3_blue", "23408A", False),         # deep royal blue
    ("w3_blue_dark", "172B5E", False),
]
MOUNT_Y = 1.88
SHAFT = 2.0 - MOUNT_Y           # 0.12

if E.IN_BLENDER:
    slab, face_rect, face_poly, plate = E.slab, E.face_rect, E.face_poly, E.plate
    INNER = ((0, 0, 0), (1, 0, 0), (0, -1, 0))

    def outer(T):
        return ((0, T, 0), (1, 0, 0), (0, 1, 0))

    def frame(b, O, U, N, u0, u1, v0, v1, w, col, d):
        """four thin strips (a picture frame) on a face"""
        for a in ((u0, u1, v0, v0 + w), (u0, u1, v1 - w, v1), (u0, u0 + w, v0 + w, v1 - w), (u1 - w, u1, v0 + w, v1 - w)):
            face_rect(b, O, U, N, *a, col, d)

    def octa(cu, cv, r):
        return [(cu + r * math.cos(math.radians(22.5 + 45 * k)), cv + r * math.sin(math.radians(22.5 + 45 * k)))
                for k in range(8)]

    def banner(b, O, U, N, u0, u1, top, bottom, d, rod=True):
        """swallowtail banner with a gold rod and a small gold diamond"""
        uc, notch = (u0 + u1) / 2, (top - bottom) * 0.22
        face_poly(b, O, U, N, [(u0, top), (u1, top), (u1, bottom), (uc, bottom + notch), (u0, bottom)], "w3_blue", d)
        if rod:
            face_rect(b, O, U, N, u0 - 0.1, u1 + 0.1, top, top + 0.1, "w3_gold", d - 0.004)
        dv, r = top - (top - bottom) * 0.38, min(u1 - u0, top - bottom) * 0.2
        face_poly(b, O, U, N, [(uc, dv - r), (uc + r * 0.75, dv), (uc, dv + r), (uc - r * 0.75, dv)], "w3_gold", d - 0.004)

    def b3_bay_low(S, rng):
        b = S.add("Base")
        slab(b, -4, 4, 0.03, 0.97, 0.0, 0.55, "w3_marble_b", top="w3_marble_top")
        for O, U, N in (INNER, outer(1.0)):
            face_rect(b, O, U, N, -3.7, 3.7, 0.17, 0.38, "w3_blue")
        b.prism_x([(0.05, 0.55), (0.95, 0.55), (0.95, 0.72), (0.05, 0.72)], -4, 4, "w3_marble",
                  edge_mats=["w3_marble_b", "w3_gold", "w3_marble_top", "w3_gold"], cap="w3_marble")
        for i in range(8):
            E.baluster(b, -3.5 + i, 0.5, 0.72, 2.42, col="w3_marble")
        prof = [(0.1, 2.42), (0.9, 2.42), (0.9, 2.55), (1.0, 2.62), (1.0, 2.82), (0.82, 2.985), (0.18, 2.985),
                (0.0, 2.82), (0.0, 2.62), (0.1, 2.55)]
        edge = ["w3_marble_b", "w3_marble", "w3_marble", "w3_gold", "w3_marble_top", "w3_marble_top", "w3_marble_top",
                "w3_gold", "w3_marble", "w3_marble"]
        b.prism_x(prof, -4, 4, "w3_marble", edge_mats=edge, cap="w3_marble")
        for x in (-2.6, 0.0, 2.6):                     # blue diamonds set into the rail top (seen from above)
            plate(b, [(x - 0.42, 0.5, 3.0), (x, 0.22, 3.0), (x + 0.42, 0.5, 3.0), (x, 0.78, 3.0)], (0, 0, 1),
                  "w3_blue")

    def b3_bay_high(S, rng):
        b = S.add("Base")
        slab(b, -4, 4, 0.0, 1.0, 0.0, 0.6, "w3_marble_b", top="w3_marble_top")
        slab(b, -4, 4, 0.02, 0.98, 0.6, 0.68, "w3_gold")
        slab(b, -4, 4, 0.05, 0.95, 0.68, 4.35, "w3_marble")
        prof = [(0.02, 4.35), (0.98, 4.35), (0.98, 4.47), (1.0, 4.55), (1.0, 4.75), (0.85, 5.0), (0.15, 5.0),
                (0.0, 4.75), (0.0, 4.55), (0.02, 4.47)]
        edge = ["w3_marble_b", "w3_gold", "w3_marble", "w3_marble", "w3_marble_top", "w3_marble_top",
                "w3_marble_top", "w3_marble", "w3_marble", "w3_gold"]
        b.prism_x(prof, -4, 4, "w3_marble", edge_mats=edge, cap="w3_marble")
        for k, (O, U, N) in enumerate((INNER, outer(1.0))):
            d = 0.03
            ra, rb = (-1.95, 1.95) if k == 0 else (1.95, -1.95)      # roundel / banner swap sides per face
            for c in (ra, rb):
                frame(b, O, U, N, c - 1.6, c + 1.6, 1.0, 4.05, 0.1, "w3_gold", d)
            face_poly(b, O, U, N, octa(ra, 2.55, 0.92), "w3_gold", d)
            face_poly(b, O, U, N, octa(ra, 2.55, 0.74), "w3_blue", d - 0.006)
            banner(b, O, U, N, rb - 0.8, rb + 0.8, 3.65, 1.5, d - 0.006)
            for u, v0, du in ((ra - 1.35, 1.2, 0.75), (ra + 0.5, 3.25, 0.75)):   # two faint veins per face
                face_poly(b, O, U, N, [(u, v0), (u + du, v0 + 0.55), (u + du + 0.07, v0 + 0.6), (u + 0.07, v0 + 0.05)],
                          "w3_vein", d + 0.01)

    def post3(S, rng, capz, finial, banner_len, outer_inlay, belt=True):
        b = S.add("Base")
        I = SHAFT
        slab(b, -1, 1, 0, 2, 0.0, 0.5, "w3_marble_b", top="w3_marble_top")
        slab(b, -0.95, 0.95, 0.05, 1.95, 0.5, 0.58, "w3_gold")
        slab(b, -1 + I, 1 - I, I, 2 - I, 0.58, capz, "w3_marble")
        if belt:
            slab(b, -0.94, 0.94, 0.06, 1.94, 2.62, 2.82, "w3_gold")
        slab(b, -0.95, 0.95, 0.05, 1.95, capz - 0.1, capz, "w3_gold")
        slab(b, -1, 1, 0, 2, capz, capz + 0.22, "w3_marble", top="w3_marble_top")
        top = capz - 0.3
        O, U, N = INNER
        banner(b, O, U, N, -0.5, 0.5, top, top - banner_len, 0.09)
        if outer_inlay:
            O, U, N = outer(2.0)
            face_rect(b, O, U, N, -0.5, 0.5, 0.85, outer_inlay, "w3_blue", 0.09)
            face_rect(b, O, U, N, -0.6, 0.6, 0.75, outer_inlay + 0.1, "w3_gold", 0.1)
        for sx in (-1, 1):                                           # a vein on each side face
            O, U, N = (sx * 1.0, 1.0, 0), (0, 1, 0), (sx, 0, 0)
            face_poly(b, O, U, N, [(-0.6, 1.0), (0.3, 1.9), (0.38, 1.9), (-0.52, 1.0)], "w3_vein", I - 0.01)
        z = capz + 0.22
        if finial == "ball":
            r = 0.27                                             # sits 0.16 down into the cornice
            b.ico((0, 1.0, S_TOP[S.bid] - r), r, "w3_gold", sub=1, under="w3_gold_dark")
        else:                                                        # flat cap for the arch, gold band
            slab(b, -0.94, 0.94, 0.06, 1.94, z, 6.5, "w3_marble", top="w3_marble_top")
            slab(b, -0.97, 0.97, 0.03, 1.97, 6.22, 6.32, "w3_gold")

    S_TOP = {"w3_post_low": 3.6, "w3_post_high": 5.6}

    def b3_post_low(S, rng):
        post3(S, rng, 3.0, "ball", 1.5, None, belt=False)

    def b3_post_high(S, rng):
        post3(S, rng, 5.0, "ball", 1.85, 2.35)

    def b3_gate_post(S, rng):
        post3(S, rng, 5.8, "flat", 2.3, 2.35)

    def crown(b, cx, z0, w, h, y0, y1):
        """a gold crown silhouette (three points) extruded across the wall, with a blue band"""
        hw = w / 2
        prof = [(cx - hw, z0), (cx + hw, z0), (cx + hw, z0 + h), (cx + hw * 0.5, z0 + h * 0.55), (cx, z0 + h),
                (cx - hw * 0.5, z0 + h * 0.55), (cx - hw, z0 + h)]
        b.prism_y(prof, y0, y1, "w3_gold", edge_mats=["w3_gold_dark"] + ["w3_gold"] * 6, cap="w3_gold")
        for y, N in ((y0 - 0.01, (0, -1, 0)), (y1 + 0.01, (0, 1, 0))):
            plate(b, [(cx - hw * 0.8, y, z0 + h * 0.12), (cx + hw * 0.8, y, z0 + h * 0.12),
                      (cx + hw * 0.8, y, z0 + h * 0.3), (cx - hw * 0.8, y, z0 + h * 0.3)], N, "w3_blue")

    def b3_arch(S, rng):
        b = S.add("Base")
        T, o, span, ZC = 2.0, 4.0, 6.0, 8.62

        def under(t):
            return (-o + 2 * o * t, 7.5 + 0.9 * math.sin(math.pi * t))

        def ext(t):
            return (-span + 2 * span * t, ZC)
        for s in (-1, 1):                                        # legs
            prof = [(-span, 6.5), (-o, 6.5), (-o, 7.5), (-span, ZC)]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.02, T - 0.02, "w3_marble_b")
            for y, N in ((0.0, (0, -1, 0)), (T, (0, 1, 0))):      # blue diamond inlay on each leg face
                cx = s * 5.05
                plate(b, [(cx, y, 6.95), (cx + 0.4, y, 7.45), (cx, y, 7.95), (cx - 0.4, y, 7.45)], N, "w3_blue")
        n = 7
        for i in range(n):
            if i == n // 2:
                continue                                         # the shield keystone fills this slot
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            b.prism_y([u0, u1, e1, e0], 0.08, T - 0.08, "w3_marble" if i % 2 == 0 else "w3_marble_top")
            for y, N in ((0.07, (0, -1, 0)), (T - 0.07, (0, 1, 0))):   # gold intrados line
                plate(b, [(u0[0], y, u0[1]), (u1[0], y, u1[1]), (u1[0], y, u1[1] + 0.15), (u0[0], y, u0[1] + 0.15)],
                      N, "w3_gold")
        prof = [(0.0, ZC), (T, ZC), (T, ZC + 0.12), (T - 0.08, ZC + 0.2), (T - 0.08, ZC + 0.27), (0.08, ZC + 0.27),
                (0.08, ZC + 0.2), (0.0, ZC + 0.12)]
        edge = ["w3_marble_b", "w3_gold", "w3_marble", "w3_marble", "w3_marble_top", "w3_marble", "w3_marble", "w3_gold"]
        for x0, x1 in ((-span, -0.86), (0.86, span)):            # cornice, split for the shield
            b.prism_x(prof, x0, x1, "w3_marble", edge_mats=edge, cap="w3_marble")
        shield = [(0.0, 8.02), (0.58, 8.36), (0.86, ZC), (0.86, 9.18), (-0.86, 9.18), (-0.86, ZC), (-0.58, 8.36)]
        b.prism_y(shield, 0.02, T - 0.02, "w3_blue", edge_mats=["w3_gold"] * 7, cap="w3_blue")
        for y, N in ((0.0, (0, -1, 0)), (T, (0, 1, 0))):         # gold chevron on the shield
            plate(b, [(-0.5, y, 8.95), (0.0, y, 8.55), (0.5, y, 8.95), (0.0, y, 8.75)], N, "w3_gold")
        crown(b, 0.0, 9.18, 0.9, 0.32, 0.55, T - 0.55)            # small crown on the shield (9.5)
        for s in (-1, 1):                                        # crowns over the gate posts (9.5)
            crown(b, s * 5.0, ZC + 0.27, 1.4, 9.5 - ZC - 0.27, 0.45, T - 0.45)

    def b3_lantern(S, rng):
        E.lantern_common(S, "w3_gold", "w3_blue_dark", "lit")


def v3_config():
    cfg = {"set": "walls_v3", "short": "w3", "tier": "royal_marble", "tierName": "Royal Marble",
           "generator": "art/blender/hac_walls_v3.py", "colours": V3_COLOURS, "glass": "lit",
           "mount_y": MOUNT_Y, "light": (0.0, 0.95, -1.06), "evid": "B75_v3",
           "arch_note": ("origin at ground under the middle of the opening on the inner face line; legs sit on both "
                         "gate post caps (y 6.5); underside 7.5 at the posts, 8.02 under the shield keystone; gold "
                         "crowns over the posts and on the shield reach 9.5")}
    if E.IN_BLENDER:
        cfg["build"] = {"bay_low": b3_bay_low, "bay_high": b3_bay_high, "post_low": b3_post_low,
                        "post_high": b3_post_high, "gate_post": b3_gate_post, "arch": b3_arch, "lantern": b3_lantern}
    return cfg


TIER_SETS = [("walls_v1", "manifest.json"), ("walls_v2", "walls_v2_manifest.json"),
             ("walls_v3", "walls_v3_manifest.json")]

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if E.IN_BLENDER and argv[:1] == ["tiers"]:
        E.configure(v3_config())
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
        out = E.render_tiers(TIER_SETS, os.path.join(E.EVID, "B75_tiers_sheet.png"),
                             os.path.join(E.SCRATCH, "tiers"))
        print("[walls] tiers sheet", out)
    else:
        E.cli(v3_config)
