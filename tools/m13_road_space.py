"""Hatch a City M13 Part 2 (worker S02): how much building space a player street takes, and what that does to income.
Standard library only, Python 3. Everything it prints is SIM (model output) or CODE (read from source).

Reuses S01's fitted first-hour model `tools/m13_fast_sim.py` UNCHANGED: `RoadSim` subclasses its `Sim` and only
(1) leaves road cells out of the buildable land, (2) on a land purchase, stores any building standing on a cell the
layout turns into road (one action each), (3) optionally never replaces a building when the plot is full ("keep"), and
(4) records extra measures. With layout "none" and replace mode it is the S01 model step for step (selfcheck proves it).

Commands (from the project root):
  python tools/m13_road_space.py selfcheck         layouts, footprint rule, RoadSim("none") == m13_fast_sim.Sim (same seeds)
  python tools/m13_road_space.py space             Q1, Q2, Q4: cells per land level, layouts (ASCII), frontage, long-run bound
  python tools/m13_road_space.py part1 [runs]      no roads against the Part 1 handoff's model column
  python tools/m13_road_space.py income [runs]     Q3: casual / brisk x replace / keep x layouts, paired seeds
  python tools/m13_road_space.py sens [runs]       Q5: sensitivity variants (casual)
  python tools/m13_road_space.py curve [runs]      Q6: paired income difference and minutes behind, every 5 min
"""
import math
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m13_fast_sim as F  # noqa: E402

LAND = F.LAND_BOUNDS  # Tuning.LAND bounds {x0, x1, z0, z1} per level (CODE, Tuning.luau:57-63)
LAYOUTS = ["none", "lane", "plan", "grid"]
LABEL = dict(none="no roads", lane="(b) minimal lane", plan="(a) plan street", grid="(c) generous grid")
HORIZON = 6000  # s; marks exist to 90 min (m13_fast_sim), the extra 10 min lets late rebirth 3 runs finish
BW = 0.95  # Footprint.BUILDING_SIZE (CODE, Footprint.luau:62)


def R(a, b):
    return range(a, b + 1)


def land_cells(lv):
    x0, x1, z0, z1 = LAND[lv - 1]
    return {(x, z) for x in R(x0, x1) for z in R(z0, z1)}


def row(z, xs):
    return {(x, z) for x in xs}


def col(x, zs):
    return {(x, z) for z in zs}


def layout(name, lv):
    """Road cells at land level lv (cumulative). z = 7 is the porch row, x = 3 is the lane to the porch."""
    s = set()
    if name == "plan":  # (a) plan section 7: row z = 3 across x 0..7 plus a lane x = 3, z = 4..7
        s |= row(3, R(0, 7)) | col(3, R(4, 7))
        if lv >= 2:
            s |= col(3, R(-2, 2))  # the lane runs on to the back edge (3 of these 5 cells are on start land)
        if lv >= 3:
            s |= col(3, R(-4, -3)) | row(-3, R(0, 7))  # second cross street
        if lv >= 4:
            s |= {(-1, 3), (8, 3), (-1, -3), (8, -3)}  # both cross streets reach the new side columns
        if lv >= 5:
            s |= col(3, R(-7, -5))
    elif name == "lane":  # (b) one straight lane from the porch to the back edge
        s |= col(3, R(0, 7))
        if lv >= 2:
            s |= col(3, R(-2, -1))
        if lv >= 3:
            s |= col(3, R(-4, -3))
        if lv >= 5:
            s |= col(3, R(-7, -5))
    elif name == "grid":  # (c) the lane plus a cross street every fourth row
        s |= col(3, R(0, 7)) | row(5, R(0, 7)) | row(1, R(0, 7))
        if lv >= 2:
            s |= col(3, R(-2, -1))
        if lv >= 3:
            s |= col(3, R(-4, -3)) | row(-3, R(0, 7))
        if lv >= 4:
            s |= {(x, z) for x in (-1, 8) for z in (5, 1, -3)}
        if lv >= 5:
            s |= col(3, R(-7, -5)) | row(-6, R(-1, 8))
    return s & land_cells(lv)


def level_added(name, c):
    for lv in R(1, 5):
        if c in layout(name, lv):
            return lv
    return None


# ===================================================================================================== static space (CODE + arithmetic)
def static(name, lv):
    land = land_cells(lv)
    rd = layout(name, lv)
    free = land - rd
    front = sum(1 for c in free if any(n in rd for n in F.nbrs(c)))
    # equal-income bound: a Home / non-Home checkerboard makes every neighbour pair liked both ways
    # (Buildings.luau Likes: Home likes Green + Shop, Green and Shop like Home), so stars = min(3, building neighbours)
    star = sum(1 + F.STAR_BONUS * min(F.MAX_STARS, sum(1 for n in F.nbrs(c) if n in free)) for c in free)
    return dict(land=len(land), road=len(rd), free=len(free), front=front, star=star)


def ascii_grid(name, lv, digits=False):
    x0, x1, z0, z1 = LAND[lv - 1]
    rd = layout(name, lv)
    lines = ["      x" + "".join("%3d" % x for x in R(x0, x1))]
    for z in R(z0, z1):
        cells = []
        for x in R(x0, x1):
            if (x, z) in rd:
                cells.append(str(level_added(name, (x, z))) if digits else "#")
            else:
                cells.append(".")
        lines.append("z%3d   " % z + "".join("%3s" % c for c in cells) + ("   <- porch row" if z == 7 else ""))
    return "\n".join(lines)


# ===================================================================================================== footprint packing checks
def _overlap(a, b, eps=1e-4):  # Footprint.overlaps (SAT), rect = (cx, cz, rot, w, d)
    def axes(r):
        c, s = math.cos(math.radians(r[2])), math.sin(math.radians(r[2]))
        return (c, -s), (s, c)
    ax, az = axes(a)
    bx, bz = axes(b)
    dx, dz = b[0] - a[0], b[1] - a[1]
    for n in (ax, az, bx, bz):
        ra = a[3] / 2 * abs(ax[0] * n[0] + ax[1] * n[1]) + a[4] / 2 * abs(az[0] * n[0] + az[1] * n[1])
        rb = b[3] / 2 * abs(bx[0] * n[0] + bx[1] * n[1]) + b[4] / 2 * abs(bz[0] * n[0] + bz[1] * n[1])
        if abs(dx * n[0] + dz * n[1]) >= ra + rb - eps:
            return False
    return True


def _corners(r):
    c, s = math.cos(math.radians(r[2])), math.sin(math.radians(r[2]))
    out = []
    for u, v in ((-r[3] / 2, -r[4] / 2), (r[3] / 2, -r[4] / 2), (r[3] / 2, r[4] / 2), (-r[3] / 2, r[4] / 2)):
        out.append((r[0] + u * c + v * s, r[1] - u * s + v * c))
    return out


def greedy_pack(free, rot):
    """Bottom-left greedy on the 1/16 lattice: squares 0.95 at a fixed turn that overlap no other square and no
    non-free cell (road, or outside the land: a one-cell ring around the land counts as blocked). A lower bound only."""
    xs = [c[0] for c in free]
    zs = [c[1] for c in free]
    X0, X1, Z0, Z1 = min(xs), max(xs) + 1, min(zs), max(zs) + 1
    blocked = [(x + 0.5, z + 0.5, 0, 1.0, 1.0) for x in range(X0 - 1, X1 + 1) for z in range(Z0 - 1, Z1 + 1)
               if (x, z) not in free]
    placed = {}
    n = 0
    for zi in range(Z0 * 16, Z1 * 16 + 1):
        for xi in range(X0 * 16, X1 * 16 + 1):
            r = (xi / 16, zi / 16, rot, BW, BW)
            k =(int(r[0]), int(r[1]))
            near = [p for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2) for p in placed.get((k[0] + dx, k[1] + dz), ())]
            if any(_overlap(r, p) for p in near):
                continue
            if any(abs(b[0] - r[0]) < 1.4 and abs(b[1] - r[1]) < 1.4 and _overlap(r, b) for b in blocked):
                continue
            placed.setdefault(k, []).append(r)
            n += 1
    return n


# ===================================================================================================== simulation (SIM)
class RoadSim(F.Sim):
    def __init__(self, M, A, seed, horizon, sessions, variant, roads="none", keep=False):
        self.roads, self.keep = roads, keep
        self.held = []  # keep mode: buildings that found no cell, placed again when land is bought
        self.full_first = self.bind_first = None
        self.full_s, self.displaced, self.dropped = 0.0, 0, 0
        super().__init__(M, A, seed, horizon, sessions, variant)

    def add_land(self, lv):
        rd = layout(self.roads, lv)
        if lv > 1:  # a street extended over start land: the building on that cell is stored (one action each)
            for c in sorted(rd):
                if c in self.cells:
                    if c in self.grid:
                        bi = self.grid[c][0]
                        self.remove(c)
                        self.storage.append(bi)
                        self.displaced += 1
                        self.advance(self.A)
                    self.cells.discard(c)
        self.cells |= land_cells(lv) - rd
        if self.held:
            self.storage.extend(self.held)
            self.held = []

    def pending(self):
        return super().pending() + len(self.held)

    save_full = False  # sensitivity "keepsave": a keep player who buys no egg while a building waits for a cell

    def pick(self, coins, rate, surplus_only=False):
        if self.save_full and self.held and self.free() == 0:
            return None
        return super().pick(coins, rate, surplus_only)

    def advance(self, dur):
        if dur > 0 and self.ot < 3600 and self.free() == 0:
            self.full_s += min(dur, 3600 - self.ot)
        super().advance(dur)

    def place(self):
        if self.free() == 0:
            if self.bind_first is None:
                self.bind_first = self.ot
            if self.keep:  # the Part 1 autopilot: the card goes back to storage, nothing is replaced
                bi = max(self.storage, key=lambda b: b[2])
                self.storage.remove(bi)
                self.held.append(bi)
                self.dropped += 1
                return
        super().place()
        if self.full_first is None and self.free() == 0:
            self.full_first = self.ot


def job(a):
    roads, keep, player, seed, horizon, mod = a
    fit = dict(F.FIT)
    if mod == "noland":
        fit["land"] = [0] + [math.inf] * 4
    s = RoadSim(F.model(fit), F.PLAYERS[player], seed, horizon, [(horizon, 0)], "plain", roads, keep)
    s.save_full = mod == "keepsave"
    o = s.run()
    marks = o["marks"]
    return dict(rates=[marks[m * 60][1] if m * 60 in marks else None for m in R(0, 90)], reb=o["reb"],
                land=o["land"], fifth=o["fifth"], full_first=s.full_first, bind_first=s.bind_first,
                full_s=s.full_s, displaced=s.displaced, dropped=s.dropped, grid=len(s.grid))


POOL = None


def runs(roads, keep, player, n, mod="", horizon=HORIZON):
    jobs = [(roads, keep, player, 7919 + i, horizon, mod) for i in range(n)]  # = m13_fast_sim.many(seed=1) seeds
    return POOL.map(job, jobs, chunksize=20) if POOL else [job(j) for j in jobs]


INF = float("inf")
q, mmss, big = F.q, F.mmss, F.big


def three(xs, f=mmss):
    return "%s (%s / %s)" % (f(q(xs, .5)), f(q(xs, .1)), f(q(xs, .9)))


def reb(r, k):
    return r["reb"][k - 1] if len(r["reb"]) >= k else None


def gap(r, k):
    a, b = reb(r, k - 1), reb(r, k)
    return b - a if a is not None and b is not None else None


def equiv_minute(rates, target):
    """First minute (log-linear between minute marks) at which a rate series reaches `target`."""
    for m in R(1, 90):
        if rates[m] is not None and rates[m] >= target:
            lo, hi = rates[m - 1] or 0.0, rates[m]
            if lo <= 0 or hi <= lo:
                return float(m)
            return m - 1 + (math.log(target) - math.log(lo)) / (math.log(hi) - math.log(lo))
    return None


def dmin(x):
    if x is None or x == INF or x == -INF:
        return "none"
    return ("%+.1f" % (x / 60)) + " min"


def pct(x):
    return "none" if x is None or x == INF else "%+.1f%%" % (100 * x)


def paired(base, road, f):
    out = []
    for b, r in zip(base, road):
        vb, vr = f(b), f(r)
        out.append(None if vb is None or vr is None else vr - vb)
    return out


def three_d(xs, f):
    ys = [x for x in xs if x is not None]
    if not ys:
        return "none"
    s = "%s (%s / %s)" % (f(q(ys, .5)), f(q(ys, .1)), f(q(ys, .9)))
    return s + ("" if len(ys) == len(xs) else " [n=%d]" % len(ys))


def share(xs, cond):
    return sum(1 for x in xs if cond(x)) / len(xs)


def table(player, keep, n, mod=""):
    res = {L: runs(L, keep, player, n, mod) for L in LAYOUTS}
    B = res["none"]
    print("\n### %s player (%.1f s per action), %s%s, %d runs, same seeds per column; median (p10 / p90)" % (
        player, F.PLAYERS[player], "never replaces (keep)" if keep else "stores / replaces the weakest when full",
        ", NO land bought" if mod == "noland" else "", n))
    print("measure | " + " | ".join(LABEL[L] for L in LAYOUTS))
    print("---|" + "---|" * len(LAYOUTS))

    def line(lab, f, fmt=mmss):
        print(lab + " | " + " | ".join(three([f(r) for r in res[L]], fmt) for L in LAYOUTS))

    for m in (10, 30, 60):
        line("income/min at %d min" % m, lambda r, m=m: r["rates"][m], big)
    line("first moment the plot is full", lambda r: r["full_first"])
    line("first building with no cell", lambda r: r["bind_first"])
    line("land 2 bought", lambda r: r["land"].get(2))
    line("land 5 bought", lambda r: r["land"].get(5))
    for k in (1, 2, 3):
        line("rebirth %d payable" % k, lambda r, k=k: reb(r, k))
    line("seconds full in the first 60 min", lambda r: r["full_s"], lambda v: "%.0f" % v)
    print("**paired difference against no roads** | " + " | ".join("-" if L == "none" else LABEL[L] for L in LAYOUTS))
    for m in (10, 30, 60):
        print("income at %d min | - | " % m + " | ".join(three_d(
            [None if b["rates"][m] is None or r["rates"][m] is None else r["rates"][m] / b["rates"][m] - 1
             for b, r in zip(B, res[L])], pct) for L in LAYOUTS[1:]))
    for m in (30, 60):
        print("minutes behind at %d min (no-road run's time to that income) | - | " % m + " | ".join(three_d(
            [None if r["rates"][m] is None or equiv_minute(b["rates"], r["rates"][m]) is None else
             60 * (m - equiv_minute(b["rates"], r["rates"][m])) for b, r in zip(B, res[L])], dmin) for L in LAYOUTS[1:]))
    for k in (1, 2, 3):
        print("rebirth %d later by | - | " % k + " | ".join(
            three_d(paired(B, res[L], lambda r, k=k: reb(r, k)), dmin) for L in LAYOUTS[1:]))
    print("land 2 earlier (-) / later (+) | - | " + " | ".join(
        three_d(paired(B, res[L], lambda r: r["land"].get(2)), dmin) for L in LAYOUTS[1:]))
    print("**does space bind?** | " + " | ".join(LABEL[L] for L in LAYOUTS))
    for k in (1, 2):
        print("runs where a building found no cell before rebirth %d | " % k + " | ".join("%.0f%%" % (100 * share(
            res[L], lambda r, k=k: r["bind_first"] is not None and (reb(r, k) is None or r["bind_first"] < reb(r, k))))
            for L in LAYOUTS))
    print("buildings displaced by a street extension (median) | " + " | ".join(
        "%d" % q([r["displaced"] for r in res[L]], .5) for L in LAYOUTS))
    if keep:
        print("cards sent back to storage, plot full (median) | " + " | ".join(
            "%d" % q([r["dropped"] for r in res[L]], .5) for L in LAYOUTS))
    return res


# ===================================================================================================== commands
def cmd_space():
    print("## Q1 cells per land level (CODE: Tuning.LAND bounds; Footprint 0.95 x 0.95; no porch or nest cell is land)")
    print("level | bounds x0..x1, z0..z1 | cells | buildings that fit (axis-aligned, proof) | greedy 15/30/45-degree packings")
    for lv in R(1, 5):
        x0, x1, z0, z1 = LAND[lv - 1]
        cells = land_cells(lv)
        g = "/".join(str(greedy_pack(cells, rot)) for rot in (15, 30, 45)) if lv in (1, 5) else "-"
        print("%d | %d..%d, %d..%d | %d | %d | %s" % (lv, x0, x1, z0, z1, len(cells), len(cells), g))
    print("\n## Q2 layouts")
    for L in LAYOUTS[1:]:
        print("\n### %s at land level 1 (# = road, . = building cell)" % LABEL[L])
        print(ascii_grid(L, 1))
        print("\n%s at land level 5 (digit = the land level at which that road cell is laid)" % LABEL[L])
        print(ascii_grid(L, 5, digits=True))
    print("\nlayout | level | land cells | road cells | road share | building slots lost | building cells left | "
          "buildings fronting a road | share of buildings fronting")
    for L in LAYOUTS[1:]:
        for lv in R(1, 5):
            s = static(L, lv)
            print("%s | %d | %d | %d | %.1f%% | %d | %d | %d | %.0f%%" % (
                LABEL[L], lv, s["land"], s["road"], 100 * s["road"] / s["land"], s["road"], s["free"], s["front"],
                100 * s["front"] / s["free"]))
    print("\nstart plot: greedy packing beside the roads (axis-aligned / 15 / 45 degrees) = cells left?")
    for L in LAYOUTS[1:]:
        free = land_cells(1) - layout(L, 1)
        print("%s: %d cells left; greedy %s" % (LABEL[L], len(free), " / ".join(
            str(greedy_pack(free, rot)) for rot in (0, 15, 45))))
    print("\n## Q4 long-run bound: full plot, every building the same income, best star layout (Home / non-Home "
          "checkerboard, every pair liked)")
    print("layout | level | buildings | income units (1 + 0.2 x stars) | vs no roads: income lost | of which space only | "
          "of which lost stars")
    for lv in (1, 5):
        base = static("none", lv)
        for L in LAYOUTS:
            s = static(L, lv)
            lost = 1 - s["star"] / base["star"]
            space = s["road"] / base["land"]
            print("%s | %d | %d | %.1f | %.1f%% | %.1f%% | %.1f%%" % (LABEL[L], lv, s["free"], s["star"], 100 * lost,
                                                                 100 * space, 100 * (lost - space)))


def cmd_part1(n):
    print("## Part 1 check: no roads, replace mode, horizon 5400 s, seeds = m13_fast_sim.many(seed=1); median (p10 / p90)")
    for p, want in (("casual", "handoff model at 4 s: 5th 2:11, rebirth 1 10:29, gaps 20:59 / 42:05"),
                    ("brisk", "S01 at 2.5 s: 5th 1:35, rebirth 1 9:16, gaps 19:12 / 39:17")):
        res = runs("none", False, p, n, horizon=F.HORIZON)
        print("%s (%s)" % (p, want))
        print("  5th bought hatch %s | rebirth 1 %s | gap 1->2 %s | gap 2->3 %s | income/min at 10 / 30 min %s / %s" % (
            three([r["fifth"] for r in res]), three([reb(r, 1) for r in res]), three([gap(r, 2) for r in res]),
            three([gap(r, 3) for r in res]), big(q([r["rates"][10] for r in res], .5)),
            big(q([r["rates"][30] for r in res], .5))))
        print("  land 2 %s | plot full %s" % (three([r["land"].get(2) for r in res]), three([r["full_first"] for r in res])))


def cmd_income(n):
    for p in ("casual", "brisk"):
        for keep in (False, True):
            table(p, keep, n)


def cmd_sens(n):
    print("## Sensitivity (casual). Base = the income tables. Variants:")
    print("1) no land is ever bought (the B42 main run as it happened: plot full at 40:45, land never bought)")
    for keep in (False, True):
        table("casual", keep, n, "noland")
    print("\n2) keep player that buys no egg while a building waits for a cell (so it saves for land)")
    table("casual", True, n, "keepsave")


def cmd_curve(n):
    print("## When does a road city fall behind? Paired medians against no roads, same seeds (SIM)")
    for p in ("casual", "brisk"):
        for keep in (False, True):
            res = {L: runs(L, keep, p, n) for L in LAYOUTS}
            B = res["none"]
            print("\n%s, %s: income difference %% / minutes behind (median of paired runs)" % (
                p, "keep" if keep else "replace"))
            print("minute | " + " | ".join(LABEL[L] for L in LAYOUTS[1:]))
            for m in R(3, 14):
                m *= 5
                cells = []
                for L in LAYOUTS[1:]:
                    d = [r["rates"][m] / b["rates"][m] - 1 for b, r in zip(B, res[L])
                         if r["rates"][m] and b["rates"][m]]
                    e = [m - equiv_minute(b["rates"], r["rates"][m]) for b, r in zip(B, res[L])
                         if r["rates"][m] and equiv_minute(b["rates"], r["rates"][m]) is not None]
                    cells.append("%s / %+.1f min" % (pct(q(d, .5)), q(e, .5)))
                print("%d | %s" % (m, " | ".join(cells)))


def selfcheck():
    want = {("plan", 1): 12, ("lane", 1): 8, ("grid", 1): 22}
    for k, v in want.items():
        assert len(layout(*k)) == v, (k, len(layout(*k)))
    assert row(3, R(0, 7)) | col(3, R(4, 7)) == layout("plan", 1)  # the contract's example street, cell for cell
    for L in LAYOUTS:
        for lv in R(2, 5):
            assert layout(L, lv - 1) <= layout(L, lv) <= land_cells(lv), (L, lv)
    assert [len(land_cells(lv)) for lv in R(1, 5)] == [64, 80, 96, 120, 150]
    # footprint rule: two axis-aligned 0.95 squares on the 1/16 lattice overlap iff |dx| < 1 and |dz| < 1, so
    # each building owns the cell holding its centre: never more buildings than free cells
    for dx16 in range(0, 33):
        for dz16 in range(0, 33):
            a, b = (0.5, 0.5, 0, BW, BW), (0.5 + dx16 / 16, 0.5 + dz16 / 16, 0, BW, BW)
            assert _overlap(a, b) == (dx16 < 16 and dz16 < 16), (dx16, dz16)
    assert greedy_pack(land_cells(1), 0) == 64
    # RoadSim("none", replace) reproduces m13_fast_sim.Sim exactly on the same seeds
    M = F.model(F.FIT)
    for seed in (7919, 7920, 7921):
        for A in (4.0, 2.5):
            a = F.Sim(M, A, seed, F.HORIZON, [(F.HORIZON, 0)], "plain").run()
            b = RoadSim(M, A, seed, F.HORIZON, [(F.HORIZON, 0)], "plain").run()
            assert a["reb"] == b["reb"] and a["fifth"] == b["fifth"] and a["marks"] == b["marks"], seed
    # a road run is deterministic and never puts a building on a road cell
    for L in ("plan", "grid"):
        s1 = RoadSim(M, 4.0, 7919, 4000, [(4000, 0)], "plain", L)
        s1.run()
        s2 = RoadSim(M, 4.0, 7919, 4000, [(4000, 0)], "plain", L)
        s2.run()
        assert s1.o["marks"] == s2.o["marks"]
        assert not set(s1.grid) & layout(L, s1.land_lv) and set(s1.grid) <= land_cells(s1.land_lv)
    print("selfcheck OK: layouts 12 / 8 / 22 on the start plot, nested and on bought land; land 64/80/96/120/150; "
          "footprint rule (1,089 offsets); greedy 64 on 8 x 8; RoadSim(none) == m13_fast_sim.Sim on 6 runs; "
          "road runs deterministic and never build on a road")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "selfcheck"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    if what == "selfcheck":
        selfcheck()
    elif what == "space":
        cmd_space()
    else:
        POOL = Pool()
        {"part1": cmd_part1, "income": cmd_income, "sens": cmd_sens, "curve": cmd_curve}[what](n)
