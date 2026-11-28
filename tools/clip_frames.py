"""Frames and a contact sheet from an mp4 clip, without ffmpeg: headless Blender decodes, Pillow builds the sheet.

usage (from anywhere; standard library + Pillow + Blender 5.2):
  python tools/clip_frames.py <clip.mp4> [--times 0.5,2,3.5] [--count 12] [--cols 4] [--cellw 480]
                              [--crop x0,y0,x1,y1] [--out <sheet.jpg>] [--keep]
  --times   seconds into the clip; without it --count frames evenly spread over the whole clip
  --crop    fractions of the frame (0..1), applied to every cell (to look closer at one spot)
  --out     default: <clip>_sheet.jpg beside the clip
  --keep    keep the single frames in <clip>_frames/ (default: deleted after the sheet is written)
Prints the clip's size, frame rate, frame count and length, and the sheet's path. Each cell is labelled with its time.
Read-only for the clip. Safe to run several at once (each run has its own temp folder).
"""
import argparse, json, os, shutil, subprocess, sys, tempfile

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"

INNER = r'''
import bpy, json, sys
a = json.loads(sys.argv[sys.argv.index("--") + 1])
clip = bpy.data.movieclips.load(a["clip"])
fps = clip.fps or 30.0
n = clip.frame_duration
w, h = clip.size
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 92
sc.render.fps = max(1, round(fps))
sc.view_settings.view_transform = "Standard"  # Blender's default (AgX) washes the frames out
sc.view_settings.look = "None"
ed = sc.sequence_editor_create()
strips = ed.strips if hasattr(ed, "strips") else ed.sequences
st = strips.new_movie("clip", a["clip"], 1, 1)
sc.frame_start, sc.frame_end = 1, n
if a["times"]:
    frames = [min(n, max(1, int(round(t * fps)) + 1)) for t in a["times"]]
else:
    k = max(1, a["count"])
    frames = [min(n, max(1, int(round((i + 0.5) * n / k)) + 1)) for i in range(k)]
out = []
for f in frames:
    sc.frame_set(f)
    p = "%s/f_%06d.jpg" % (a["dir"], f)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    out.append({"frame": f, "t": (f - 1) / fps, "path": p})
json.dump({"fps": fps, "frames": n, "w": w, "h": h, "out": out}, open(a["dir"] + "/info.json", "w"))
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--times", default="")
    ap.add_argument("--count", type=int, default=12)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--cellw", type=int, default=480)
    ap.add_argument("--crop", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    clip = os.path.abspath(a.clip)
    if not os.path.isfile(clip):
        sys.exit("no such clip: " + clip)
    tmp = tempfile.mkdtemp(prefix="clipframes_")
    inner = os.path.join(tmp, "inner.py")
    with open(inner, "w", encoding="utf-8") as f:
        f.write(INNER)
    args = {"clip": clip, "dir": tmp.replace("\\", "/"), "count": a.count,
            "times": [float(t) for t in a.times.split(",") if t.strip()]}
    r = subprocess.run([BLENDER, "--background", "--factory-startup", "--python", inner, "--", json.dumps(args)],
                       capture_output=True, text=True)
    info_path = os.path.join(tmp, "info.json")
    if not os.path.isfile(info_path):
        sys.exit("Blender failed:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    info = json.load(open(info_path))
    from PIL import Image, ImageDraw
    cells = []
    for o in info["out"]:
        im = Image.open(o["path"]).convert("RGB")
        if a.crop:
            x0, y0, x1, y1 = [float(v) for v in a.crop.split(",")]
            im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
        ch = max(1, round(im.height * a.cellw / im.width))
        im = im.resize((a.cellw, ch), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        label = "%.2f s" % o["t"]
        d.rectangle((0, 0, 8 * len(label) + 8, 16), fill=(0, 0, 0))
        d.text((4, 2), label, fill=(255, 255, 255))
        cells.append(im)
    cols = max(1, min(a.cols, len(cells)))
    rows = (len(cells) + cols - 1) // cols
    cw, ch = cells[0].size
    sheet = Image.new("RGB", (cols * cw + (cols - 1) * 4, rows * ch + (rows - 1) * 4), (20, 20, 20))
    for i, im in enumerate(cells):
        sheet.paste(im, ((i % cols) * (cw + 4), (i // cols) * (ch + 4)))
    out = os.path.abspath(a.out) if a.out else os.path.splitext(clip)[0] + "_sheet.jpg"
    sheet.save(out, quality=90)
    if a.keep:
        keep = os.path.splitext(clip)[0] + "_frames"
        os.makedirs(keep, exist_ok=True)
        for o in info["out"]:
            shutil.copy2(o["path"], os.path.join(keep, os.path.basename(o["path"])))
    shutil.rmtree(tmp, ignore_errors=True)
    print("clip %dx%d, %.2f fps, %d frames, %.2f s" % (info["w"], info["h"], info["fps"], info["frames"],
                                                      info["frames"] / info["fps"]))
    print("sheet: " + out + "  (%d cells, %dx%d)" % (len(cells), sheet.width, sheet.height))


if __name__ == "__main__":
    main()
