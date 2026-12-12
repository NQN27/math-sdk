"""Reel strip generator for Boss Lines v3 (6 columns x 5 rows).

Structure follows Proposal_2026-10-06.docx; every DENSITY below is a
placeholder until tuning.

  * Six independent columns, one RNG stream per (file, column).
  * Symbols: L1-L4, H1-H5, W, SC, weapons AR (arrow) / BM (bomb) /
    SW (sword) / LT (lightning).
  * Each Bonus stage reel leaves out the low symbols that stage removes
    (stage 2 no L1, stage 3 no L1-L2, ..., stage 5 and Endless no L at all).
  * Specials (SC and weapons) are PLACED with circular spacing so a 5-row
    window never shows two in one column (Scatter: max 1 per column).
  * The Heroic reel has no Scatter (Heroic spin never shows Scatter).

Run from this folder:  python gen_reels.py   (reproducible: fixed seeds)
"""
import os
import random
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REELS_DIR = os.path.join(HERE, "reels")
N_COLS = 6
N_ROWS_STRIP = 300

LOWS = ["L1", "L2", "L3", "L4"]
SHAPE = {"L1": 60, "L2": 52, "L3": 46, "L4": 40, "H1": 22, "H2": 17, "H3": 12, "H4": 8, "H5": 5}
WEAPON_MIX = {"AR": 35, "BM": 25, "SW": 25, "LT": 15}
# Section 7: columns 4-6 carry slightly more Arrows (boss 3 / boss 2's right
# half), so every boss is about equally likely to be the last one killed.
ARROW_BOOST_COLS = {3: 1.4, 4: 1.4, 5: 1.4}

# (wild %, scatter %, weapon %) per reel. Placeholders.
# Bonus reels: 1 Scatter per column (0.34%). At 1% (3 per column) a Bonus
# spin collected ~1.38 extra spins on average (every refilled cell can draw a
# Scatter), so the Bonus never ran out of spins - see README.
REEL_SPECS = {  # accepted 2026-11-11: Normal LH8 (BON_S*), Super SP17 (SUPX_*), Epic EP34 (EPX_*); older f17 reels kept
    "BR0": dict(removed=0, wild=1.3, sc=0.9, weapon=0.3, weapon_per_reel=True, shape={'L1': 50, 'L2': 48, 'L3': 46, 'L4': 44, 'H1': 22, 'H2': 17, 'H3': 12, 'H4': 8, 'H5': 5}),  # BS15 (2026-11-30)
    "ANTE": dict(removed=0, wild=1.7, sc=2.0, weapon=0.45, weapon_per_reel=True, shape={'L1': 50, 'L2': 48, 'L3': 46, 'L4': 44, 'H1': 22, 'H2': 17, 'H3': 12, 'H4': 8, 'H5': 5}),  # BS16 (2026-11-30)
    # option A (user 2026-12-10): base / ante spins get their own reels, tuned so natural play sits near the optimizer
    # fences; BR0 stays for Treasure hunt and the buy modes' trigger boards, ANTE for Super Ante
    # natB (2026-12-11, user: fix base Bonus rate + base-game pay): base / ante spins draw one of three reels per spin
    # (game_config base_reel_mix): cold (most spins), warm (Super) and hot (Epic / Legendary) Scatter density, same
    # symbols; seg 4 + wild 0.15 bring the base-game pay per win to the optimizer fence (tuning/results/natB_m1_*.txt)
    "BR0N": dict(removed=0, wild=0.15, sc=0.6667, col_sc={'0': 0.6667, '1': 0.6667, '2': 0.6667, '3': 0.3333, '4': 0.6667, '5': 0.3333}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 cold
    "BR0W": dict(removed=0, wild=0.15, sc=3.3333, col_sc={}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 warm
    "BR0H": dict(removed=0, wild=0.15, sc=14.6667, col_sc={}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 hot
    "ANTEN": dict(removed=0, wild=0.15, sc=1.3333, col_sc={'0': 1.3333, '1': 1.3333, '2': 1.3333, '3': 1.3333, '4': 1.6667, '5': 1.3333}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 cold
    "ANTEW": dict(removed=0, wild=0.15, sc=4.6667, col_sc={}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 warm
    "ANTEH": dict(removed=0, wild=0.15, sc=15.0, col_sc={}, weapon=0.1, weapon_per_reel=True, shape={'L1': 46, 'L2': 44, 'L3': 42, 'L4': 40, 'H1': 34.5, 'H2': 29.9, 'H3': 25.3, 'H4': 20.7, 'H5': 16.1}, groups=[['L1', 'L4', 'H2'], ['L2', 'H3', 'H5'], ['L3', 'H1', 'H4']], seg=4),  # natB m1 hot
    "HERO": dict(removed=4, wild=0.8, sc=0.0, weapon=0.3, weapon_per_reel=True),  # Heroic HR30 (2026-11-19) + weapons
    "BON_S1": dict(removed=0, wild=1.7, sc=0.34, weapon=1.9, shape={'L1': 40, 'L2': 40, 'L3': 40, 'L4': 40, 'H1': 24, 'H2': 23, 'H3': 21, 'H4': 19, 'H5': 16}, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}, weapon_adjust={'0': {'BM': -1, 'SW': -1}, '1': {'BM': -1, 'SW': -1}, '2': {'BM': -1, 'SW': -1}, '3': {'BM': -1}, '4': {'BM': -1}, '5': {'BM': -1}}),
    "BON_S2": dict(removed=1, wild=1.8, sc=0.34, weapon=3.3, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}, weapon_adjust={'0': {'LT': -1}, '1': {'LT': -1}, '2': {'LT': -1}, '3': {'LT': -1}, '4': {'LT': -1}, '5': {'LT': -1}}),
    "BON_S3": dict(removed=2, wild=1.0, sc=0.34, weapon=4.0, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "BON_S4": dict(removed=3, wild=0.4, sc=0.34, weapon=4.3, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "BON_S5": dict(removed=4, wild=0.4, sc=0.34, weapon=4.3, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "BON_E": dict(removed=4, wild=0.8, sc=0.34, weapon=0.0),
    "SUP_S2": dict(removed=1, wild=1.8, sc=0.34, weapon=0.1),
    "SUP_S3": dict(removed=2, wild=1.2, sc=0.34, weapon=0.05),
    "SUP_S4": dict(removed=3, wild=0.3, sc=0.34, weapon=0.0),
    "SUP_S5": dict(removed=4, wild=0.3, sc=0.34, weapon=0.0),
    "SUP_E": dict(removed=4, wild=0.3, sc=0.34, weapon=0.0),
    "EPI_S3": dict(removed=2, wild=2.0, sc=0.34, weapon=0.0, shape={'L1': 30, 'L2': 30, 'L3': 30, 'L4': 30, 'H1': 28, 'H2': 26, 'H3': 24, 'H4': 22, 'H5': 20}),
    "EPI_S4": dict(removed=3, wild=1.6, sc=0.34, weapon=0.0, shape={'L1': 30, 'L2': 30, 'L3': 30, 'L4': 30, 'H1': 28, 'H2': 26, 'H3': 24, 'H4': 22, 'H5': 20}),
    "EPI_S5": dict(removed=4, wild=1.6, sc=0.34, weapon=0.0, shape={'L1': 30, 'L2': 30, 'L3': 30, 'L4': 30, 'H1': 28, 'H2': 26, 'H3': 24, 'H4': 22, 'H5': 20}),
    "EPI_E": dict(removed=4, wild=1.6, sc=0.34, weapon=0.0, shape={'L1': 30, 'L2': 30, 'L3': 30, 'L4': 30, 'H1': 28, 'H2': 26, 'H3': 24, 'H4': 22, 'H5': 20}),
    "SUPX_S1": dict(removed=0, wild=1.7, sc=0.34, weapon=2.4, shape={'L1': 40, 'L2': 40, 'L3': 40, 'L4': 40, 'H1': 24, 'H2': 23, 'H3': 21, 'H4': 19, 'H5': 16}, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}, weapon_adjust={'0': {'BM': -1}, '1': {'BM': -1}, '2': {'BM': -1}, '3': {'BM': -1}, '4': {'BM': -1}, '5': {'BM': -1}}),
    "SUPX_S2": dict(removed=1, wild=1.8, sc=0.34, weapon=3.4, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "SUPX_S3": dict(removed=2, wild=1.0, sc=0.34, weapon=4.0, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "SUPX_S4": dict(removed=3, wild=0.4, sc=0.34, weapon=4.3, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "SUPX_S5": dict(removed=4, wild=0.4, sc=0.34, weapon=4.3, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "SUPX_E": dict(removed=4, wild=0.4, sc=0.34, weapon=2.0, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_S1": dict(removed=0, wild=1.7, sc=0.45, weapon=2.4, shape={'L1': 40, 'L2': 40, 'L3': 40, 'L4': 40, 'H1': 24, 'H2': 23, 'H3': 21, 'H4': 19, 'H5': 16}, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_S2": dict(removed=1, wild=1.7, sc=0.45, weapon=4.0, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_S3": dict(removed=2, wild=1.2, sc=0.45, weapon=2.2, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_S4": dict(removed=3, wild=0.4, sc=0.45, weapon=2.2, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_S5": dict(removed=4, wild=0.4, sc=0.45, weapon=2.2, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
    "EPX_E": dict(removed=4, wild=0.4, sc=0.45, weapon=2.2, arrow_boost={'3': 1.5, '4': 1.5, '5': 1.5}),
}
# Legendary WY66 (accepted 2026-11-30): ways reels built from the BON stage reels; all 9 symbols, odd columns mostly
# low symbols / even columns mostly high symbols (fewer connections, 2-3 ways per win), weapons 6%, Wild 2.0 / 2.3%.
_LEG_LOW = {"L1": 40, "L2": 40, "L3": 40, "L4": 40, "H1": 1.5, "H2": 1.5, "H3": 1.5, "H4": 1.5, "H5": 1.5}
_LEG_HIGH = {"L1": 1.5, "L2": 1.5, "L3": 1.5, "L4": 1.5, "H1": 40, "H2": 35, "H3": 30, "H4": 25, "H5": 20}
for _k, _src, _wild in ((1, "BON_S1", 2.0), (2, "BON_S2", 2.3), (3, "BON_S3", 2.3), (4, "BON_S4", 2.3),
                        (5, "BON_S5", 2.0), (6, "BON_E", 2.0)):
    REEL_SPECS[f"LEG_{_k}"] = {**REEL_SPECS[_src], "wild": _wild, "removed": 0, "weapon": 6.0,
                               "col_shape": {str(c): (_LEG_LOW if c % 2 == 0 else _LEG_HIGH) for c in range(6)}}
# Legendary CN39 (accepted 2026-12-05): natural reels (no column stripes) built from LEG_*; LEGH = high-Wild reels
# (early spins), LEGL = low-Wild reels (Bonus already high), LEGC = catch-up reels for a Bonus behind its floor
# (game_config.wild_phases).
_LEG_SHAPE = {"L1": 40, "L2": 40, "L3": 40, "L4": 40, "H1": 24, "H2": 23, "H3": 21, "H4": 19, "H5": 16}
for _p, _wild in (("LEGH", 1.3), ("LEGL", 0.25), ("LEGC", 4.0)):
    for _k in range(1, 7):
        REEL_SPECS[f"{_p}_{_k}"] = {**REEL_SPECS[f"LEG_{_k}"], "wild": _wild, "col_shape": {}, "shape": _LEG_SHAPE}


def seed_for(name, col):
    return zlib.crc32(f"v3:{name}:{col}".encode()) & 0xFFFFFFFF


def place_specials(n, counts, rng, gap=5):
    items = [s for s, k in counts.items() for _ in range(k)]
    rng.shuffle(items)
    placed = {}
    for sym in items:
        for _ in range(500):
            row = rng.randrange(n)
            if all(min((row - r2) % n, (r2 - row) % n) >= gap for r2 in placed):
                placed[row] = sym
                break
        else:
            raise RuntimeError(f"cannot place {sym} in {n} rows with gap {gap}")
    return placed


def reel_weapons(name, spec):
    """weapon_per_reel (user 2026-12-07: weapons DO appear in base / ante / Heroic): a low weapon % counted per column
    rounds every weapon type to 0 (0.3% = 0.9 weapons per column). Count the reel's weapons over all its columns
    instead, split them by WEAPON_MIX (largest remainder) and deal them over the columns: [{symbol: count}] per column."""
    total = round(spec["weapon"] / 100 * N_ROWS_STRIP * N_COLS)
    ratio = sum(WEAPON_MIX.values())
    exact = {s: total * r / ratio for s, r in WEAPON_MIX.items()}
    counts = {s: int(x) for s, x in exact.items()}
    for s in sorted(exact, key=lambda s: exact[s] - counts[s], reverse=True)[: total - sum(counts.values())]:
        counts[s] += 1
    rng = random.Random(seed_for(name, "weapons"))
    syms = [s for s, k in counts.items() for _ in range(k)]
    rng.shuffle(syms)
    cols = list(range(N_COLS))
    rng.shuffle(cols)
    out = [{} for _ in range(N_COLS)]
    for i, s in enumerate(syms):
        c = cols[i % N_COLS]
        out[c][s] = out[c].get(s, 0) + 1
    return out


def build_column(name, col, spec):
    rng = random.Random(seed_for(name, col))
    n = N_ROWS_STRIP
    counts = {}
    sc = spec.get("col_sc", {}).get(str(col), spec["sc"])  # per-column Scatter % (option A tuning, 2026-12-10)
    if sc > 0:
        counts["SC"] = max(1, round(sc / 100 * n))
    if spec.get("weapon_per_reel"):
        counts.update(reel_weapons(name, spec)[col])
    total_w = 0 if spec.get("weapon_per_reel") else round(spec["weapon"] / 100 * n)
    mix = dict(WEAPON_MIX)
    boost = {int(k): v for k, v in spec.get("arrow_boost", ARROW_BOOST_COLS).items()}  # per reel (tuning, 2026-11-02)
    mix["AR"] *= boost.get(col, 1.0)
    ratio = sum(mix.values())
    for sym, r in mix.items():
        k = round(total_w * r / ratio)
        if k:
            counts[sym] = k
    for sym, dk in spec.get("weapon_adjust", {}).get(str(col), {}).items():  # exact +/- per column (tuning, 2026-11-03)
        counts[sym] = max(0, counts.get(sym, 0) + dk)
    placed = place_specials(n, counts, rng)
    # optional per-reel symbol shape (tuning); default SHAPE
    shape = spec.get("col_shape", {}).get(str(col)) or spec.get("shape", SHAPE)  # per-column shape (Legendary ways)
    shape = {k: v for k, v in shape.items() if k not in LOWS[: spec["removed"]]}
    n_fill = n - len(placed)
    n_wild = min(n_fill, round(spec["wild"] / 100 * n))
    # symbols in runs of `stack` (Legendary ways, 2026-11-30: fewer symbols per window); a [lo, hi] range draws each
    # run's length; a dict gives it per column {col: n or [lo, hi]}
    stack = spec.get("stack", 1)
    if isinstance(stack, dict):
        stack = stack.get(str(col), stack.get(col, 1))
    lo, hi = (stack, stack) if isinstance(stack, int) else stack
    groups = spec.get("groups")  # Legendary ways (2026-11-30): the strip alternates segments of `seg` cells, each drawn
    if groups:                   # only from one symbol group, so neighbouring reels often show different groups (dead)
        seg, out, g = spec.get("seg", 8), [], (col + rng.randrange(len(groups))) % len(groups)
        while len(out) < n_fill - n_wild:
            pool = {k: v for k, v in shape.items() if k in groups[g % len(groups)]}
            out += rng.choices(list(pool), weights=list(pool.values()), k=min(seg, n_fill - n_wild - len(out)))
            g += 1
        for _ in range(n_wild):  # Wilds as single cells at random spots
            out.insert(rng.randrange(len(out) + 1), "W")
        filler = out
    elif hi > 1:
        blocks, need = [["W"]] * n_wild, n_fill - n_wild
        while need > 0:
            k = min(rng.randint(lo, hi), need)
            blocks.append([rng.choices(list(shape), weights=list(shape.values()))[0]] * k)
            need -= k
        rng.shuffle(blocks)
        filler = [x for b in blocks for x in b]
    else:
        filler = ["W"] * n_wild + rng.choices(list(shape), weights=list(shape.values()), k=n_fill - n_wild)
        rng.shuffle(filler)
    it = iter(filler)
    return [placed[r] if r in placed else next(it) for r in range(n)]


def main(names=()):
    """python gen_reels.py [REEL ...]: rebuild only the named reels (default: all)."""
    os.makedirs(REELS_DIR, exist_ok=True)
    for name, spec in REEL_SPECS.items():
        if names and name not in names:
            continue
        cols = [build_column(name, c, spec) for c in range(N_COLS)]
        with open(os.path.join(REELS_DIR, f"{name}.csv"), "w", newline="") as f:
            for r in range(N_ROWS_STRIP):
                f.write(",".join(cols[c][r] for c in range(N_COLS)) + "\n")
    print("wrote", ", ".join(names or REEL_SPECS), "to", REELS_DIR)


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
