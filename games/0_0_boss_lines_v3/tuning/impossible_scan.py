"""Scan the published Max Win books for events normal play can never produce (user 2026-12-08: "is the generation
allowed?"): a Wild coin event (Wilds have no events since 2026-10-29), a 25,000x chest bag from a chest that is not red,
a 25,000x coin / bag where that tier's table gives 25,000x no weight.
usage: python tuning/impossible_scan.py [publish_dir [mode ...]]"""
import io, json, os, sys
import zstandard
GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.dirname(os.path.dirname(GAME)), GAME]
from game_config import GameConfig
PUB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(GAME, "library", "publish_files")
cfg = GameConfig()


def table(key, name):
    t = cfg.tier_weights.get(key, {}).get(name) if key else None
    return t if t is not None else getattr(cfg, name)


ONLY = sys.argv[2:]  # optional mode names
for m in json.load(open(os.path.join(PUB, "index.json")))["modes"]:
    if ONLY and m["name"] not in ONLY:
        continue
    n, bad = 0, {}
    with open(os.path.join(PUB, m["events"]), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            if '"payoutMultiplier": 2500000' not in line[:60]:
                continue
            n += 1
            b = json.loads(line)
            key = None
            for e in b["events"]:
                t = e["type"]
                if t == "bonusStart":
                    key = e["tier"]
                elif t == "featureSpin":
                    key = {"treasureHunt": "treasure_hunt"}.get(e["feature"], e["feature"])
                elif t in ("wildEvent", "wildEvents"):
                    for w in (e.get("wilds", []) if t == "wildEvents" else [e]):
                        if w.get("event") == "coin":
                            bad["Wild coin event"] = bad.get("Wild coin event", 0) + 1
                elif t == "chestOpened":
                    for g in e.get("gifts", []):
                        if g.get("value", 0) >= 25000:
                            chest = e.get("upgradedTo") or e["chest"]
                            if chest != "red":
                                bad[f"25k bag from {chest} chest"] = bad.get(f"25k bag from {chest} chest", 0) + 1
                            elif not table(key, "chest_tier_bags").get("do", {}).get(25000, 0):
                                bad[f"25k bag, {key} red-chest table has no 25k"] = bad.get(f"25k bag, {key} red-chest table has no 25k", 0) + 1
                elif t == "treasureSymbols":
                    for c in e.get("cells", []):
                        if c.get("kind") == "coin" and (c.get("value") or 0) >= 25000 and not table(key, "coin_value_weights").get(25000.0, 0):
                            bad[f"25k Treasure coin, {key} table has no 25k"] = bad.get(f"25k Treasure coin, {key} table has no 25k", 0) + 1
    print(f"{m['name']:13s} Max Win books {n:5d}  impossible: {bad or 'none'}")
    sys.stdout.flush()
