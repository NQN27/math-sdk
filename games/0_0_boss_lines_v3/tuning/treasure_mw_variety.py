"""How varied the "Treasure + Clover / Golden Clover" Max Win books are (user 2026-12-07: keep that group's high share
but make it more diverse). usage: python tuning/treasure_mw_variety.py [mode ...]
Per Treasure Max Win book: tier, stage of the Max Win Treasure, Clover vs Golden Clover, how many Clovers / Golden,
Magnet, the biggest Clover factor, how many Treasures the session had; weighted by the published lookup."""
import collections
import csv
import io
import json
import os
import sys

import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maxwin_mix import way  # noqa: E402

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(GAME, "library", "publish_files")


def shape(events):
    stage, treasures, clovers, golden, magnet, fmax = None, 0, 0, 0, 0, 1
    for e in events:
        t = e["type"]
        if t == "bossState":
            stage = e.get("stage")
        elif t == "treasureStart":
            treasures += 1
            clovers = golden = magnet = 0
            fmax = 1
        elif t == "treasureSymbols":
            for c in e.get("cells", []):
                k = c.get("kind")
                clovers += k == "clover"
                golden += k == "golden"
                magnet += k == "magnet"
        elif t == "treasureClover":
            fmax = max([fmax] + [c.get("factor", 1) for c in e.get("clovers", [])])
        elif t in ("treasureMaxwin",):
            break
    return stage, treasures, clovers, golden, magnet, fmax


def run(mode):
    rows = {int(r[0]): (int(r[1]), int(r[2])) for r in csv.reader(open(os.path.join(PUB, f"lookUpTable_{mode}_0.csv")))}
    mw = {b: w for b, (w, p) in rows.items() if p >= 2500000}
    keys = collections.defaultdict(collections.Counter)
    n, W, combos = 0, 0, collections.Counter()
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            if '"payoutMultiplier": 2500000' not in line[:60]:
                continue
            b = json.loads(line)
            tier, w = way(b["events"])
            if not w.startswith("Treasure +"):
                continue
            wt = mw.get(b["id"], 0)
            st, tr, cl, go, mg, fm = shape(b["events"])
            n, W = n + 1, W + wt
            keys["tier"][tier] += wt
            keys["stage"][st] += wt
            keys["golden"]["Golden" if go else "Clover only"] += wt
            keys["clovers+golden"][min(cl + go, 4)] += wt
            keys["magnet"]["yes" if mg else "no"] += wt
            keys["treasures in session"][min(tr, 4)] += wt
            combos[(tier, st, "G" if go else "C", min(cl + go, 4))] += wt
    print(f"\n{mode}: {n} Treasure Max Win books")
    for k, c in keys.items():
        print(f"   {k:22s} " + ", ".join(f"{x}: {100 * v / W:.0f}%" for x, v in sorted(c.items(), key=lambda i: -i[1])))
    eff = W * W / sum(v * v for v in combos.values())
    print(f"   distinct (tier, stage, clover kind, count) combos {len(combos)}, effective {eff:.1f}; top 3: "
          + ", ".join(f"{k} {100 * v / W:.0f}%" for k, v in combos.most_common(3)))
    sys.stdout.flush()


if __name__ == "__main__":
    for m in sys.argv[1:] or ["base", "ante", "super_ante", "feature", "buy4", "random_bonus"]:
        run(m)
