"""Hatch a City - M14 Part 4 wave 3 ADD-ON art for the shipped Christmas set (worker AD5).
Report: docs/m14/AD5_addon_art_void_christmas.md. Plan: docs/m14/D5_detail_and_motion_two_list.md 2.3.

Christmas has one building on sale at Legendary or above, xm_grand_lodge (Evergreen Lodge, Legendary): it gets the
rarity mark `M14_Mark` (group Base) only: the shared recipe (AD1's markShapes at the director's doubled size, 1.2
studs tall), gold orb `xm_gold` on a `metal` spindle (round 2; round 1 used xm_red), on the A-frame's front gable apex (the building's top is the
star-topped pine, a finial: never stacked on it). No movers (Christmas has no Mythic / Celestial, D5 3.2).

The engine (mark builder, export, clearance / box / hash checks, renders) is art/blender/hac_void_m14d.py, imported
read-only. Nothing in art/export/christmas_v1 is written; --check asserts it byte-identical to the recorded hashes.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_christmas_m14d.py -- <stats | export | renders | all>
  (renders / all draw the Void and Christmas buildings together: the eight-building line-up and sheets)
Plain Python 3:
  python art/blender/hac_christmas_m14d.py --check
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_void_m14d as E          # noqa: E402  (engine + the Void config, read-only)

XMAS = {
    "theme": "christmas", "set": "christmas_m14d",
    "export": os.path.join(E.EXPORT_ROOT, "christmas_m14d"),
    "luau": os.path.join(E.PROJ, "studio", "ChristmasManifestM14D.luau"),
    "prefix": "rbxasset://HAC/christmas_m14d/",
    "generator": "art/blender/hac_christmas_m14d.py + art/blender/hac_void_m14d.py (engine, read-only)",
    "shipped_dirs": ["art/export/christmas_v1"],
    # round 2 (contract 5e ruling 2): the spindle takes `metal` (4C505B), the darkest metal of the Christmas palette
    # and AD1's own near-black mark metal, instead of xm_red; the Lodge's seat passed (RA5) and does not move
    "gold": "xm_gold", "metal": "metal",
    "buildings": [
        {"id": "xm_grand_lodge", "name": "Evergreen Lodge", "rarity": "Legendary", "tris_v1": 2120,
         "manifest": "christmas_v1/manifest.json", "kind": "buildings", "key": "xm_grand_lodge",
         "rbxdir": "christmas_v1",
         # the A-frame's ridge at its front (glass gable) end; the top (13.65) is the pine's star
         "mark": {"at": (-0.55, 2.2), "view_az": -30.0, "view_dist": 7.0}},
    ],
}
for _b in XMAS["buildings"]:
    _m = json.load(open(os.path.join(E.EXPORT_ROOT, _b["manifest"]), encoding="utf-8"))
    _e = _m[_b["kind"]][_b["key"]]
    _b["box"] = (_e["bbox"][0], _e["bbox"][1])
    assert _e["tris"] == _b["tris_v1"], (_b["id"], _e["tris"])


if __name__ == "__main__":
    if E.IN_BLENDER:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        mode = argv[0] if argv else "stats"
        if mode in ("renders", "all"):
            if mode == "all":
                E.main([XMAS], "export")
            E.main([E.VOID, XMAS], "renders")
        else:
            E.main([XMAS], mode)
    elif "--check" in sys.argv:
        E.check(XMAS)
    else:
        print(__doc__)
