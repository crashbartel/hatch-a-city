"""Hatch a City - Cyberpunk M14 wave 3 add-ons (worker AD2; contract docs/M14_PART4_CONTRACT.md 5d, plan
docs/m14/D5_detail_and_motion_two_list.md). Report: docs/m14/AD2_addon_art_cyberpunk_artdeco.md.

ADDS pieces to shipped v1 buildings; never re-exports or changes a v1 mesh or the palette.
  marks      M14_Mark on cy_data_spire, cy_skybridge_block, cy_synth_club (Legendary), cy_arcology_core (Mythic)
  detail     cy_synth_club (ceiling 304 = D5 2.2 target 380 - 20 %)
  movers     Motion/DroneRing (cy_arcology_core; lit, lit_cyan)
Pipeline: imports art/blender/hac_cyberpunk_v1.py READ-ONLY (palette + kit re-pointing; the reference geometry is the
SHIPPED v1 OBJ), engine art/blender/hac_m14d_ad2_common.py.
Output: art/export/cyberpunk_m14d/ (obj, fbx, rbxmesh, manifest.json hac-addon-m14/1, v1_guard_sha256.json),
studio/CyberpunkManifestM14D.luau, evidence/2026-11-20/m14/AD2/AD2_cyberpunk_*.png.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_cyberpunk_m14d.py -- <stats | probe | lineup | all>
Plain Python 3:
  python art/blender/hac_cyberpunk_m14d.py --check
"""
import os, sys, json, math

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_cyberpunk_v1 as V1        # noqa: E402  read-only (re-points the shared kit to the cyberpunk palette)
import hac_m14d_ad2_common as E      # noqa: E402
K = V1.K

THEME, SET = "cyberpunk", "cyberpunk_m14d"
LUAU = os.path.join(PROJ, "studio", "CyberpunkManifestM14D.luau")
GENERATOR = "art/blender/hac_cyberpunk_m14d.py"
IDS = {"cy_data_spire": "Legendary", "cy_skybridge_block": "Legendary", "cy_synth_club": "Legendary",
       "cy_arcology_core": "Mythic"}
NAMES = {b[0]: b[1] for b in V1.BUILDINGS}
DETAIL_CEILING = {"cy_synth_club": 304}
MOTION_TARGET = {("cy_arcology_core", "DroneRing"): 96}
RADIUS = {("cy_arcology_core", "DroneRing"): 1.6}
GOLD, METAL = "cy_yellow", "cy_cyan_dark"

try:
    import bpy
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    G = V1.G

    def synth_club(e):
        bid = "cy_synth_club"
        d = e.piece(bid, "Detail", "Base")
        HY0 = -3.0
        # back stair tower (slate, indigo cap slab with a cyan edge, cyan-framed door, two dark slot windows)
        x0, x1, y0 = 1.5, 2.6, -3.5
        d.bounds(x0, x1, y0, HY0, G, 6.0, "cy_slate")
        d.bounds(x0 - 0.06, x1 + 0.06, y0 - 0.06, HY0, 6.0, 6.18, "cy_indigo")
        d.bounds(x0 - 0.08, x1 + 0.08, y0 - 0.08, HY0, 6.05, 6.13, "cy_cyan")
        d.bounds(1.75, 2.35, y0 - 0.04, y0, G, G + 1.8, "cy_cyan")
        for z in (3.0, 4.6):
            d.bounds(1.85, 2.25, y0 - 0.03, y0, z, z + 0.7, "cy_glass")
        # ribbed vent stack (steel, three cyan_dark ribs, a magenta cap)
        vx, vy = -2.35, -3.3
        d.cyl((vx, vy, G), 0.2, 6.3, "cy_steel", sides=6)
        for z in (1.6, 3.4, 5.2):
            d.cyl((vx, vy, z), 0.26, 0.12, "cy_cyan_dark", sides=6)
        d.cyl((vx, vy, G + 6.3), 0.27, 0.14, "cy_magenta", sides=6)
        # cable runs along the back wall between the vent stack and the stair tower
        for z in (3.95, 4.15):
            d.bounds(vx + 0.2, x0, -3.06, -3.0, z, z + 0.05, "cy_charcoal")
        d.bounds(0.6, 0.65, -3.06, -3.0, 2.2, 4.2, "cy_charcoal")
        # rooftop water tank on the hall roof's right ledge (seen from the front-right)
        tx, ty, tz = -2.8, -1.6, 5.3
        d.cyl((tx, ty, tz), 0.16, 0.25, "cy_steel", sides=4, rot=45)
        d.cyl((tx, ty, tz + 0.25), 0.28, 0.55, "cy_navy", sides=6)
        d.cyl((tx, ty, tz + 0.42), 0.3, 0.08, "cy_cyan", sides=6)
        d.cone((tx, ty, tz + 0.8), 0.3, 0.2, "cy_indigo", sides=6)
        # magenta strip along the back eaves, under the hall's roof slab (stage1, lit_pink)
        lt = e.piece(bid, "DetailLights", "stage1_lights")
        lt.bounds(-2.15, 1.45, -3.07, -3.0, 4.78, 4.9, "lit_pink")
        lt.bounds(2.65, 2.95, -3.07, -3.0, 4.78, 4.9, "lit_pink")

    def arcology(e):
        bid = "cy_arcology_core"
        CY = -1.25
        piv = (0.0, CY, 16.3)
        # round 2 (5e ruling 11): geometry unchanged, period 20 -> 23 s (MC2 sets LAYER2; the manifest says the same)
        m = e.mover(bid, "DroneRing", piv, {"spin": 1}, 23.0)
        E.tri_ring(m, piv, 1.25, 1.31, 0.06, 12, "lit_cyan")
        for k in range(3):
            a = math.radians(90 + 120 * k)
            c = Vector(piv) + Vector((math.cos(a), math.sin(a), 0.0)) * 1.29
            E.octa(m, tuple(c), 0.14, "lit_cyan", sz=(1.0, 1.0, 0.8), R=K.rot_xyz(z=math.degrees(a)))

    def declare(e):
        for bid, at in MARK_AT.items():
            e.mark(bid, at)
        synth_club(e)
        arcology(e)

    MARK_AT = {
        "cy_data_spire": (-1.12, -0.03, 11.36),        # halo deck, front-right, beside the spire cone
        "cy_skybridge_block": (-3.1, 0.8, 12.6),       # tall tower roof, front-right corner
        "cy_synth_club": (-1.2, -0.55, 9.98),          # top tier roof, front-right corner
        "cy_arcology_core": (0.0, 0.8, 14.4),          # halo deck, front centre (the fins stand on the diagonals)
    }

    CFG = dict(theme=THEME, set=SET, V1=V1, K=K, gold=GOLD, metal=METAL, ids=IDS, names=NAMES,
               detail_ceiling=DETAIL_CEILING, motion_target=MOTION_TARGET, radius=RADIUS, luau=LUAU,
               generator=GENERATOR, declare=declare,
               exceptions={}, changed_movers=(),      # round 2: the Cyberpunk marks passed and do not move
               lineup=dict(elev=28.0, rz=32.0, zc=10.2, spacing=9.6, res=(2200, 1800)))

    def main(mode):
        ref = json.load(open(E.BASELINE, encoding="utf-8"))[THEME]
        E.guard_assert(THEME, ref, "before")
        eng = E.Engine(CFG)
        eng.setup()
        eng.build()
        res, ok = eng.check_all()
        for bid in IDS:
            print("[AD2 cyberpunk] mark gap %-20s %.3f" % (bid, eng.mark_gap(bid)))
        if mode == "probe":
            eng.renders(which=("marks", "movers", "detail"))
        if mode == "all":
            assert ok, "a check failed"
            eng.export_all()
            eng.convert(res)
            with open(os.path.join(eng.export, "v1_guard_sha256.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(ref, fh, indent=1)
                fh.write("\n")
            eng.renders(which=("lineup", "marks", "movers"))      # round 2: detail is unchanged (no new sheet)
        if mode == "lineup":
            eng.renders(which=("lineup",))
        E.guard_assert(THEME, ref, "after")
        return ok


def check():
    return E.check(THEME, SET, LUAU, IDS, DETAIL_CEILING, MOTION_TARGET, RADIUS, K)


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        print("[AD2 cyberpunk] RESULT ok=%s" % main(_argv[0] if _argv else "all"))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
