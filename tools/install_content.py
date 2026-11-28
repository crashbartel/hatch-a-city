"""Copy ALL local-only art into the RUNNING Roblox Studio's content/HAC folder.

Studio updates delete the old version folder (and with it content/HAC), so every rbxasset://HAC/... mesh, texture and
icon vanishes until this is re-run. Run after any Studio update, and after new art is exported:
    python tools/install_content.py            (then: python tools/sync.py --icons)
Layout produced (flat folders, as the Import*.luau recipes expect):
    HAC/meshes, HAC/meshes_split            <- art/export/rbxmesh, rbxmesh_split (classic set)
    HAC/eggs_v2, HAC/eggs_v2_split          <- art/export/eggs_v2/rbxmesh (+ palettes), rbxmesh_split
    HAC/<set>/                              <- art/export/<set>/**/rbxmesh/*.mesh + palette / tex PNGs (every other set)
    HAC/UIPackPlus.rbxm                     <- ui_inputs/UIPackPlus.rbxm
    HAC/audio/<set>/                        <- art/audio/<set>/*.wav|*.ogg (original synthesised cues, tools/synth_sfx.py)
"""
import glob, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORT = os.path.join(ROOT, "art", "export")


def content_dir() -> str:
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process RobloxStudioBeta | Select-Object -First 1).Path"],
                         capture_output=True, text=True).stdout.strip()
    if not out:
        sys.exit("Roblox Studio is not running")
    return os.path.join(os.path.dirname(out), "content", "HAC")


def copy_all(files, dest):
    os.makedirs(dest, exist_ok=True)
    seen = {}
    for f in files:
        name = os.path.basename(f)
        if name in seen and os.path.getsize(seen[name]) != os.path.getsize(f):
            print(f"  WARN name collision {name}: {seen[name]} vs {f}")
        seen[name] = f
        shutil.copy2(f, os.path.join(dest, name))
    return len(seen)


def main():
    c = content_dir()
    os.makedirs(c, exist_ok=True)
    report = []
    report.append(("meshes", copy_all(glob.glob(os.path.join(EXPORT, "rbxmesh", "*.mesh")), os.path.join(c, "meshes"))))
    report.append(("meshes_split", copy_all(glob.glob(os.path.join(EXPORT, "rbxmesh_split", "*.mesh")), os.path.join(c, "meshes_split"))))
    for d in sorted(os.listdir(EXPORT)):
        p = os.path.join(EXPORT, d)
        if not os.path.isdir(p) or d in ("rbxmesh", "rbxmesh_split"):
            continue
        meshes, split, pngs = [], [], []
        for dirpath, _, names in os.walk(p):
            base = os.path.basename(dirpath)
            parts = os.path.relpath(dirpath, p).replace("\\", "/").split("/")
            if any(x in ("obj", "fbx", "renders", "preview") for x in parts):
                continue
            for n in names:
                full = os.path.join(dirpath, n)
                if n.endswith(".mesh"):
                    (split if base == "rbxmesh_split" else meshes).append(full)
                elif n.endswith(".png"):
                    pngs.append(full)
        if meshes or pngs:
            report.append((d, copy_all(meshes + pngs, os.path.join(c, d))))
        if split:
            report.append((d + "_split", copy_all(split, os.path.join(c, d + "_split"))))
    for p in sorted(glob.glob(os.path.join(ROOT, "art", "audio", "*", ""))):
        sounds = glob.glob(os.path.join(p, "*.wav")) + glob.glob(os.path.join(p, "*.ogg"))
        if sounds:
            name = os.path.basename(os.path.dirname(p))
            report.append(("audio/" + name, copy_all(sounds, os.path.join(c, "audio", name))))
    ui = os.path.join(ROOT, "ui_inputs", "UIPackPlus.rbxm")
    if os.path.exists(ui):
        shutil.copy2(ui, os.path.join(c, "UIPackPlus.rbxm"))
        report.append(("UIPackPlus.rbxm", 1))
    print("content:", c)
    for name, n in report:
        print(f"  {name}: {n} files")


if __name__ == "__main__":
    main()
