"""signature_to_luau.py - signature placement motions -> src/client/SignatureData.luau (workstream T7).

Usage:  python tools/signature_to_luau.py            (validate + write)
        python tools/signature_to_luau.py --check    (validate only, write nothing)
        python tools/signature_to_luau.py --strict   (refuse to write when any authored data is invalid)

Sources (contract docs/THEMES_PASS.md section 3, docs/SIGNATURES.md "Data schema"):
  art/export/wildwest_v1/signature_motion.json   (T5)     art/export/wildwest_v1/manifest.json (optional)
  art/export/modern_v1/signature_motion.json     (T6)     art/export/modern_v1/manifest.json   (optional)
Each JSON uses the hatch-motion key schema: per building id, variants "full" (2.0 - 3.5 s) and "reduced" (<= 0.5 s),
each with markers and tracks[partName] = [{t, pos, rotDeg, scale, ease, fade?, glow?}]. In SignatureData pos / rotDeg /
scale are OFFSETS from the part's rest pose (rest = pos 0, rot 0, scale 1, fade 0, glow 1) about the part's authored
pivot (PivotOffset), in the building's art axes (Roblox axes, front = -Z). Exports in the hatch-motion v2 convention
(pos = the ABSOLUTE pivot position in model space, with building-level pieces[part].pivot) are converted to offsets
here (pos - pivot) when a track's last key sits on its pivot, which is how T5 / T6 exported.
Fx markers: the player fires the focal effect at marker `crown` (and the Celestial build-up at `accent`). Theme exports
name their markers after their own beats (spin, star, glow, ...), so FX_MARKERS below maps each building's crown /
accent / focus onto them (`visible:<Part>` = the moment that part first shows); a building-level
"fxMarkers": {"crown": ..., "accent": ...} and "focus" in the export override the map. Reduced: crown = `settle`.

When a theme's JSON is missing (or an id is missing / invalid in it) the built-in DEFAULT motion for those ids is written
and marked source = "default". Defaults use only the role-free layers ("generic" = one track applied to every Anim
part, staggered over `span` seconds in `order`; "model" = the whole-model rise used when a model has no Anim parts),
so they work with whatever Anim part names the art ends up with.

Validation (an invalid authored entry falls back to the default and is reported; --strict refuses to write):
  - both variants present; full duration 2.0 - 3.5 s, reduced <= 0.5 s; markers crown + end present, inside the
    duration, end == duration, accent (if any) before crown;
  - keys strictly increasing in t, known easings, 3-vectors, fade in 0..1, glow in 0.5..3;
  - every track ENDS AT REST (pos 0, rot 0, scale 1, fade 0, glow 1) by the end marker - checked by evaluating the
    same maths as Signature.luau (generic: for 1..10 parts with the stagger offsets);
  - brightness ramps: a segment that brightens (fade down or glow up) lasts >= 0.15 s and is not "constant";
  - when the theme manifest exists: every track name (and focus) is an Anim part of that building.

Free-build pass (worker 21): `themes` = the 12 parametric theme signatures ("<theme>_mythic" / "<theme>_celestial",
Buildings.THEME_SIGNATURES). Built in here (THEME_SIGS / THEME_TIMING), no authored motion file: per signature the
variants full / reduced / observer = whole-model rise + lights sweep {start, span, bands} + accent (sweep rings) and crown
markers. Validated: tier windows (Mythic 2.2-2.6 s, Celestial 3.0-3.4 s and longer than its Mythic), reduced <= 0.5 s and
motionless, observer shorter than full, every band ramp >= 0.15 s, crown after the sweep (no mesh overlap), rest at end.
"""
import json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, "src", "client", "SignatureData.luau")
THEMES = {
    "wildwest": os.path.join(ROOT, "art", "export", "wildwest_v1"),
    "modern": os.path.join(ROOT, "art", "export", "modern_v1"),
    # Suburban pass (worker 10): worker 7 exports the Mythic into the `high` subfolder; the merged manifest sits one up
    "suburban": os.path.join(ROOT, "art", "export", "suburban_v1", "high"),
}
# manifest lookup order per theme (first that exists); default = <theme dir>/manifest.json
THEME_MANIFESTS = {
    "suburban": [os.path.join(ROOT, "art", "export", "suburban_v1", "high", "manifest.json"),
                 os.path.join(ROOT, "art", "export", "suburban_v1", "manifest.json"),  # worker 7's merged manifest
                 os.path.join(ROOT, "art", "export", "suburban_v1", "high", "manifest_high.json")],
}

# contract section 2 (ids final)
CATALOG = {
    "ww_goldwind_mill": ("wildwest", "Mythic", "mill_unfold"),
    "ww_sunset_depot": ("wildwest", "Mythic", "depot_lanterns"),
    "ww_starfall_lodge": ("wildwest", "Celestial", "lodge_stack"),
    "ww_sunstone_observatory": ("wildwest", "Celestial", "observatory_open"),
    "md_lantern_lofts": ("modern", "Mythic", "lofts_lightup"),
    "md_skylight_market": ("modern", "Mythic", "market_unfold"),
    "md_aurora_tower": ("modern", "Celestial", "tower_rise"),
    "md_garden_spire": ("modern", "Celestial", "spire_bloom"),
    "sb_lantern_estate": ("suburban", "Mythic", "estate_lights"),   # docs/SUBURBAN_PASS.md section 2
}
ORDER_IDS = list(CATALOG.keys())

# crown / accent / focus per building for exports that name their markers after their own beats (first match wins)
FX_MARKERS = {
    "ww_goldwind_mill": {"focus": "Hub", "crown": ["spin"]},
    "ww_sunset_depot": {"focus": "SteamCap", "crown": ["steam"]},
    "ww_starfall_lodge": {"focus": "StarLantern", "accent": ["tier3"], "crown": ["visible:StarLantern", "star"]},
    "ww_sunstone_observatory": {"focus": "Sunstone", "accent": ["rise"], "crown": ["glow", "visible:Sunstone"]},
    "md_lantern_lofts": {"crown": ["visible:Windows3", "floor3"]},
    "md_skylight_market": {"crown": ["awnings"]},
    "md_aurora_tower": {"focus": "Aurora", "accent": ["floor3"], "crown": ["visible:Aurora", "crown"]},
    "md_garden_spire": {"accent": ["terrace4"], "crown": ["visible:Ribbon3", "ribbon"]},
    # estate_lights: the motes start when the first level warms up (accent), the halo when the cupola lights (crown).
    # Worker 7's export: markers level1 / level2 / level3 / crown / settle, focus CupolaLight (an export "fxMarkers" /
    # "focus" still overrides). No accent found -> 12 % of the run.
    "sb_lantern_estate": {"focus": "CupolaLight", "accent": ["level1", "visible:Level1", "porch", "lights"],
                          "crown": ["crown", "visible:CupolaLight", "cupola", "lantern"], "accent_default": 0.12},
}

# Free-build pass (worker 21, docs/FREEBUILD_PASS.md section 1, docs/CATALOG_FREEBUILD.md): the 12 theme signatures are
# ONE parametric moment (no authored motion file, no Anim parts: the art ships Base / stage1_lights / stage2_extras /
# stage3_resident). Data here = timing only (whole-model rise, lights sweep, markers); the look (palette, motif) lives
# in Fx.THEME_FX and the sound in Sfx (cue "signature_<sig>"). Ids are final (contract section 1); Buildings.luau
# THEME_SIGNATURES[sig] = {theme, rarity} is the runtime source, `ids` is only the preview / no-catalog fallback.
# lights: "sweep" = bottom-to-top band ramp; "flicker" = the same plus a soft boot-up dip (ramps >= 0.15 s, no strobe).
# bands: height bands of the sweep (Celestial +1). palette / motif / sound are documentation of Fx / Sfx (kept in sync).
THEME_SIGS = {
    "contemporary": {"bands": 4, "lights": "sweep", "palette": "cool white EBF5FF, aqua 5ADCE6",
                     "motif": "two light bars rising floor by floor; glass shimmer (halo + 3 glints)", "sound": "clean maj9 rise + glint",
                     "ids": {"Mythic": ["ct_skygarden_tower"]}},
    "cyberpunk": {"bands": 4, "lights": "flicker", "palette": "cyan 00E6FF, magenta FF3CC8, violet 965AFF",
                  "motif": "scanline ring (soft pulse) + magenta trail; boot-up flicker; stepped scan crown + halo",
                  "sound": "boot ticks + minor rise on the tick",
                  "ids": {"Mythic": ["cy_arcology_core"]}},
    "victorian": {"bands": 3, "lights": "sweep", "palette": "amber FFBA56, plum 965096",
                  "motif": "window-glow sweep; ring of 5 small stars round the turret; Celestial: slow star crown",
                  "sound": "music-box rise + glint",
                  "ids": {"Mythic": ["vc_raven_tower_house", "vc_moonlit_manor"], "Celestial": ["vc_star_observatory"]}},
    "artdeco": {"bands": 4, "lights": "sweep", "palette": "brass gold E6B446, teal 28AAA0",
                "motif": "stepped rings shrinking with the setbacks; sunburst fan of light_beams (5 / 6 rays)",
                "sound": "fourths fanfare + low brass ping + thump",
                "ids": {"Mythic": ["ad_sunray_spire", "ad_golden_terminal"], "Celestial": ["ad_crown_tower"]}},
    "medieval": {"bands": 3, "lights": "sweep", "palette": "lantern orange FF9632, banner red C83232",
                 "motif": "lantern-glow sweep; pennant confetti sheets + lantern halo; Celestial: tall soft beam",
                 "sound": "bell rise (lower) + drum thuds",
                 "ids": {"Mythic": ["mv_wizard_spire", "mv_gatehouse_castle"], "Celestial": ["mv_skyhold_castle"]}},
    "japanese": {"bands": 3, "lights": "sweep", "palette": "blossom pink FFA0C8, vermilion E64632, gold F0BE50",
                 "motif": "lantern-glow sweep; slow drifting petal sheets + gold lantern ring; Celestial: pagoda crown",
                 "sound": "yo-scale rise (slower) + soft glint",
                 "ids": {"Mythic": ["jp_blossom_castle", "jp_lake_pavilion"], "Celestial": ["jp_sky_pagoda"]}},
    "industrial": {"bands": 4, "lights": "sweep", "palette": "steam white F0F0EB, amber FFAA3C, steel 8CA0B4",
                   "motif": "amber window sweep; white steam puffs (dust_puff) from the top + steel ring; Celestial: glowing crown band",
                   "sound": "low rise + steam hiss + thump",
                   "ids": {"Mythic": ["in_smokestack_foundry", "in_crane_yard"], "Celestial": ["in_monolith_powerhouse"]}},
}
THEME_ORDER = ["contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial"]
# tier timing (seconds). sweep = lights + rings bottom -> top; crown fires after the sweep ring is gone (no mesh overlap)
THEME_TIMING = {
    "Mythic": {"full": 2.4, "sweep": (0.5, 0.9), "crown": 1.55, "observer": 1.7, "obs_sweep": (0.45, 0.45), "obs_crown": 0.95},
    "Celestial": {"full": 3.3, "sweep": (0.75, 1.15), "crown": 2.05, "observer": 2.1, "obs_sweep": (0.45, 0.5), "obs_crown": 1.15},
}
THEME_WINDOW = {"Mythic": (2.2, 2.6), "Celestial": (3.0, 3.4)}
OBSERVER_MAX = 2.2

EASES = {"linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout", "cubic_out", "back_out"}
ORDERS = {"y", "-y", "x", "-x", "radial", "name"}
FULL_MIN, FULL_MAX, REDUCED_MAX = 2.0, 3.5, 0.5
MIN_RAMP = 0.15
MAX_PARTS = 10
EPS = 1e-6


# ---------------------------------------------------------------------------------------------------------------------
# evaluator: identical maths to Signature.luau (ease of the segment that starts at key a; values clamp outside the keys)
def ease(name, u):
    if name == "linear":
        return u
    if name == "constant":
        return 0.0
    if name == "sine_in":
        return 1 - math.cos(u * math.pi / 2)
    if name == "sine_out":
        return math.sin(u * math.pi / 2)
    if name == "sine_inout":
        return -(math.cos(math.pi * u) - 1) / 2
    if name == "quad_in":
        return u * u
    if name == "quad_out":
        return 1 - (1 - u) * (1 - u)
    if name == "quad_inout":
        return 2 * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 2 / 2
    if name == "cubic_out":
        return 1 - (1 - u) ** 3
    if name == "back_out":
        c1 = 1.70158
        return 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2
    raise ValueError(name)


def chans(k):
    return list(k["pos"]) + list(k["rotDeg"]) + list(k["scale"]) + [k["fade"], k["glow"]]


def sample(keys, t):
    """-> [px,py,pz, rx,ry,rz, sx,sy,sz, fade, glow]"""
    if t <= keys[0]["t"]:
        return chans(keys[0])
    if t >= keys[-1]["t"]:
        return chans(keys[-1])
    for a, b in zip(keys, keys[1:]):
        if t < b["t"]:
            e = ease(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            ca, cb = chans(a), chans(b)
            return [x + (y - x) * e for x, y in zip(ca, cb)]
    return chans(keys[-1])


REST = [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 1]
WARNINGS = []  # collected per authored building, printed once


def at_rest(v):
    return all(abs(x - y) <= EPS for x, y in zip(v, REST))


def stagger_offsets(n, span):
    """start offset of part i (0-based) of n parts: spread evenly over `span` (same as Signature.luau)"""
    if n <= 1:
        return [0.0]
    return [span * i / (n - 1) for i in range(n)]


# ---------------------------------------------------------------------------------------------------------------------
# defaults
def K(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), fade=0, glow=1, ease_="sine_inout"):
    return {"t": t, "pos": list(pos), "rotDeg": list(rot), "scale": list(scale), "fade": fade, "glow": glow, "ease": ease_}


def rest(t, ease_="linear"):
    return K(t, ease_=ease_)


# whole-model rise (no Anim parts: placeholder art). Grows up out of the ground from its bottom centre, overshoots,
# settles. Mythic is quicker and lower; Celestial rises taller and holds the stretch a beat before the crown.
MODEL_MYTHIC = [
    K(0.00, scale=(0.8, 0.05, 0.8), fade=1, ease_="sine_out"),
    K(0.18, scale=(0.85, 0.3, 0.85), fade=0, ease_="back_out"),
    K(0.80, scale=(0.95, 1.12, 0.95), ease_="sine_inout"),
    K(1.05, scale=(1.06, 0.93, 1.06), ease_="sine_inout"),
    K(1.30, scale=(0.99, 1.02, 0.99), ease_="sine_out"),
    rest(1.50),
]
MODEL_CELESTIAL = [
    K(0.00, scale=(0.8, 0.05, 0.8), fade=1, ease_="sine_out"),
    K(0.20, scale=(0.82, 0.25, 0.82), fade=0, ease_="quad_inout"),
    K(1.10, scale=(0.9, 1.0, 0.9), ease_="sine_inout"),
    K(1.55, scale=(0.94, 1.14, 0.94), ease_="sine_inout"),
    K(1.85, scale=(1.07, 0.92, 1.07), ease_="sine_inout"),
    K(2.10, scale=(0.99, 1.02, 0.99), ease_="sine_out"),
    rest(2.35),
]
# reduced: everything fades / settles in place (0.3 s), no travel
REDUCED_KEYS = [
    K(0.00, scale=(0.97, 0.97, 0.97), fade=1, ease_="sine_out"),
    rest(0.30),
]


def generic(keys, span, order):
    return {"keys": keys, "span": span, "order": order}


def variant(duration, markers, generic_=None, model=None, tracks=None):
    v = {"duration": duration, "markers": dict(markers), "tracks": tracks or {}}
    if generic_:
        v["generic"] = generic_
    if model:
        v["model"] = model
    v["markers"]["end"] = duration
    v["markers"].setdefault("start", 0.0)
    return v


def reduced_variant():
    return variant(0.5, {"crown": 0.3}, generic(REDUCED_KEYS, 0.0, "y"), REDUCED_KEYS)


def defaults():
    D = {}
    # Wild West -------------------------------------------------------------------------------------------------
    # mill_unfold (Mythic): sails unfold from folded-in and spin up (one full turn about the hub axis, Z), puff of gold
    D["ww_goldwind_mill"] = {
        "focus": None,
        "full": variant(2.6, {"crown": 1.45}, generic([
            K(0.00, rot=(0, 0, -300), scale=(0.25, 0.25, 0.25), fade=1, ease_="quad_out"),
            K(0.18, rot=(0, 0, -250), scale=(0.45, 0.45, 0.45), fade=0, ease_="cubic_out"),
            K(0.95, rot=(0, 0, 12), scale=(1.06, 1.06, 1.06), ease_="sine_inout"),
            K(1.15, rot=(0, 0, -4), scale=(0.98, 0.98, 0.98), ease_="sine_out"),
            rest(1.30),
        ], 0.25, "y"), MODEL_MYTHIC),
    }
    # depot_lanterns (Mythic): pieces drop in from above left to right (clock hands / lanterns), each lights up warm
    D["ww_sunset_depot"] = {
        "focus": None,
        "full": variant(2.6, {"crown": 1.7}, generic([
            K(0.00, pos=(0, 0.8, 0), scale=(0.4, 0.4, 0.4), fade=1, glow=1, ease_="quad_out"),
            K(0.18, pos=(0, 0.45, 0), scale=(0.7, 0.7, 0.7), fade=0, glow=1.2, ease_="back_out"),
            K(0.45, pos=(0, 0, 0), scale=(1.08, 1.08, 1.08), glow=1.7, ease_="sine_inout"),
            K(0.70, glow=1.3, ease_="sine_out"),
            rest(0.95),
        ], 1.0, "x"), MODEL_MYTHIC),
    }
    # lodge_stack (Celestial): tiers rise one by one from below, bottom to top; build-up accent, then the crown burst
    D["ww_starfall_lodge"] = {
        "focus": None,
        "full": variant(3.3, {"accent": 1.35, "crown": 2.3}, generic([
            K(0.00, pos=(0, -2.5, 0), scale=(0.85, 0.3, 0.85), fade=1, ease_="quad_out"),
            K(0.15, pos=(0, -1.8, 0), scale=(0.88, 0.5, 0.88), fade=0, ease_="back_out"),
            K(0.60, pos=(0, 0.25, 0), scale=(0.97, 1.1, 0.97), ease_="sine_inout"),
            K(0.80, pos=(0, 0, 0), scale=(1.05, 0.94, 1.05), ease_="sine_out"),
            rest(1.00),
        ], 1.25, "y"), MODEL_CELESTIAL),
    }
    # observatory_open (Celestial): petals swing open from folded (about their own X hinge), then the sunstone glows
    D["ww_sunstone_observatory"] = {
        "focus": None,
        "full": variant(3.2, {"accent": 1.25, "crown": 2.15}, generic([
            K(0.00, rot=(-75, 0, 0), scale=(0.6, 0.6, 0.6), fade=1, ease_="quad_out"),
            K(0.18, rot=(-60, 0, 0), scale=(0.75, 0.75, 0.75), fade=0, glow=1, ease_="cubic_out"),
            K(0.85, rot=(8, 0, 0), scale=(1.04, 1.04, 1.04), glow=1.5, ease_="sine_inout"),
            K(1.05, rot=(-2, 0, 0), glow=1.2, ease_="sine_out"),
            rest(1.30),
        ], 0.6, "radial"), MODEL_CELESTIAL),
    }
    # Modern ------------------------------------------------------------------------------------------------------
    # lofts_lightup (Mythic): floors pop up one by one (bottom to top), each lighting up as it lands
    D["md_lantern_lofts"] = {
        "focus": None,
        "full": variant(2.7, {"crown": 1.75}, generic([
            K(0.00, scale=(0.9, 0.1, 0.9), fade=1, ease_="quad_out"),
            K(0.15, scale=(0.92, 0.45, 0.92), fade=0, glow=1.1, ease_="back_out"),
            K(0.45, scale=(1.03, 1.08, 1.03), glow=1.8, ease_="sine_inout"),
            K(0.65, scale=(1.0, 0.97, 1.0), glow=1.4, ease_="sine_out"),
            rest(0.90),
        ], 1.1, "y"), MODEL_MYTHIC),
    }
    # market_unfold (Mythic): glass panels unfold (about X) and awnings roll out (scale along Z), left to right
    D["md_skylight_market"] = {
        "focus": None,
        "full": variant(2.5, {"crown": 1.55}, generic([
            K(0.00, rot=(70, 0, 0), scale=(1.0, 1.0, 0.15), fade=1, ease_="quad_out"),
            K(0.15, rot=(55, 0, 0), scale=(1.0, 1.0, 0.35), fade=0, ease_="cubic_out"),
            K(0.70, rot=(-6, 0, 0), scale=(1.0, 1.0, 1.08), glow=1.3, ease_="sine_inout"),
            K(0.90, rot=(2, 0, 0), scale=(1.0, 1.0, 0.98), glow=1.1, ease_="sine_out"),
            rest(1.05),
        ], 0.75, "x"), MODEL_MYTHIC),
    }
    # tower_rise (Celestial): sections rise out of the one below, floor by floor, each lighting up; aurora crown
    D["md_aurora_tower"] = {
        "focus": None,
        "full": variant(3.4, {"accent": 1.4, "crown": 2.4}, generic([
            K(0.00, pos=(0, -3.0, 0), scale=(0.9, 0.35, 0.9), fade=1, ease_="quad_out"),
            K(0.15, pos=(0, -2.2, 0), scale=(0.92, 0.55, 0.92), fade=0, glow=1.1, ease_="back_out"),
            K(0.55, pos=(0, 0.2, 0), scale=(0.98, 1.08, 0.98), glow=1.9, ease_="sine_inout"),
            K(0.75, scale=(1.03, 0.96, 1.03), glow=1.4, ease_="sine_out"),
            rest(1.00),
        ], 1.35, "y"), MODEL_CELESTIAL),
    }
    # spire_bloom (Celestial): terraces fan out (quarter turn about Y + grow), bottom to top, then bloom at the crown
    D["md_garden_spire"] = {
        "focus": None,
        "full": variant(3.3, {"accent": 1.3, "crown": 2.3}, generic([
            K(0.00, rot=(0, -90, 0), scale=(0.3, 0.6, 0.3), fade=1, ease_="quad_out"),
            K(0.18, rot=(0, -70, 0), scale=(0.5, 0.75, 0.5), fade=0, ease_="cubic_out"),
            K(0.80, rot=(0, 6, 0), scale=(1.08, 1.02, 1.08), glow=1.3, ease_="sine_inout"),
            K(1.00, rot=(0, -2, 0), scale=(0.98, 1.0, 0.98), glow=1.1, ease_="sine_out"),
            rest(1.15),
        ], 1.1, "y"), MODEL_CELESTIAL),
    }
    # Suburban -----------------------------------------------------------------------------------------------------
    # estate_lights (Mythic): the estate rises one level at a time, bottom to top; each level's windows warm up as it
    # lands (glow 1 -> 1.6 over 0.35 s, settling to 1); the topmost part (the cupola lantern) lands last, at the crown.
    # The accent (amber motes drifting up level by level) starts with the first level.
    D["sb_lantern_estate"] = {
        "focus": None,
        "full": variant(3.0, {"accent": 0.35, "crown": 2.2}, generic([
            K(0.00, pos=(0, -0.6, 0), scale=(0.94, 0.3, 0.94), fade=1, glow=1, ease_="quad_out"),
            K(0.15, pos=(0, -0.4, 0), scale=(0.95, 0.55, 0.95), fade=0, glow=1, ease_="back_out"),
            K(0.50, pos=(0, 0, 0), scale=(1.02, 1.06, 1.02), glow=1.6, ease_="sine_inout"),
            K(0.75, scale=(1.0, 0.98, 1.0), glow=1.3, ease_="sine_out"),
            rest(1.00),
        ], 1.2, "y"), MODEL_MYTHIC),
    }
    out = {}
    for bid, d in D.items():
        theme, rarity, sig = CATALOG[bid]
        out[bid] = {
            "signature": sig, "rarity": rarity, "theme": theme, "fx": "signature_" + sig, "source": "default",
            "focus": d["focus"], "variants": {"full": d["full"], "reduced": reduced_variant()},
        }
    return out


# ---------------------------------------------------------------------------------------------------------------------
# theme signatures (free-build pass, worker 21): one parametric moment per <theme>_<tier>
# reduced: NO movement (scale stays 1): the building fades in place over 0.25 s, lights simply on, one static ring
THEME_REDUCED_KEYS = [
    K(0.00, fade=1, ease_="sine_out"),
    rest(0.25),
]


def theme_variants(rarity, bands):
    tm = THEME_TIMING[rarity]
    model = MODEL_CELESTIAL if rarity == "Celestial" else MODEL_MYTHIC
    s0, span = tm["sweep"]
    full = variant(tm["full"], {"accent": s0, "crown": tm["crown"]}, None, model)
    full["sweep"] = {"start": s0, "span": span, "bands": bands}
    reduced = variant(0.5, {"crown": 0.05}, None, THEME_REDUCED_KEYS)
    reduced["sweep"] = {"start": 0.0, "span": 0.0, "bands": 1, "pattern": "on"}
    o0, ospan = tm["obs_sweep"]
    observer = variant(tm["observer"], {"crown": tm["obs_crown"]}, None, MODEL_MYTHIC)  # quicker rise, crown only
    observer["sweep"] = {"start": o0, "span": ospan, "bands": 1}
    return {"full": full, "reduced": reduced, "observer": observer}


def theme_entries():
    out = {}
    for theme in THEME_ORDER:
        p = THEME_SIGS[theme]
        for rarity, ids in p["ids"].items():
            sig = f"{theme}_{rarity.lower()}"
            bands = p["bands"] + (1 if rarity == "Celestial" else 0)
            out[sig] = {
                "theme": theme, "rarity": rarity, "fx": "signature_" + sig, "sfx": "signature_" + sig,
                "lights": p["lights"], "ids": list(ids), "variants": theme_variants(rarity, bands),
                "doc": p,
            }
    return out


def validate_theme(sig, e, errs):
    where = f"themes.{sig}"
    for name in ("full", "reduced", "observer"):
        v = e["variants"].get(name)
        if not v:
            errs.append(f"{where}: missing variant {name}")
            continue
        # full / reduced: the shared limits; observer: markers + rest checks here, its own window below
        validate_variant(name, v, f"{where}.{name}", errs, None)
        if name == "observer" and not (1.2 - EPS <= v["duration"] <= OBSERVER_MAX + EPS):
            errs.append(f"{where}.observer: duration {v['duration']} outside 1.2..{OBSERVER_MAX} s")
        sw = v.get("sweep") or {}
        st, span, nb = sw.get("start", 0), sw.get("span", 0), sw.get("bands", 1)
        if not (isinstance(nb, int) and 1 <= nb <= 6):
            errs.append(f"{where}.{name}: sweep bands {nb} outside 1..6")
        if span > 0 and span / max(nb, 1) < MIN_RAMP - EPS:
            errs.append(f"{where}.{name}: sweep band ramp {span / nb:.3f} s < {MIN_RAMP} s")
        if st + span > v["duration"] - 0.3 + EPS:
            errs.append(f"{where}.{name}: sweep ends at {st + span} too close to the end {v['duration']}")
        if name == "full" and v["markers"]["crown"] < st + span + 0.1 - EPS:  # observers get no sweep rings
            errs.append(f"{where}.{name}: crown {v['markers']['crown']} overlaps the sweep (ends {st + span}) - mesh budget")
    full = e["variants"].get("full")
    if full:
        lo, hi = THEME_WINDOW[e["rarity"]]
        if not (lo - EPS <= full["duration"] <= hi + EPS):
            errs.append(f"{where}: full {full['duration']} s outside the {e['rarity']} window {lo}..{hi}")
        if "accent" not in full["markers"]:
            errs.append(f"{where}: full has no accent (sweep) marker")
    obs = e["variants"].get("observer")
    if obs and full and not obs["duration"] < full["duration"]:
        errs.append(f"{where}: observer {obs['duration']} s is not shorter than full {full['duration']} s")
    red = e["variants"].get("reduced")
    if red:
        for k in red["model"]:
            if any(abs(x) > EPS for x in k["pos"] + k["rotDeg"]) or any(abs(x - 1) > EPS for x in k["scale"]):
                errs.append(f"{where}.reduced: moves (reduced motion = fade only)")
                break


def validate_themes(themes):
    errs = []
    for sig, e in themes.items():
        validate_theme(sig, e, errs)
    m = {s: e for s, e in themes.items() if e["rarity"] == "Mythic"}
    c = {s: e for s, e in themes.items() if e["rarity"] == "Celestial"}
    for s, e in c.items():
        my = m.get(f"{e['theme']}_mythic")
        if my and not e["variants"]["full"]["duration"] > my["variants"]["full"]["duration"]:
            errs.append(f"themes.{s}: Celestial not longer than {e['theme']}_mythic")
    if len(themes) != 12:
        errs.append(f"themes: {len(themes)} signatures, expected 12")
    return errs


# ---------------------------------------------------------------------------------------------------------------------
# reading authored data
def norm_key(k, where, errs):
    """accept the hatch schema (+ optional fade / visible / glow); returns a normalised key or None"""
    try:
        fade = k.get("fade")
        if fade is None:
            vis = k.get("visible")
            fade = 0.0 if vis is None else (0.0 if vis else 1.0)
        out = {
            "t": float(k["t"]),
            "pos": [float(x) for x in k.get("pos", [0, 0, 0])],
            "rotDeg": [float(x) for x in k.get("rotDeg", k.get("rot", [0, 0, 0]))],
            "scale": [float(x) for x in k.get("scale", [1, 1, 1])],
            "fade": float(fade),
            "glow": float(k.get("glow", 1.0)),
            "ease": str(k.get("ease", "linear")),
        }
    except (KeyError, TypeError, ValueError) as e:
        errs.append(f"{where}: bad key {k!r} ({e})")
        return None
    return out


def norm_keys(keys, where, errs):
    if not isinstance(keys, list) or not keys:
        errs.append(f"{where}: no keys")
        return None
    out = [norm_key(k, where, errs) for k in keys]
    return None if any(k is None for k in out) else out


def to_offsets(keys, pivot):
    """absolute pivot positions (hatch-motion v2 export) -> offsets from the rest pivot"""
    for k in keys:
        k["pos"] = [k["pos"][i] - pivot[i] for i in range(3)]


def norm_variant(v, where, errs, bld_markers, pivots=None, converted=None):
    if not isinstance(v, dict):
        errs.append(f"{where}: not an object")
        return None
    markers = dict(bld_markers or {})
    markers.update(v.get("markers") or {})
    markers = {str(k): float(x) for k, x in markers.items()}
    dur = v.get("duration", markers.get("end"))
    if dur is None:
        errs.append(f"{where}: no duration / end marker")
        return None
    dur = float(dur)
    markers.setdefault("end", dur)
    markers.setdefault("start", 0.0)
    out = {"duration": dur, "markers": markers, "tracks": {}}
    for part, keys in (v.get("tracks") or {}).items():
        nk = norm_keys(keys, f"{where}.{part}", errs)
        if nk:
            piv = (pivots or {}).get(str(part))
            if piv is not None and any(abs(x) > EPS for x in piv) \
                    and all(abs(nk[-1]["pos"][i] - piv[i]) <= 1e-3 for i in range(3)):
                to_offsets(nk, piv)
                if converted is not None:
                    converted.add(str(part))
            out["tracks"][str(part)] = nk
    g = v.get("generic")
    if g:
        nk = norm_keys(g.get("keys"), f"{where}.generic", errs)
        if nk:
            out["generic"] = {"keys": nk, "span": float(g.get("span", 0)), "order": str(g.get("order", "y"))}
    if v.get("model"):
        nk = norm_keys(v["model"], f"{where}.model", errs)
        if nk:
            out["model"] = nk
    return out


def first_visible(keys):
    """time a track first shows (fade < 0.5), evaluated like the player"""
    t, end = 0.0, keys[-1]["t"]
    while t <= end + EPS:
        if sample(keys, t)[9] < 0.5:
            return round(t, 3)
        t += 0.01
    return None


def resolve_marker(spec, v):
    """'name' -> marker time; 'visible:Part' -> first time Part shows; number -> itself"""
    if isinstance(spec, (int, float)):
        return float(spec)
    spec = str(spec)
    if spec.startswith("visible:"):
        keys = v["tracks"].get(spec[8:])
        return first_visible(keys) if keys else None
    return v["markers"].get(spec)


def apply_fx_markers(bid, vname, v, override, fxm):
    """give the variant the `crown` (and Celestial `accent`) markers the player fires effects on"""
    m = v["markers"]
    for kind in ("crown", "accent"):
        if kind in override:
            t = resolve_marker(override[kind], v)
            if t is not None:
                m[kind] = t
                continue
        if vname == "reduced":
            if kind == "crown":  # the static accent appears as the building settles (exports put their beats at 0)
                m["crown"] = m.get("settle", m.get("crown", round(v["duration"] * 0.6, 3)))
            m.pop("accent", None) if kind == "accent" else None
            continue
        for spec in fxm.get(kind, []):
            t = resolve_marker(spec, v)
            if t is not None:
                m[kind] = t
                break
        if kind == "crown" and "crown" not in m:
            named = [t for k, t in m.items() if k not in ("start", "end", "settle")]
            m["crown"] = max(named) if named else round(v["duration"] * 0.6, 3)
    if vname != "reduced" and "accent" not in m and fxm.get("accent_default"):
        m["accent"] = round(v["duration"] * fxm["accent_default"], 3)
    if "accent" in m and m["accent"] >= m["crown"]:
        del m["accent"]


def buildings_of(data):
    """{id: entry} from either {"buildings": {...}} or top-level ids"""
    if isinstance(data.get("buildings"), dict):
        return data["buildings"]
    return {k: v for k, v in data.items() if isinstance(v, dict) and ("variants" in v or "full" in v)}


def manifest_parts(theme_dir, theme=None):
    """{buildingId: set(anim part names)} from manifest.json, or None when there is no manifest"""
    cands = THEME_MANIFESTS.get(theme) or [os.path.join(theme_dir, "manifest.json")]
    path = next((c for c in cands if os.path.exists(c)), None)
    if path is None:
        return None
    with open(path, encoding="utf-8") as fh:
        man = json.load(fh)
    blds = man.get("buildings", man) if isinstance(man, dict) else {}
    out = {}
    for bid, entry in blds.items():
        if not isinstance(entry, dict):
            continue
        objs = entry.get("objects", entry)
        names = set()
        items = objs.items() if isinstance(objs, dict) else ((o.get("name", ""), o) for o in objs if isinstance(o, dict))
        for name, o in items:
            role = str(o.get("role", "")) if isinstance(o, dict) else ""
            if "_anim_" in name:
                names.add(name.split("_anim_", 1)[1])
            elif role.startswith("anim_"):
                names.add(role[5:])
            elif role == "anim":
                names.add(name)
        out[bid] = names
    return out


# ---------------------------------------------------------------------------------------------------------------------
# validation
def check_track(keys, where, dur, offset_max, errs):
    for a, b in zip(keys, keys[1:]):
        if not b["t"] > a["t"]:
            errs.append(f"{where}: keys not increasing at t={b['t']}")
    for k in keys:
        if k["ease"] not in EASES:
            errs.append(f"{where}: unknown ease {k['ease']}")
        for f in ("pos", "rotDeg", "scale"):
            if len(k[f]) != 3:
                errs.append(f"{where}: {f} not a 3-vector")
        if not (0 <= k["fade"] <= 1):
            errs.append(f"{where}: fade {k['fade']} outside 0..1")
        if not (0.5 <= k["glow"] <= 3):
            errs.append(f"{where}: glow {k['glow']} outside 0.5..3")
        if k["t"] < -EPS:
            errs.append(f"{where}: key before 0")
    # brightness ramps: glow (VertexColor) must ramp; a part fading in at once is only reported (a small piece appearing
    # is not a flash; the player ramps the star-stage lights itself)
    for a, b in zip(keys, keys[1:]):
        jump = a["ease"] == "constant" or b["t"] - a["t"] < MIN_RAMP - EPS
        if b["glow"] > a["glow"] + EPS and jump:
            errs.append(f"{where}: glow rises in {b['t'] - a['t']:.3f} s at t={a['t']} (needs >= {MIN_RAMP} s, not constant)")
        elif b["fade"] < a["fade"] - EPS and jump and WARNINGS is not None:
            WARNINGS.append(f"{where}: pops in at t={b['t'] if a['ease'] == 'constant' else a['t']} (fade jump)")
    # ends at rest by the end marker (for every stagger offset), and stays at rest after
    last = keys[-1]
    if not at_rest(chans(last)):
        errs.append(f"{where}: last key is not the rest pose (pos 0, rot 0, scale 1, fade 0, glow 1): {chans(last)}")
    if last["t"] + offset_max > dur + EPS:
        errs.append(f"{where}: last key {last['t']} + stagger {offset_max} ends after the end marker {dur}")
    for t in (dur, dur + 0.5, dur + 10):
        if not at_rest(sample(keys, t - offset_max)) or not at_rest(sample(keys, t)):
            errs.append(f"{where}: not at rest at t={t}")
            break


def validate_variant(name, v, where, errs, parts):
    dur = v["duration"]
    m = v["markers"]
    if name == "full" and not (FULL_MIN - EPS <= dur <= FULL_MAX + EPS):
        errs.append(f"{where}: full duration {dur} outside {FULL_MIN}..{FULL_MAX} s")
    if name == "reduced" and dur > REDUCED_MAX + EPS:
        errs.append(f"{where}: reduced duration {dur} > {REDUCED_MAX} s")
    for req in ("crown", "end"):
        if req not in m:
            errs.append(f"{where}: missing marker {req}")
    if abs(m.get("end", dur) - dur) > EPS:
        errs.append(f"{where}: end marker {m.get('end')} != duration {dur}")
    for k, t in m.items():
        if not (-EPS <= t <= dur + EPS):
            errs.append(f"{where}: marker {k}={t} outside 0..{dur}")
    if "accent" in m and "crown" in m and not m["accent"] < m["crown"]:
        errs.append(f"{where}: accent {m['accent']} not before crown {m['crown']}")
    for part, keys in v["tracks"].items():
        check_track(keys, f"{where}.tracks.{part}", dur, 0.0, errs)
        if parts is not None and part not in parts:
            errs.append(f"{where}: track '{part}' is not an Anim part of this building in the manifest ({sorted(parts)})")
    g = v.get("generic")
    if g:
        if g["order"] not in ORDERS:
            errs.append(f"{where}.generic: unknown order {g['order']} (use {sorted(ORDERS)})")
        if g["span"] < 0:
            errs.append(f"{where}.generic: negative span")
        for n in range(1, MAX_PARTS + 1):
            offs = stagger_offsets(n, g["span"])
            for i, off in enumerate(offs):
                if not at_rest(sample(g["keys"], dur - off)):
                    errs.append(f"{where}.generic: part {i + 1}/{n} not at rest at the end")
                    break
        check_track(g["keys"], f"{where}.generic", dur, g["span"], errs)
    if v.get("model"):
        check_track(v["model"], f"{where}.model", dur, 0.0, errs)
    if not v["tracks"] and not g and not v.get("model"):
        errs.append(f"{where}: no tracks at all")


def validate_entry(bid, e, errs, parts):
    for name in ("full", "reduced"):
        v = e["variants"].get(name)
        if not v:
            errs.append(f"{bid}: missing variant {name}")
            continue
        validate_variant(name, v, f"{bid}.{name}", errs, parts)
    if parts is not None and e.get("focus") and e["focus"] not in parts:
        errs.append(f"{bid}: focus '{e['focus']}' is not an Anim part")


# ---------------------------------------------------------------------------------------------------------------------
def rel(path):
    try:
        return os.path.relpath(path, ROOT).replace("\\", "/")
    except ValueError:  # another drive
        return path


def load_theme(theme, theme_dir, base, report, errors_out):
    path = os.path.join(theme_dir, "signature_motion.json")
    ids = [b for b in ORDER_IDS if CATALOG[b][0] == theme]
    if not os.path.exists(path):
        for b in ids:
            report[b] = "default (no " + rel(path) + ")"
        return
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    blds = buildings_of(data)
    try:
        parts_by_id = manifest_parts(theme_dir, theme)
    except (OSError, ValueError) as ex:
        print(f"WARN {theme}: manifest unreadable ({ex}); part-name check skipped")
        parts_by_id = None
    for b in ids:
        raw = blds.get(b)
        if raw is None:
            report[b] = "default (id missing from the theme JSON)"
            continue
        errs = []
        WARNINGS.clear()
        bld_markers = raw.get("markers")
        variants_raw = raw.get("variants", {k: raw[k] for k in ("full", "reduced") if k in raw})
        pivots = {}
        for pname, info in (raw.get("pieces") or {}).items():
            if isinstance(info, dict) and isinstance(info.get("pivot"), list) and len(info["pivot"]) == 3:
                pivots[str(pname)] = [float(x) for x in info["pivot"]]
        fxm = FX_MARKERS.get(b, {})
        e = {
            "signature": CATALOG[b][2], "rarity": CATALOG[b][1], "theme": theme, "fx": "signature_" + CATALOG[b][2],
            "source": "authored", "focus": raw.get("focus") or fxm.get("focus"), "variants": {},
        }
        converted = set()
        for name in ("full", "reduced"):
            if name in variants_raw:
                v = norm_variant(variants_raw[name], f"{b}.{name}", errs, bld_markers, pivots, converted)
                if v:
                    apply_fx_markers(b, name, v, raw.get("fxMarkers") or {}, fxm)
                    e["variants"][name] = v
        if converted:
            print(f"note {b}: pos converted from absolute pivots to offsets for {len(converted)} part(s)")
        if e["focus"] and e["variants"].get("full") and e["focus"] not in e["variants"]["full"]["tracks"] \
                and e["focus"] not in pivots:
            print(f"WARN {b}: focus '{e['focus']}' is not a part of this export; using the bounding-box top")
            e["focus"] = None
        # a missing reduced variant is filled from the default (the full one is the authored part that matters)
        if "reduced" not in e["variants"] and "full" in e["variants"]:
            e["variants"]["reduced"] = base[b]["variants"]["reduced"]
            print(f"WARN {b}: no authored reduced variant; using the default reduced variant")
        # authored data without the role-free layers keeps the defaults' whole-model rise (no-Anim-parts fallback)
        for name in ("full", "reduced"):
            v = e["variants"].get(name)
            if v and "model" not in v:
                v["model"] = base[b]["variants"][name]["model"]
        parts = parts_by_id.get(b) if parts_by_id is not None else None
        if parts_by_id is not None and parts is None:
            print(f"WARN {b}: not in the {theme} manifest; part-name check skipped")
        if parts is not None and not parts:
            print(f"WARN {b}: manifest lists no Anim parts; part-name check skipped")
            parts = None
        validate_entry(b, e, errs, parts)
        for w_ in WARNINGS:
            print("WARN", w_)
        WARNINGS.clear()
        if errs:
            for x in errs:
                print("ERROR", x)
            errors_out.extend(errs)
            report[b] = f"default (authored data INVALID: {len(errs)} error(s), see above)"
            continue
        if parts:
            missing = sorted(p for p in parts if p not in e["variants"]["full"]["tracks"])
            if missing and "generic" not in e["variants"]["full"]:
                print(f"WARN {b}: Anim parts without a track stay at rest: {missing}")
        base[b] = e
        report[b] = "authored (" + rel(path) + ")"


# ---------------------------------------------------------------------------------------------------------------------
# Luau output
def num(v):
    v = round(float(v), 4)
    if v == 0:
        return "0"
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def vec(a):
    return "{ " + ", ".join(num(x) for x in a) + " }"


def lstr(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def key_line(k):
    return (f"{{ t = {num(k['t'])}, pos = {vec(k['pos'])}, rotDeg = {vec(k['rotDeg'])}, scale = {vec(k['scale'])}, "
            f"fade = {num(k['fade'])}, glow = {num(k['glow'])}, ease = {lstr(k['ease'])} }},")


def keys_block(w, keys, ind):
    for k in keys:
        w(ind + key_line(k))


def ident_or_str(name):
    import re
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) and name not in ("end", "and", "or", "not", "function", "local", "if", "then", "else", "for", "while", "do", "repeat", "until", "return", "nil", "true", "false", "in", "break", "elseif") else f"[{lstr(name)}]"


def sweep_line(sw):
    s = f"sweep = {{ start = {num(sw['start'])}, span = {num(sw['span'])}, bands = {int(sw['bands'])}"
    if sw.get("pattern"):
        s += f", pattern = {lstr(sw['pattern'])}"
    return s + " },"


def variant_block(w, v, ind):
    w(f"{ind}duration = {num(v['duration'])},")
    ms = sorted(v["markers"].items(), key=lambda kv: (kv[1], kv[0]))
    w(f"{ind}markers = {{ " + ", ".join(f"{ident_or_str(k)} = {num(t)}" for k, t in ms) + " },")
    w(f"{ind}tracks = {{}},")
    if v.get("sweep"):
        w(ind + sweep_line(v["sweep"]))
    if v.get("model"):
        w(f"{ind}model = {{")
        keys_block(w, v["model"], ind + "\t")
        w(f"{ind}}},")


def themes_block(w, themes):
    w("\t-- free-build pass (worker 21): the 12 parametric theme signatures, keyed by signature id. No Anim parts: the")
    w("\t-- whole-model rise (`model`), the stage1_lights sweep (`sweep`: start, span, height bands; lights pattern), the")
    w("\t-- accent marker (sweep rings) and the crown marker. Look in Fx.THEME_FX, sound = Sfx cue `sfx`.")
    w("\tthemes = {")
    for sig, e in themes.items():
        d = e["doc"]
        w(f"\t\t-- {e['theme']} {e['rarity']}: {d['palette']}; {d['motif']}; sound: {d['sound']}")
        w(f"\t\t{sig} = {{")
        w(f"\t\t\ttheme = {lstr(e['theme'])}, rarity = {lstr(e['rarity'])}, fx = {lstr(e['fx'])}, sfx = {lstr(e['sfx'])}, "
          f"lights = {lstr(e['lights'])},")
        w("\t\t\tids = { " + ", ".join(lstr(i) for i in e["ids"]) + " },")
        w("\t\t\tvariants = {")
        for name in ("full", "reduced", "observer"):
            w(f"\t\t\t\t{name} = {{")
            variant_block(w, e["variants"][name], "\t\t\t\t\t")
            w("\t\t\t\t},")
        w("\t\t\t},")
        w("\t\t},")
    w("\t},")


def to_luau(data, report, themes=None):
    L = []
    w = L.append
    w("--!strict")
    w("-- GENERATED by tools/signature_to_luau.py. Do not edit by hand: change the theme exports")
    w("-- (art/export/<theme>_v1/signature_motion.json) or the defaults in the generator, then re-run it.")
    w("-- Plain data for Signature.luau; schema and defaults: docs/SIGNATURES.md.")
    w("-- key = { t, pos (offset from the rest pivot, art axes), rotDeg (CFrame.Angles order, about the pivot),")
    w("--         scale (about the pivot, 1 = rest), fade (0 shown .. 1 hidden), glow (SpecialMesh.VertexColor x, 1 = rest),")
    w("--         ease (of the segment starting at this key) }. Every track ends at rest by the end marker.")
    w("-- generic = one track for every Anim part without its own track, staggered over `span` s in `order`;")
    w("-- model = whole-model rise used when the model has no Anim parts (placeholder art).")
    w("-- Sources:")
    for b in ORDER_IDS:
        w(f"--   {b}: {report[b]}")
    if themes:
        w(f"--   themes: {len(themes)} parametric theme signatures (built in, no motion file): " + ", ".join(themes))
    w("")
    w("return {")
    w("\tversion = 2,")
    if themes:
        themes_block(w, themes)
    w("\tbuildings = {")
    for b in ORDER_IDS:
        e = data[b]
        w(f"\t\t{b} = {{")
        w(f"\t\t\tsignature = {lstr(e['signature'])}, rarity = {lstr(e['rarity'])}, theme = {lstr(e['theme'])}, "
          f"fx = {lstr(e['fx'])}, source = {lstr(e['source'])},")
        if e.get("focus"):
            w(f"\t\t\tfocus = {lstr(e['focus'])},")
        w("\t\t\tvariants = {")
        for name in ("full", "reduced"):
            v = e["variants"][name]
            w(f"\t\t\t\t{name} = {{")
            w(f"\t\t\t\t\tduration = {num(v['duration'])},")
            ms = sorted(v["markers"].items(), key=lambda kv: (kv[1], kv[0]))
            w("\t\t\t\t\tmarkers = { " + ", ".join(f"{ident_or_str(k)} = {num(t)}" for k, t in ms) + " },")
            w("\t\t\t\t\ttracks = {")
            for part, keys in v["tracks"].items():
                w(f"\t\t\t\t\t\t{ident_or_str(part)} = {{")
                keys_block(w, keys, "\t\t\t\t\t\t\t")
                w("\t\t\t\t\t\t},")
            w("\t\t\t\t\t},")
            g = v.get("generic")
            if g:
                w(f"\t\t\t\t\tgeneric = {{ span = {num(g['span'])}, order = {lstr(g['order'])}, keys = {{")
                keys_block(w, g["keys"], "\t\t\t\t\t\t")
                w("\t\t\t\t\t} },")
            if v.get("model"):
                w("\t\t\t\t\tmodel = {")
                keys_block(w, v["model"], "\t\t\t\t\t\t")
                w("\t\t\t\t\t},")
            w("\t\t\t\t},")
        w("\t\t\t},")
        w("\t\t},")
    w("\t},")
    w("}")
    return "\n".join(L) + "\n"


def main():
    base = defaults()
    errs = []
    for bid, e in base.items():
        validate_entry(bid, e, errs, None)
    if errs:
        for x in errs:
            print("ERROR (built-in default)", x)
        sys.exit(2)
    print("built-in defaults: all %d valid (every part / stagger / whole-model track ends at rest)" % len(base))
    themes = theme_entries()
    terrs = validate_themes(themes)
    if terrs:
        for x in terrs:
            print("ERROR (theme signature)", x)
        sys.exit(2)
    for sig, e in themes.items():
        v = e["variants"]
        sw = v["full"]["sweep"]
        print(f"{sig:22s} {e['rarity']:9s} full {v['full']['duration']:.2f}s sweep {sw['start']:.2f}+{sw['span']:.2f}"
              f" x{sw['bands']} crown {v['full']['markers']['crown']:.2f}  observer {v['observer']['duration']:.2f}s"
              f"  reduced {v['reduced']['duration']:.2f}s  lights {e['lights']}")
    report = {}
    authored_errs = []
    for theme, d in THEMES.items():
        load_theme(theme, d, base, report, authored_errs)
    for b in ORDER_IDS:
        v = base[b]["variants"]
        print(f"{b:26s} {base[b]['rarity']:9s} full {v['full']['duration']:.2f}s crown {v['full']['markers']['crown']:.2f}"
              f"  reduced {v['reduced']['duration']:.2f}s  <- {report[b]}")
    if "--check" in sys.argv:
        sys.exit(1 if authored_errs else 0)
    if authored_errs and "--strict" in sys.argv:
        print("--strict: authored data invalid, nothing written")
        sys.exit(1)
    out = to_luau(base, report, themes)
    with open(DST, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    print("wrote", DST, f"({len(out.splitlines())} lines)")
    if authored_errs:
        sys.exit(1)


if __name__ == "__main__":
    main()
