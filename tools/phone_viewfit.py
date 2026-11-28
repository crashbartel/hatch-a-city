# Port of the computed Build view fit in src/shared/Land.luau (Land.placingBar, Land.freeRects, Land.fitInRect via
# Land.fitView, Land.planView) and of the LandSpec "phone build view" block. Pure maths, stdlib only.
# Grid mode A: 8-stud cells, HALF 32, pitch 56 (steepened up to 64 in 4-degree steps when the whole land is too small),
# FieldOfView 55. Run: python tools/phone_viewfit.py   (exit code 0 = every case passes). Worker 05, free-build pass.
import math, sys

CELL, HALF = 8, 32
BASE_PITCH = 56.0
FOV = 55.0
TALLEST = 27
LAND = [(0, 7, 0, 7), (0, 7, -2, 7), (0, 7, -4, 7), (-1, 8, -4, 7), (-1, 8, -7, 7)]
VIEW_FIT = dict(MIN_CELL_PX=34.0, PAD=8.0, MARGIN=8.0, MAX_PITCH=64.0, PITCH_STEP=4.0, NEAR=4.0, MIN_WINDOW=3)
BAR = dict(gemW=59, gemH=77, placeW=130, placeH=59, gap=12, rowGap=8, edge=8)

def stud_rect(b):
    x0, x1, z0, z1 = b
    return (x0 * CELL - HALF, (x1 + 1) * CELL - HALF, z0 * CELL - HALF, (z1 + 1) * CELL - HALF)

def ui_scale(sw, sh):  # UI.scale() measured on the HUD root (= the safe area)
    d = (390, 844) if sh > sw else (844, 390)
    return min(max(min(sw / d[0], sh / d[1]), 1.0), 1.6)

def placing_bar(w, h, ins, scale):  # == Land.placingBar
    bw = max(2 * BAR["gemW"] + BAR["gap"], BAR["placeW"])
    bh = 2 * BAR["gemH"] + 2 * BAR["rowGap"] + BAR["placeH"]
    x1 = w - ins[2] - BAR["edge"]; y1 = h - ins[3] - BAR["edge"]
    return (x1 - bw * scale, y1 - bh * scale, x1, y1)

def legacy_row_bar(w, h, ins, scale, width):  # the old single row (343 placing / 414 moving), bottom centre
    L, T, R, B = ins
    sw = w - L - R
    x0 = L + (sw - width * scale) / 2
    y1 = h - B - 8
    return (x0, y1 - 77 * scale, x0 + width * scale, y1)

def project(cam, P, w, h):  # == Land._project with the camera's own fov
    (cx, cy, cz), (tx, ty, tz), fov = cam
    fx, fy, fz = tx - cx, ty - cy, tz - cz
    fl = math.sqrt(fx * fx + fy * fy + fz * fz); fx, fy, fz = fx / fl, fy / fl, fz / fl
    rx, rz = -fz, fx; rl = math.hypot(rx, rz); rx, rz = rx / rl, rz / rl
    ux, uy, uz = -rz * fy, rz * fx - rx * fz, rx * fy
    dx, dy, dz = P[0] - cx, 0 - cy, P[1] - cz
    depth = dx * fx + dy * fy + dz * fz
    if depth <= 1: return None
    xr = dx * rx + dz * rz; yu = dx * ux + dy * uy + dz * uz
    t = math.tan(math.radians(fov / 2)); a = w / h
    return (w / 2 * (1 + xr / depth / (t * a)), h / 2 * (1 - yu / depth / t))

def free_rects(w, h, ins, bar):  # == Land.freeRects
    P, M = VIEW_FIT["PAD"], VIEW_FIT["MARGIN"]
    s = (ins[0] + P, ins[1] + P, w - ins[2] - P, h - ins[3] - P)
    out = []
    def add(r):
        if r[2] - r[0] > 40 and r[3] - r[1] > 40: out.append(r)
    if bar is None:
        add(s); return out
    add((s[0], s[1], s[2], min(s[3], bar[1] - M)))
    add((s[0], max(s[1], bar[3] + M), s[2], s[3]))
    add((s[0], s[1], min(s[2], bar[0] - M), s[3]))
    add((max(s[0], bar[2] + M), s[1], s[2], s[3]))
    return out

def fit_in_rect(rect, free, w, h, fov, pitch):  # == fitInRect (closed form)
    p = math.radians(pitch)
    fy, fz = -math.sin(p), -math.cos(p)
    uy, uz = math.cos(p), -math.sin(p)
    t = math.tan(math.radians(fov / 2)); asp = w / h
    kx0, kx1 = (2 * free[0] / w - 1) * t * asp, (2 * free[2] / w - 1) * t * asp
    kyl, kyh = (1 - 2 * free[3] / h) * t, (1 - 2 * free[1] / h) * t
    if not (kx1 > kx0 and kyh > kyl): return None
    R, U, D = [], [], []
    for px in (rect[0], rect[1]):
        for pz in (rect[2], rect[3]):
            R.append(px); U.append(pz * uz); D.append(pz * fz)
    c = math.inf
    for i in range(4):
        c = min(c, D[i] - VIEW_FIT["NEAR"])
        for j in range(4):
            c = min(c, (R[j] - R[i] - kx0 * D[j] + kx1 * D[i]) / (kx1 - kx0))
            c = min(c, (U[j] - U[i] - kyl * D[j] + kyh * D[i]) / (kyh - kyl))
    alo, ahi, blo, bhi = -math.inf, math.inf, -math.inf, math.inf
    for i in range(4):
        d = D[i] - c
        alo = max(alo, R[i] - kx1 * d); ahi = min(ahi, R[i] - kx0 * d)
        blo = max(blo, U[i] - kyh * d); bhi = min(bhi, U[i] - kyl * d)
    a, b = (alo + ahi) / 2, (blo + bhi) / 2
    cx, cy, cz = a, b * uy + c * fy, b * uz + c * fz
    if not (cy > 1): return None
    s = -cy / fy
    return ((cx, cy, cz), (cx, 0.0, cz + fz * s), fov)

def row_cell_px(cam, z, xmid, w, h):  # == rowCellPx
    x0 = xmid * CELL - HALF; z0 = z * CELL - HALF
    p = [project(cam, (xx, zz), w, h) for xx in (x0, x0 + CELL) for zz in (z0, z0 + CELL)]
    if any(q is None for q in p): return 0.0
    cw = min(abs(p[2][0] - p[0][0]), abs(p[3][0] - p[1][0])); ch = min(abs(p[1][1] - p[0][1]), abs(p[3][1] - p[2][1]))
    return math.sqrt(cw * ch)

def fit_free(rect_b, frees, w, h, fov, pitch):
    best = None
    for fr in frees:
        cam = fit_in_rect(stud_rect(rect_b), fr, w, h, fov, pitch)
        if cam is None: continue
        px = row_cell_px(cam, rect_b[2], (rect_b[0] + rect_b[1]) // 2, w, h)
        if best is None or px > best["cellPx"] + 1e-9:
            best = dict(cam=cam, free=fr, cellPx=px, pitch=pitch)
    return best

def pitches(base):
    out = []; p = base
    while p <= VIEW_FIT["MAX_PITCH"] + 1e-9:
        out.append(p); p += VIEW_FIT["PITCH_STEP"]
    return out

def fit_best(view, b):  # == fitBest: the shallowest pitch that reaches MIN_CELL_PX, else the steepest
    frees = free_rects(view["w"], view["h"], view["insets"], view["bar"])
    best = None
    for p in pitches(view["pitch"]):
        r = fit_free(b, frees, view["w"], view["h"], view["fov"], p)
        if r is None: continue
        best = r
        if r["cellPx"] >= VIEW_FIT["MIN_CELL_PX"]: break
    return best

DIMS = {}
def follow_dims(view, nx, nz, free, pitch):
    key = (view["w"], view["h"], free, view["fov"], pitch, nx, nz)
    if key in DIMS: return DIMS[key]
    mw = VIEW_FIT["MIN_WINDOW"]
    best = None
    for cols in range(nx, min(mw, nx) - 1, -1):
        for rows in range(nz, min(mw, nz) - 1, -1):
            wb = (0, cols - 1, 0, rows - 1)
            cam = fit_in_rect(stud_rect(wb), free, view["w"], view["h"], view["fov"], pitch)
            if cam is None: continue
            px = row_cell_px(cam, 0, (cols - 1) // 2, view["w"], view["h"])
            ok = px >= VIEW_FIT["MIN_CELL_PX"]
            key2 = (1 if ok else 0, cols * rows if ok else px, px)
            if best is None or key2 > best[0]:
                best = (key2, cols, rows)
    DIMS[key] = (best[1], best[2]) if best else (min(mw, nx), min(mw, nz))
    return DIMS[key]

def span(lo, hi, n, c):
    if hi - lo + 1 <= n: return lo, hi
    a = min(max(c - (n - 1) // 2, lo), hi - n + 1)
    return a, a + n - 1

def plan_view(view, b, fx, fz, cur=None):  # == Land.planView
    full = fit_best(view, b)
    if full is None: return None
    if full["cellPx"] >= VIEW_FIT["MIN_CELL_PX"]:
        full["mode"] = "fit"; full["bounds"] = b; return full
    nx, nz = b[1] - b[0] + 1, b[3] - b[2] + 1
    pitch = full["pitch"]
    cols, rows = follow_dims(view, nx, nz, full["free"], pitch)
    fx = min(max(fx, b[0]), b[1]); fz = min(max(fz, b[2]), b[3])
    keep = False
    if cur is not None and cur[1] - cur[0] + 1 == cols and cur[3] - cur[2] + 1 == rows and \
            cur[0] >= b[0] and cur[1] <= b[1] and cur[2] >= b[2] and cur[3] <= b[3]:
        keep = (cur[0] <= fx <= cur[1] and cur[2] <= fz <= cur[3]
                and (fx > cur[0] or cur[0] == b[0]) and (fx < cur[1] or cur[1] == b[1])
                and (fz > cur[2] or cur[2] == b[2]) and (fz < cur[3] or cur[3] == b[3]))
    if keep:
        wb = cur
    else:
        x0, x1 = span(b[0], b[1], cols, fx); z0, z1 = span(b[2], b[3], rows, fz)
        wb = (x0, x1, z0, z1)
    cam = fit_in_rect(stud_rect(wb), full["free"], view["w"], view["h"], view["fov"], pitch)
    px = row_cell_px(cam, wb[2], (wb[0] + wb[1]) // 2, view["w"], view["h"])
    return dict(mode="follow", cam=cam, free=full["free"], cellPx=px, pitch=pitch, bounds=wb, window=wb)

def inside(s, fr, bar):
    eps = 1e-6
    if s is None: return False
    if not (fr[0] - eps <= s[0] <= fr[2] + eps and fr[1] - eps <= s[1] <= fr[3] + eps): return False
    if bar and bar[0] < s[0] < bar[2] and bar[1] < s[1] < bar[3]: return False
    return True

def check_case(w, h, ins, bar, b):
    view = dict(w=w, h=h, insets=ins, bar=bar, fov=FOV, pitch=BASE_PITCH)
    bad = 0; px_min = math.inf; mode = None; pitch = None; low = math.inf
    first = plan_view(view, b, b[0], b[3])
    mode = first["mode"]; pitch = first["pitch"]
    if mode == "fit":
        sr = stud_rect(b)
        for x in sr[:2]:
            for z in sr[2:]:
                if not inside(project(first["cam"], (x, z), w, h), first["free"], bar): bad += 1
        px_min = first["cellPx"]; low = first["cam"][0][1]
    else:
        cur = None
        cells = [(x, z) for z in range(b[3], b[2] - 1, -1) for x in range(b[0], b[1] + 1)]
        for fresh in (False, True):
            cur = None
            for (fx, fz) in cells:
                r = plan_view(view, b, fx, fz, None if fresh else cur)
                cur = r["window"]
                px_min = min(px_min, r["cellPx"]); low = min(low, r["cam"][0][1])
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        cx, cz = fx + dx, fz + dz
                        if not (b[0] <= cx <= b[1] and b[2] <= cz <= b[3]): continue
                        sr = stud_rect((cx, cx, cz, cz))
                        for x in sr[:2]:
                            for z in sr[2:]:
                                if not inside(project(r["cam"], (x, z), w, h), r["free"], bar): bad += 1
    return mode, pitch, px_min, bad, low, first

VIEWS = [(844, 390), (390, 844), (667, 375), (375, 667), (1024, 768), (1920, 1080)]
def cases():
    for (w, h) in VIEWS:
        for notch in (0, 44):
            ins = (notch, 0, 0, 0) if w > h else (0, notch, 0, 0)
            sc = ui_scale(w - ins[0] - ins[2], h - ins[1] - ins[3])
            bars = [("block", placing_bar(w, h, ins, sc)),
                    ("row343", legacy_row_bar(w, h, ins, sc, 343)),
                    ("row414", legacy_row_bar(w, h, ins, sc, 414))]
            for bname, bar in bars:
                for lv, b in enumerate(LAND, 1):
                    yield w, h, notch, ins, bname, bar, lv, b

def main(verbose=True):
    allok = True; table = []
    for w, h, notch, ins, bname, bar, lv, b in cases():
        mode, pitch, px, bad, low, first = check_case(w, h, ins, bar, b)
        ok = bad == 0 and low > TALLEST + 3
        allok = allok and ok
        table.append((w, h, notch, bname, lv, mode, pitch, px, low, ok, bar, first))
        if verbose:
            win = "" if mode == "fit" else f" window {first['window'][1]-first['window'][0]+1}x{first['window'][3]-first['window'][2]+1}"
            print(f"{w:4d}x{h:<4d} notch{notch:<2d} {bname:6s} L{lv} {mode:6s} pitch {pitch:4.0f} min cell {px:5.1f} px  cam y >= {low:5.1f}{win}  bar ({bar[0]:.0f},{bar[1]:.0f},{bar[2]:.0f},{bar[3]:.0f})  {'ok' if ok else 'FAIL bad=' + str(bad)}")
    print("ALL OK:", allok, "cases:", len(table))
    return allok, table

if __name__ == "__main__":
    ok, _ = main()
    sys.exit(0 if ok else 1)
