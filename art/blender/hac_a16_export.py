"""A16 (M10): run a theme generator's `all` export WITHOUT touching studio/ or the older evidence folders.

  blender --background --factory-startup --python art/blender/hac_a16_export.py -- <set> <scratch_dir>

Imports hac_<set>_v1 as a module, points its EVID (renders) and LUAU (studio/<Set>Manifest.luau copy) at
<scratch_dir>, then calls its own main("all"): the export, converter, manifest.json and .blend are the generator's
own code, unchanged. The lead copies <scratch_dir>/<Set>Manifest.luau into studio/ only if a re-import is wanted.
"""
import os, sys, importlib, json

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
argv = sys.argv[sys.argv.index("--") + 1:]
SET, SCRATCH = argv[0], argv[1]
os.makedirs(SCRATCH, exist_ok=True)
mod = importlib.import_module("hac_%s_v1" % SET)
mod.EVID = SCRATCH
mod.LUAU = os.path.join(SCRATCH, os.path.basename(mod.LUAU))
mod.K.EVID = SCRATCH
res = mod.main("all")
print("[a16_export] RESULT", json.dumps(res, default=str)[:2000])
