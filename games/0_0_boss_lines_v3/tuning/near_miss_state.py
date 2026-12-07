""""Almost Max Win" Bonus sessions as the player sees them (user 2026-12-07): the Bonus ends with a high multiplier
(x30, x40, ...) or with the last boss of the stage nearly dead, and no Max Win.
usage: python tuning/near_miss_state.py [mode ...]        (LOOKUP_DIR=... to read the lookups from a backup)
Per Bonus (bonusStart .. bonusEnd) of every book, weighted by the published lookup table:
  multi  = the highest spin multiplier of the Bonus (tumbleWin multi: chest / boss multis, Legendary Wild Collect);
           the Global multiplier never moves in the current game, so "ends with a high multi" is read as "had one";
  boss   = the stage's last boss alive at the end with hp / hpMax <= 10% / 20% (the other bosses of the stage dead).
Prints, per mode and tier, the share of sessions over each threshold and the count per Max Win session of the tier."""
import collections
import csv
import io
import json
import os
import sys

import zstandard

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(GAME, "library", "publish_files")
MODES = sys.argv[1:] or ["base", "ante", "super_ante", "feature", "buy3", "buy4", "random_bonus"]
CAP = 25000
MULTI = (10, 20, 30, 40)
HP = (0.1, 0.2)


def sessions(events):
    """[(tier, end multi, last-boss hp share or None, max win)] per Bonus of the book."""
    out, cur = [], None
    for e in events:
        t = e["type"]
        if t == "bonusStart":
            cur = {"tier": e.get("tier"), "multi": 1, "bosses": None}
        elif cur is None:
            continue
        elif t in ("tumbleWin", "wildCollect"):
            cur["multi"] = max(cur["multi"], e.get("multi", 1) or 1)
        elif t == "freeSpinStart":
            cur["multi"] = max(cur["multi"], e.get("globalMult", 1) or 1)
        elif t == "bossState":
            cur["bosses"] = e["bosses"]
        elif t == "bonusEnd":
            alive = [b for b in cur["bosses"] or [] if b["alive"]]
            share = alive[0]["hp"] / alive[0]["hpMax"] if len(alive) == 1 else None
            out.append((cur["tier"], cur["multi"], share, e.get("totalWin", 0) >= CAP))
            cur = None
    return out


def run(mode):
    src = os.environ.get("LOOKUP_DIR", PUB)
    weight = {int(r[0]): int(r[1]) for r in csv.reader(open(os.path.join(src, f"lookUpTable_{mode}_0.csv")))}
    W = sum(weight.values())
    pay = {}
    tot = collections.defaultdict(lambda: collections.Counter())  # tier -> counter (weights)
    books = collections.defaultdict(lambda: collections.Counter())  # tier -> counter (book counts)
    f = open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb")
    for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf8"):
        b = json.loads(line)
        w = weight.get(b["id"], 0)
        mw = b["payoutMultiplier"] >= CAP * 100
        for tier, multi, share, _ in sessions(b["events"]):
            keys = ["all"] + (["maxwin"] if mw else [])
            if not mw:
                keys += [f"multi>={m}" for m in MULTI if multi >= m]
                keys += [f"boss<={int(h * 100)}%" for h in HP if share is not None and share <= h]
                if multi >= 30 or (share is not None and share <= 0.1):
                    keys.append("near (x30+ or boss<=10%)")
            for k in keys:
                tot[tier][k] += w
                books[tier][k] += 1
    print(f"\n{mode}: {W:,} total weight")
    cols = ["maxwin"] + [f"multi>={m}" for m in MULTI] + [f"boss<={int(h * 100)}%" for h in HP] + ["near (x30+ or boss<=10%)"]
    print(f"  {'tier':10s} {'1 in (rounds)':>13s} " + " ".join(f"{c:>24s}" for c in cols))
    for tier in ("bonus", "super", "epic", "legendary", "endless"):
        if tier not in tot:
            continue
        c, n = tot[tier], tot[tier]["all"]
        cells = []
        for k in cols:
            share = c[k] / n if n else 0
            per_mw = c[k] / c["maxwin"] if c["maxwin"] else float("inf")
            cells.append(f"{100 * share:7.3f}% {books[tier][k]:6d}b " + (f"{per_mw:5.1f}/MW" if k != "maxwin" else "        "))
        print(f"  {tier:10s} {W / n if n else 0:13,.0f} " + " ".join(f"{x:>24s}" for x in cells))
    sys.stdout.flush()


if __name__ == "__main__":
    for m in MODES:
        run(m)
