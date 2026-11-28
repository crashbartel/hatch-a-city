"""M14 S1: the scrolling surface of the shared street's moving lanes (src/server/RoadLanes.luau, src/client/RoadCue.luau).

One tile = 8 studs along the lane (U, direction of travel = +U) x 12 studs across it (V, the lane width), 32 px / stud.
A soft rounded chevron pointing +U in the middle of the lane; pure white RGB everywhere (no dark fringe when the
texture is filtered), only the alpha draws. Brightness and tint are set in code (Texture.Transparency / Color3).
Run: python art/export/roadlane_v1/make_roadlane_v1.py  ->  rl_lane_chevron_v1.png next to this script.
"""
import math, os
from PIL import Image, ImageDraw

PX = 32  # px per stud
U, V = 8, 12  # tile studs
SS = 4  # supersampling
W, H = U * PX * SS, V * PX * SS


def s(x):
    return x * PX * SS


def main():
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    apex_u, back_u, half_v, stroke = 5.4, 2.6, 3.3, 0.9  # studs
    cv = V / 2
    pts = [(back_u, cv - half_v), (apex_u, cv), (back_u, cv + half_v)]
    for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
        d.line([(s(u0), s(v0)), (s(u1), s(v1))], fill=255, width=int(s(stroke)))
    r = s(stroke) / 2
    for u, v in pts:  # round caps and the rounded apex
        d.ellipse([s(u) - r, s(v) - r, s(u) + r, s(v) + r], fill=255)
    a = a.resize((U * PX, V * PX), Image.LANCZOS)
    img = Image.merge("RGBA", (Image.new("L", a.size, 255),) * 3 + (a,))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rl_lane_chevron_v1.png")
    img.save(out, optimize=True)
    print(out, img.size)


if __name__ == "__main__":
    main()
