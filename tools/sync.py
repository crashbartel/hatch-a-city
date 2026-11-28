"""Pack repo scripts into one .rbxmx inside Roblox Studio's LOCAL content folder so the dev place can load
them with game:GetObjects("rbxasset://HAC/<file>") (see tools/sync_loader.luau). Nothing leaves this PC.
The repo is the single source of truth; Studio only receives copies.

Usage: python tools/sync.py            (packs everything)
       python tools/sync.py --icons    (also copies the chosen icons listed in tools/icons.txt)
"""
import glob
import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# per-tree tag so several trees (main, lanes/<name>) can sync into the shared content folder at once
TAG = os.path.basename(REPO) if os.path.basename(os.path.dirname(REPO)) == "lanes" else "main"

# (glob relative to repo, destination path inside the DataModel)
GROUPS = [
    ("src/shared/*.luau", "ReplicatedStorage/HAC/Shared"),
    ("src/client/*.luau", "ReplicatedStorage/HAC/Client"),
    ("src/server/*.luau", "ServerScriptService/HAC"),
    ("src/tests/*.luau", "ServerStorage/HAC_Tests"),
    ("studio/*.luau", "ServerStorage/HAC_Recipes"),
]
# files that must land somewhere other than their folder's default
SPECIAL = {
    "src/client/HACClient.client.luau": "StarterPlayer/StarterPlayerScripts",
}


def studio_content_dir() -> str:
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "(Get-Process RobloxStudioBeta | Select-Object -First 1).Path"],
        capture_output=True, text=True,
    ).stdout.strip()
    if not out:
        sys.exit("Roblox Studio is not running")
    return os.path.join(os.path.dirname(out), "content", "HAC")


def checksum(text: str) -> str:
    b = text.encode("utf-8")
    s = 0
    for i, byte in enumerate(b):
        s = (s + byte * (((i + 1) % 251) + 1)) % 1000000007
    return f"{len(b)} {s}"


def classify(path: str):
    base = os.path.basename(path)
    if base.endswith(".server.luau"):
        return "Script", base[: -len(".server.luau")]
    if base.endswith(".client.luau"):
        return "LocalScript", base[: -len(".client.luau")]
    return "ModuleScript", base[: -len(".luau")]


def main():
    content = studio_content_dir()
    os.makedirs(content, exist_ok=True)
    olds = glob.glob(os.path.join(content, f"sync_{TAG}_" + "[0-9]" * 6 + ".rbxmx"))
    if TAG == "main":  # old untagged packages
        olds += glob.glob(os.path.join(content, "sync_" + "[0-9]" * 6 + ".rbxmx"))
    for old in olds:
        os.remove(old)

    by_dest = {}
    for pattern, dest in GROUPS:
        for path in sorted(glob.glob(os.path.join(REPO, pattern))):
            rel = os.path.relpath(path, REPO).replace("\\", "/")
            by_dest.setdefault(SPECIAL.get(rel, dest), []).append(path)

    ref = 0
    parts = ['<roblox version="4"><Item class="Folder" referent="R0"><Properties><string name="Name">HAC_Sync</string></Properties>']
    for dest, paths in by_dest.items():
        ref += 1
        parts.append(f'<Item class="Folder" referent="R{ref}"><Properties><string name="Name">{dest}</string></Properties>')
        for path in paths:
            ref += 1
            cls, name = classify(path)
            with open(path, "r", encoding="utf-8") as f:
                src = f.read().replace("\r", "")
            print(f"{name} {checksum(src)}")
            cdata = src.replace("]]>", "]]]]><![CDATA[>")
            extra = ""
            if cls in ("Script", "LocalScript"):
                extra = '<token name="RunContext">0</token>'
            parts.append(
                f'<Item class="{cls}" referent="R{ref}"><Properties><string name="Name">{name}</string>{extra}'
                f'<ProtectedString name="Source"><![CDATA[{cdata}]]></ProtectedString></Properties></Item>'
            )
        parts.append("</Item>")
    parts.append("</Item></roblox>")

    name = f"sync_{TAG}_" + time.strftime("%H%M%S") + ".rbxmx"
    with open(os.path.join(content, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts))

    if "--icons" in sys.argv:
        listing = os.path.join(REPO, "tools", "icons.txt")
        icon_dir = os.path.join(content, "icons")
        os.makedirs(icon_dir, exist_ok=True)
        # The icon pack (and art/) lives only in the main tree; a lane reads it from there, never copies it.
        root = REPO if TAG == "main" else os.path.dirname(os.path.dirname(REPO))
        with open(listing, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                target, source = [p.strip() for p in line.split("=", 1)]
                src = os.path.join(root, "ui_inputs", "icons", source)
                if not os.path.isfile(src):
                    sys.exit(f"icons: source for {target} not found: {os.path.normpath(src)}")
                shutil.copyfile(src, os.path.join(icon_dir, target))
                print(f"icon {target}")

    print(f"URL rbxasset://HAC/{name}")


if __name__ == "__main__":
    main()
