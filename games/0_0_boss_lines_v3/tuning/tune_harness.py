"""Per-tier Bonus tuning harness (Boss Lines v3).

usage: python _scratch/tune_harness.py TIER N [overrides.json] [tag]
  TIER       bonus | super | epic | feature_heroic | feature_treasure | base
  overrides  JSON {config_attr: value} applied (dicts are REPLACED) in every worker

Writes _scratch/results/<tag>_<tier>_<timestamp>.csv (one payout per session)
and a .json summary: mean/median/percentiles, Max Win rate, payout split by
source, stage reached, spins per session.
"""
import json
import os
import random
import statistics
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
SDK = os.path.dirname(os.path.dirname(GAME))
# worker processes (designer 2026-10-08: keep the machine usable; override with TUNE_PROCS)
PROCS = int(os.environ.get("TUNE_PROCS", "2"))
# first session index (seed); run a long job as several chunks with different TUNE_START, then
# merge them with tuning/merge_runs.py (keeps RAM low; same results as one long run)
START = int(os.environ.get("TUNE_START", "0"))


def _setup(overrides):
    for p in (SDK, GAME):
        if p not in sys.path:
            sys.path.insert(0, p)
    from gamestate import GameState
    from game_config import GameConfig
    from src.wins.win_manager import WinManager
    cfg = GameConfig()
    reel_specs = overrides.pop("_reel_specs", None) if isinstance(overrides, dict) else None
    if reel_specs:  # rebuild reels in memory with modified gen_reels specs
        import gen_reels
        for name, spec in reel_specs.items():
            # a new reel name copies the spec of spec["from"] (e.g. a Super stage-1 reel built from BON_S1)
            full = {**gen_reels.REEL_SPECS[spec.get("from", name)], **{k: v for k, v in spec.items() if k != "from"}}
            cfg.reels[name] = [gen_reels.build_column(name, c, full) for c in range(6)]
    # {"_reel_weights": {"base": {"BR0N": 0.98, "BR0W": 0.02}}}: base-game reel mix of a bet mode (natB tuning,
    # 2026-12-11: cold / warm / hot Scatter reels); applies to every distribution of the mode
    reel_weights = overrides.pop("_reel_weights", None) if isinstance(overrides, dict) else None
    for bm in cfg.bet_modes if reel_weights else []:
        if bm.get_name() in reel_weights:
            for d in bm.get_distributions():
                d._conditions["reel_weights"] = {**d._conditions["reel_weights"],
                                                 cfg.basegame_type: dict(reel_weights[bm.get_name()])}
    def numkeys(base, table):  # JSON keys are strings; match the base table's key types (recursively)
        if not (isinstance(base, dict) and isinstance(table, dict)):
            return table
        if base and all(isinstance(x, (int, float)) for x in base):
            ints = all(isinstance(x, int) for x in base)
            table = {(int(float(k)) if ints and float(k).is_integer() else float(k)): w for k, w in table.items()}
        sub = next(iter(base.values()), None)
        return {k: numkeys(base.get(k, sub), v) for k, v in table.items()}
    if "tier_weights" in overrides:
        overrides["tier_weights"] = {
            # a table whose config default is None (e.g. wild_coin_value_weights) takes the coin table's key types
            tier: {name: numkeys(getattr(cfg, name) if getattr(cfg, name) is not None else cfg.coin_value_weights, table)
                   for name, table in tables.items()}
            for tier, tables in overrides["tier_weights"].items()}
    def autokeys(table):  # config default is an empty dict: numeric JSON keys -> numbers (recursively)
        if not isinstance(table, dict):
            return table
        num = lambda k: (int(float(k)) if float(k).is_integer() else float(k)) if isinstance(k, str) and k.replace(".", "", 1).isdigit() else k
        return {num(k): autokeys(v) for k, v in table.items()}
    for k, v in overrides.items():
        if not hasattr(cfg, k):  # a flag removed from the game (e.g. lit_decay / lit_steer, 2026-10-25)
            if v not in ({}, [], (), None):
                print(f"tune_harness: override {k} ignored - no such config value any more", file=sys.stderr)
            continue
        cur = getattr(cfg, k)
        def num_keys(t):  # does the config table use numeric keys anywhere (e.g. boss_hp_offset {"boss3": {1: -5}})?
            return isinstance(t, dict) and any(isinstance(x, (int, float)) or num_keys(y) for x, y in t.items())
        if isinstance(v, dict) and (cur == {} or num_keys(cur)):
            v = autokeys(v)
        if isinstance(cur, dict) and isinstance(v, dict):
            v = {(float(kk) if isinstance(next(iter(cur), None), (int, float)) and not isinstance(kk, (int, float))
                  else kk): vv for kk, vv in v.items()}
            v = {(int(kk) if isinstance(kk, float) and kk.is_integer() and all(isinstance(x, int) for x in cur)
                  else kk): vv for kk, vv in v.items()}
        setattr(cfg, k, v)
    gs = GameState(cfg)
    gs.win_manager = WinManager(cfg.basegame_type, cfg.freegame_type, cfg.wincap)
    return gs, cfg


def _one(gs, cfg, tier, i):
    random.seed(zlib.crc32(tier.encode()) % 99991 * 1_000_003 + i)  # stable across processes
    if tier == "base":
        gs.betmode, gs.criteria = "base", "basegame"
        gs.reset_book()
        gs.run_base_spin(gs.get_current_distribution_conditions())
        return
    gs.betmode, gs.criteria = "buy3", "freegame"
    gs.reset_book()
    if tier.startswith("feature"):
        gs.betmode, gs.criteria = "feature", "basegame"
        cfg.feature_heroic_chance = 1.0 if tier == "feature_heroic" else 0.0
        gs.run_feature_spin(gs.get_current_distribution_conditions())
        return
    n = {"bonus": 3, "super": 4, "epic": 5, "legendary": 6}[tier]
    gs.floor_rerolls = 0
    for _ in range(10000):  # bonus_min_total_win_mode "reject": a Bonus under the floor is simulated again
        cols = random.sample(range(6), n)
        trigger = {(c, random.randrange(5)) for c in cols}
        gs.run_bonus(tier, trigger)
        if not getattr(gs, "bonus_below_floor", False):
            return
        gs.rejected = getattr(gs, "rejected", 0) + 1
        gs.reset_book()


def _diag_new():
    return {"conn_hist": {}, "conn_zero": {}, "spins": 0, "zero_spins": 0, "zero_streak_hist": {},
            "stage_clears_hist": {}, "treasure_kinds": {}, "clover_factor": {}, "golden_factor": {},
            "global_factor": {}, "treasure_paid": [], "topups": 0, "topup_paid": 0.0, "maxwin_src": {},
            "wild_events": {}, "chest_tiers": {}, "wildmult_extra": 0.0, "rejected": 0}


def _bump(d, k, v=1):
    d[str(k)] = d.get(str(k), 0) + v


def _diag_session(diag, ev):
    """Per-spin connection counts, dead spins, stage clears, Treasure symbol mix."""
    conn, clears, streak, worst = 0, 0, 0, 0
    for e in ev:
        t = e["type"]
        if t == "destroy" and e.get("cause") == "connect":
            conn += 1
        elif t == "spinEnd":
            diag["spins"] += 1
            _bump(diag["conn_hist"], conn)
            zero = e["spinWin"] == 0
            if zero:
                diag["zero_spins"] += 1
                _bump(diag["conn_zero"], conn)
                streak += 1
                worst = max(worst, streak)
            else:
                streak = 0
            clears += bool(e["stageCleared"])
            conn = 0
        elif t == "treasureSymbols":
            for c in e["cells"]:
                _bump(diag["treasure_kinds"], c["kind"])
                if c["kind"] in ("clover", "golden", "global"):
                    _bump(diag[c["kind"] + "_factor"], c["value"])
        elif t == "treasureEnd":
            diag["treasure_paid"].append(e["paid"])
        elif t == "wildEvent":
            _bump(diag["wild_events"], e["event"])
        elif t == "lineWins":  # extra line pay caused by Wild multipliers (part of "lines")
            diag["wildmult_extra"] += sum(w["win"] * (1 - 1 / w["wildMult"]) for w in e["wins"] if w["wildMult"] > 1)
        elif t == "chestOpened":
            _bump(diag["chest_tiers"], e.get("upgradedTo") or e["chest"])
        elif t == "bonusMinWin":
            diag["topups"] += 1
            diag["topup_paid"] += e["topUp"]
    _bump(diag["stage_clears_hist"], clears)
    _bump(diag["zero_streak_hist"], worst)


def worker(args):
    tier, start, n, overrides = args
    overrides = json.loads(json.dumps(overrides))
    gs, cfg = _setup(overrides)
    out = []
    diag = _diag_new()
    for i in range(start, start + n):
        _one(gs, cfg, tier, i)
        from game_events import flat_events
        ev = list(flat_events(gs.book.events))
        src = {"lines": 0.0, "wildcoin": 0.0, "chest": 0.0, "treasure": 0.0}
        stage, spins, treasures = None, 0, 0
        pend_lines = pend_bags = 0.0
        for e in ev:
            t = e["type"]
            if t == "lineWins" and e.get("pending"):  # tumble mode: paid later x the Global (tumbleWin)
                pend_lines += e["total"]
            elif t == "lineWins":
                src["lines"] += e["total"]
            elif t == "tumbleWin":  # split the spin's Global-multiplied pay between its line pay and its money bags
                b = pend_lines + pend_bags
                if b > 0:
                    src["lines"] += e["paid"] * pend_lines / b
                    src["chest"] += e["paid"] * pend_bags / b
                pend_lines = pend_bags = 0.0
            elif t == "spinEnd":
                pend_lines = pend_bags = 0.0
            elif t == "wildEvent" and e["event"] == "coin":
                src["wildcoin"] += e["paid"]
            elif t == "chestOpened":
                src["chest"] += sum(g.get("paid", 0) for g in e["gifts"])
                pend_bags += sum(g.get("value", 0) for g in e["gifts"] if g.get("pending"))
            elif t == "treasureStart":
                treasures += 1
            elif t == "freeSpinStart":
                spins += 1
                stage = e["stage"]
        # Treasure = everything not paid by lines / Wild coins / chests (covers
        # a Treasure that ends early on Maxwin, whose payout has no treasureEnd)
        src["treasure"] = max(0.0, gs.win_manager.running_bet_win - src["lines"] - src["wildcoin"] - src["chest"])
        out.append({"win": gs.win_manager.running_bet_win, "maxwin": gs.wincap_triggered,
                    "src": src, "stage": stage, "spins": spins, "treasures": treasures})
        _diag_session(diag, ev)
        if gs.wincap_triggered:
            from maxwin_sources import classify
            _bump(diag["maxwin_src"], classify(ev, gs.win_manager.running_bet_win, cfg.wincap))
    diag["rejected"] = getattr(gs, "rejected", 0)  # Bonuses thrown away under the floor (reject mode)
    return out, diag


def _diag_merge(parts):
    tot = _diag_new()
    for d in parts:
        for k, v in d.items():
            if isinstance(v, dict):
                for kk, vv in v.items():
                    tot[k][kk] = tot[k].get(kk, 0) + vv
            elif isinstance(v, list):
                tot[k].extend(v)
            else:
                tot[k] += v
    tp = tot.pop("treasure_paid")
    tot["treasure_count"] = len(tp)
    tot["treasure_paid_mean"] = sum(tp) / len(tp) if tp else 0.0
    for k in ("conn_hist", "conn_zero", "zero_streak_hist", "stage_clears_hist", "clover_factor",
              "golden_factor", "global_factor", "maxwin_src", "wild_events", "chest_tiers"):
        tot[k] = dict(sorted(tot[k].items(), key=lambda kv: (float(kv[0]) if kv[0].replace(".", "", 1).isdigit() else -kv[1])))
    return tot


def main():
    tier, n = sys.argv[1], int(sys.argv[2])
    overrides = json.load(open(sys.argv[3])) if len(sys.argv) > 3 and sys.argv[3] != "-" else {}
    tag = sys.argv[4] if len(sys.argv) > 4 else "run"
    procs = PROCS
    chunk = n // procs
    t0 = time.time()
    with Pool(procs) as pool:
        parts = pool.map(worker, [(tier, START + k * chunk, chunk, overrides) for k in range(procs)])
    rows = [r for p, _ in parts for r in p]
    diag = _diag_merge([d for _, d in parts])
    wins = sorted(r["win"] for r in rows)
    N = len(wins)

    def pct(p):
        return wins[min(N - 1, int(N * p / 100))]

    src = {k: sum(r["src"][k] for r in rows) / N for k in rows[0]["src"]}
    stages = {}
    for r in rows:
        stages[str(r["stage"])] = stages.get(str(r["stage"]), 0) + 1
    summary = {
        "tier": tier, "n": N, "tag": tag, "start": START, "overrides": overrides,
        "mean": sum(wins) / N, "median": statistics.median(wins),
        "p": {p: pct(p) for p in (10, 25, 50, 75, 90, 95, 99, 99.9)},
        "maxwin_rate": sum(r["maxwin"] for r in rows) / N,
        "maxwin_count": sum(r["maxwin"] for r in rows),
        "source_mean": src,
        "last_stage_pct": {k: round(100 * v / N, 2) for k, v in sorted(stages.items())},
        "spins_mean": statistics.mean(r["spins"] for r in rows),
        "treasures_mean": statistics.mean(r["treasures"] for r in rows),
        "seconds": round(time.time() - t0, 1),
        "diag": diag,
    }
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    base = os.path.join(HERE, "results", f"{tag}_{tier}_{stamp}")
    with open(base + ".csv", "w") as f:
        f.write("\n".join(f"{w:.2f}" for w in (r["win"] for r in rows)))
    json.dump(summary, open(base + ".json", "w"), indent=1)
    mw = summary["maxwin_count"]
    print(f"[{tag}] {tier} n={N} mean={summary['mean']:.2f} median={summary['median']:.2f} "
          f"p90={summary['p'][90]:.1f} p99={summary['p'][99]:.1f} "
          f"MaxWin={mw}/{N} (1 in {N / mw:.0f})" if mw else
          f"[{tag}] {tier} n={N} mean={summary['mean']:.2f} median={summary['median']:.2f} "
          f"p90={summary['p'][90]:.1f} p99={summary['p'][99]:.1f} MaxWin=0/{N}")
    print("   source:", {k: round(v, 2) for k, v in src.items()},
          "| spins", round(summary["spins_mean"], 2), "| treasures", round(summary["treasures_mean"], 2),
          "| last stage %", summary["last_stage_pct"], f"| {summary['seconds']}s")
    print("   saved", base + ".json")


if __name__ == "__main__":
    main()
