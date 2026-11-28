"""Motion layer two: the art's REAL reach against MotionPlan.LAYER2 (M14 Part 4 wave 3, worker MC3; contract
docs/M14_PART4_CONTRACT.md 5e rulings 7-11, 15, 16; RV3 F1). Standard library only.

For every moving piece (group "Motion") in the ten add-on manifests art/export/<theme>_m14d/manifest.json (the
PROJECT ROOT's art folder, found upward from this file) it takes the reach: the manifest's `reach` field when present,
otherwise the largest distance of any vertex of the exported mesh (art/export/<set>/rbxmesh/<mesh>, version 2.00 or
3.00) from the motion axis through the manifest pivot (as RV3_scratch/check.py). The motion axis is the code's: the
LAYER2 row's axis, else spin / flutter / turn about Y, a swing without an axis about Z (layer one's roll); a piece that
only translates (slide / bob) is measured about the manifest axis, else Y (its tip speed does not depend on it).

The fastest tip speed is computed from the motion maths of MotionPlan.pieceOffset (the same formula as
MotionPlan.fastestTip, which MotionSpec checks): the maximum over the phase of r |omega(t)| + |v(t)|, the derivatives
sampled at 7200 phases, at r = max(LAYER2 radius, reach). Units: art units per second at scale 1 (ruling 16).

  python tools/m14_layer2_reach.py            prints the table
  python tools/m14_layer2_reach.py --check    also exits 1 when: a LAYER2 row has no exported mover, a mover has no
                                              row, a radius is below the reach (tolerance 0.01), a reach cannot be
                                              found, or a tip speed is above the ceiling 0.51
  python tools/m14_layer2_reach.py --write    sets every LAYER2 radius in this tree's MotionPlan.luau to the reach
                                              rounded UP to 0.01 (then prints the table again)
"""
import json
import math
import os
import re
import struct
import sys

CEILING = 0.51
TOL = 0.01
THEMES = ['suburban', 'contemporary', 'cyberpunk', 'artdeco', 'victorian', 'industrial', 'medieval', 'japanese',
          'void', 'christmas']

TREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the tree this tool lives in (lane or main)
PLAN = os.path.join(TREE, 'src', 'shared', 'MotionPlan.luau')


def project_root():
    d = TREE
    while True:
        if os.path.isdir(os.path.join(d, 'art', 'export')):
            return d
        up = os.path.dirname(d)
        if up == d:
            sys.exit('m14_layer2_reach: no art/export folder above ' + TREE)
        d = up


ROOT = project_root()


# --- LAYER2 rows from MotionPlan.luau (one row per line: { part = "X", motions = { ... }, period = n, radius = n ... })
ROW = re.compile(r'\{ part = "(\w+)", motions = \{ ([^}]*) \}, period = ([\d.]+), radius = ([\d.]+)(.*?)\}')


def read_layer2(text):
    a, b = text.index('MotionPlan.LAYER2 = {'), text.index('MotionPlan.EASE_IN')
    rows, cur = {}, None
    for line in text[a:b].splitlines():
        m = re.match(r'\s*([a-z0-9_]+) = \{', line)
        if m:
            cur = m.group(1)
            rows[cur] = []
        for pm in ROW.finditer(line):
            mot = {k: float(v) for k, v in re.findall(r'(\w+) = ([\d.]+)', pm.group(2))}
            rest = pm.group(5)
            axis = (1.0, 0.0, 0.0) if 'X_AXIS' in rest else None
            if 'axis' in rest and axis is None:
                sys.exit(f'm14_layer2_reach: {cur}/{pm.group(1)} has an axis this tool does not read: {rest}')
            rows[cur].append({'part': pm.group(1), 'motions': mot, 'period': float(pm.group(3)),
                              'radius': float(pm.group(4)), 'axis': axis})
    return rows


# --- the motion maths (MotionPlan.pieceOffset) as rates: angular velocity vector and linear velocity vector at a phase
def rot_axis(row):
    m, ax = row['motions'], row['axis']
    if 'spin' in m or 'flutter' in m:
        return ax or (0.0, 1.0, 0.0)
    if 'swing' in m:
        return ax or (0.0, 0.0, 1.0)
    if 'turn' in m:
        return (0.0, 1.0, 0.0)
    return None


def rates(row, ph):
    m, ax, T = row['motions'], row['axis'], row['period']
    w = 2 * math.pi * ph
    dw = 2 * math.pi / T
    om = [0.0, 0.0, 0.0]
    v = [0.0, 0.0, 0.0]

    def add(vec, a, s):
        for i in range(3):
            vec[i] += a[i] * s
    if 'sway' in m:  # layer one (roll about Z, pitch about X); not in LAYER2 today
        add(om, (0, 0, 1), math.radians(m['sway']) * math.cos(w) * dw)
        add(om, (1, 0, 0), math.radians(m['sway']) * 0.4 * math.cos(w + math.pi / 2) * dw)
    if 'swing' in m:
        add(om, ax or (0, 0, 1), math.radians(m['swing']) * math.cos(w) * dw)
    if 'spin' in m:
        add(om, ax or (0, 1, 0), 2 * math.pi * m['spin'] / T)
    if 'flutter' in m:
        add(om, ax or (0, 1, 0), math.radians(m['flutter']) * (math.cos(w) + 0.9 * math.cos(3 * w + 1.1)) / 1.3 * dw)
    if 'turn' in m:
        add(om, (0, 1, 0), math.radians(m['turn']) * math.cos(w + math.pi / 3) * dw)
    if 'slide' in m:
        add(v, ax or (1, 0, 0), m['slide'] * 0.5 * math.sin(w) * dw)
    if 'bob' in m:
        add(v, (0, 1, 0), m['bob'] * math.sin(2 * w) * dw)  # d/dw of B (0.5 - 0.5 cos 2w) = B sin 2w
    return math.sqrt(sum(x * x for x in om)), math.sqrt(sum(x * x for x in v))


def fastest_tip(row, r, n=7200):
    return max(r * o + v for o, v in (rates(row, s / n) for s in range(n)))


# --- reach from the exported mesh
def read_mesh(path):
    b = open(path, 'rb').read()
    nl = b.index(b'\n')
    ver = b[:nl].decode(errors='replace').strip()
    if ver == 'version 2.00':
        hs, vs, fs, nv, nf = struct.unpack('<HBBII', b[nl + 1:nl + 13])
    elif ver == 'version 3.00':
        hs, vs, fs, ls, nl_, nv, nf = struct.unpack('<HBBHHII', b[nl + 1:nl + 17])
    else:
        return None
    off = nl + 1 + hs
    return [struct.unpack('<3f', b[off + i * vs: off + i * vs + 12]) for i in range(nv)]


def mesh_reach(verts, pivot, axis):
    n = math.sqrt(sum(a * a for a in axis))
    ax = [a / n for a in axis]
    best = 0.0
    for v in verts:
        q = [v[i] - pivot[i] for i in range(3)]
        d = sum(q[i] * ax[i] for i in range(3))
        best = max(best, math.sqrt(max(0.0, sum(x * x for x in q) - d * d)))
    return best


def movers():
    out = {}  # (id, piece) -> info
    for th in THEMES:
        path = os.path.join(ROOT, 'art', 'export', f'{th}_m14d', 'manifest.json')
        if not os.path.exists(path):
            out[('?' + th, '?')] = {'missing_manifest': path}
            continue
        man = json.load(open(path, encoding='utf-8'))
        for bid, b in sorted((man.get('buildings') or {}).items()):
            for oname, o in sorted((b.get('objects') or {}).items()):
                if not isinstance(o, dict) or o.get('group') != 'Motion':
                    continue
                mo = o.get('motion') if isinstance(o.get('motion'), dict) else {}
                out[(bid, o.get('piece'))] = {'set': man.get('set'), 'obj': o,
                                              'reach_field': o.get('reach', mo.get('reach'))}
    return out


def collect(text):
    L2 = read_layer2(text)
    mv = movers()
    problems = []
    table = []
    for k, info in mv.items():
        if 'missing_manifest' in info:
            problems.append(f'no manifest {info["missing_manifest"]}')
    rowkeys = {(bid, r['part']): r for bid, rows in L2.items() for r in rows}
    for key in sorted(k for k in mv if 'missing_manifest' not in mv[k]):
        if key not in rowkeys:
            problems.append(f'{key[0]}/{key[1]}: an exported mover with no LAYER2 row')
    for key in sorted(rowkeys):
        row = rowkeys[key]
        info = mv.get(key)
        if not info:
            problems.append(f'{key[0]}/{key[1]}: a LAYER2 row with no exported mover')
            table.append((key, row, None, 'none'))
            continue
        o = info['obj']
        reach, src = None, ''
        if isinstance(info['reach_field'], (int, float)) and not isinstance(info['reach_field'], bool):
            reach, src = float(info['reach_field']), 'manifest'
        else:
            mpath = os.path.join(ROOT, 'art', 'export', info['set'], 'rbxmesh', str(o.get('mesh')))
            verts = read_mesh(mpath) if os.path.exists(mpath) else None
            pv = o.get('pivot')
            if verts and isinstance(pv, list) and len(pv) == 3:
                axis = rot_axis(row) or (o.get('axis') if isinstance(o.get('axis'), list) else None) or (0, 1, 0)
                reach, src = mesh_reach(verts, pv, axis), 'mesh'
            else:
                problems.append(f'{key[0]}/{key[1]}: no reach (no `reach` field and no readable mesh {mpath})')
        table.append((key, row, reach, src))
    return table, problems


def main():
    args = sys.argv[1:]
    check, write = '--check' in args, '--write' in args
    text = open(PLAN, encoding='utf-8', newline='').read()  # keeps the file's own line endings on --write
    table, problems = collect(text)
    if write:
        new = text
        a = new.index('MotionPlan.LAYER2 = {')
        for key, row, reach, src in table:
            if reach is None:
                continue
            want = math.ceil(reach * 100 - 1e-9) / 100
            bid, part = key
            pat = re.compile(r'(\{ part = "%s", motions = \{ [^}]* \}, period = [\d.]+, radius = )([\d.]+)' % part)
            m = pat.search(new, new.index(f'\t{bid} = {{', a))  # the row in this building's block
            new = new[:m.start(2)] + f'{want:g}' + new[m.end(2):]
        if new != text:
            open(PLAN, 'w', encoding='utf-8', newline='').write(new)
            print('wrote radii to', PLAN)
        table, problems = collect(new)
    print_table(table, problems, check)


def print_table(table, problems, check):
    print(f'art: {os.path.join(ROOT, "art", "export")}   plan: {PLAN}')
    print(f'{"piece":44} {"motion":26} {"period":>6} {"reach":>6} {"src":8} {"radius":>6} {"tip":>6}')
    over = []
    for key, row, reach, src in sorted(table, key=lambda t: t[0]):
        mot = ', '.join(f'{k} {v:g}' for k, v in row['motions'].items()) + (' (axis X)' if row['axis'] else '')
        r = max(row['radius'], reach or 0.0)
        tip = fastest_tip(row, r)
        flag = ''
        if reach is not None and row['radius'] < reach - TOL:
            flag += ' RADIUS<REACH'
            problems.append(f'{key[0]}/{key[1]}: radius {row["radius"]} is below the reach {reach:.4f}')
        if tip > CEILING:
            flag += ' OVER'
            problems.append(f'{key[0]}/{key[1]}: tip {tip:.3f} is above the ceiling {CEILING}')
        elif tip > 0.45:
            flag += ' (0.45-0.51)'
        rs = f'{reach:6.3f}' if reach is not None else '     -'
        print(f'{key[0] + "/" + key[1]:44} {mot:26} {row["period"]:6g} {rs} {src:8} {row["radius"]:6g} {tip:6.3f}{flag}')
    print(f'{len(table)} LAYER2 rows; ceiling {CEILING} art units/s at r = max(radius, reach)')
    for p in problems:
        print('PROBLEM', p)
    print('PROBLEMS', len(problems))
    if check and problems:
        sys.exit(1)


if __name__ == '__main__':
    main()
