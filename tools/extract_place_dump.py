"""Rebuild a .rbxm that Studio printed to its log as base64 lines (see checkpoints/*/HOW_TO_RESTORE.md).
Usage: python tools/extract_place_dump.py <TAG> <out.rbxm> [logfile]"""
import base64, glob, os, re, sys
tag, out = sys.argv[1], sys.argv[2]
logs = [sys.argv[3]] if len(sys.argv) > 3 else sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Roblox\logs\*Studio*.log")), key=os.path.getmtime, reverse=True)[:8]
for log in logs:
    text = open(log, "r", encoding="utf-8", errors="replace").read()
    m = re.search(tag + r" BEGIN (\d+) (\d+) (\d+)", text)
    if not m:
        continue
    n, b64len, rawlen = map(int, m.groups())
    chunks = {}
    for mm in re.finditer(tag + r" (\d+) ([A-Za-z0-9+/=]+)", text):
        chunks[int(mm.group(1))] = mm.group(2)
    missing = [i for i in range(1, n + 1) if i not in chunks]
    if missing:
        sys.exit(f"{log}: missing chunks {missing[:10]} of {n}")
    s = "".join(chunks[i] for i in range(1, n + 1))
    assert len(s) == b64len, (len(s), b64len)
    data = base64.b64decode(s)
    assert len(data) == rawlen, (len(data), rawlen)
    assert data[:8] == b"<roblox!", data[:8]
    open(out, "wb").write(data)
    print(f"wrote {out}: {len(data)} bytes from {os.path.basename(log)} ({n} chunks)")
    break
else:
    sys.exit("tag not found in recent Studio logs")
