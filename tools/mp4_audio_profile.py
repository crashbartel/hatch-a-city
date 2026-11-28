"""Print the AAC frame-size profile of an .mp4 (stdlib only): a rough "is there sound, and when" check for evidence
clips, since nobody can listen in an agent session. Silent AAC frames are tiny; frames with sound are larger.
usage: python tools/mp4_audio_profile.py clip.mp4"""
import struct, sys

def atoms(b, start, end):
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", b[i:i + 8]); hdr = 8
        if size == 1:
            size = struct.unpack(">Q", b[i + 8:i + 16])[0]; hdr = 16
        if size < 8:
            break
        yield typ, i + hdr, i + size
        i += size

def tracks(b, start, end, out, cur=None):
    for typ, s, e in atoms(b, start, end):
        if typ == b"trak":
            cur = {}; out.append(cur); tracks(b, s, e, out, cur)
        elif typ in (b"moov", b"mdia", b"minf", b"stbl"):
            tracks(b, s, e, out, cur)
        elif typ == b"hdlr" and cur is not None:
            cur["kind"] = b[s + 8:s + 12].decode()
        elif typ == b"mdhd" and cur is not None:
            cur["timescale"] = struct.unpack(">I", b[s + 12:s + 16] if b[s] == 0 else b[s + 20:s + 24])[0]
        elif typ == b"stsz" and cur is not None:
            sz, n = struct.unpack(">II", b[s + 4:s + 12])
            cur["sizes"] = [sz] * n if sz else list(struct.unpack(">%dI" % n, b[s + 12:s + 12 + 4 * n]))

def main(path):
    b = open(path, "rb").read()
    out = []; tracks(b, 0, len(b), out)
    for t in out:
        if t.get("kind") != "soun":
            continue
        sizes, per = t["sizes"], 1024 / t["timescale"]
        print(f"audio: {len(sizes)} frames, {len(sizes) * per:.2f} s, min {min(sizes)} max {max(sizes)} bytes/frame")
        step = max(1, round(0.25 / per))
        for i in range(0, len(sizes), step):
            chunk = sizes[i:i + step]; avg = sum(chunk) / len(chunk)
            print(f"{i * per:6.2f}s {avg:6.0f} " + "#" * int(avg / 12))
        return
    print("no audio track")

if __name__ == "__main__":
    main(sys.argv[1])
