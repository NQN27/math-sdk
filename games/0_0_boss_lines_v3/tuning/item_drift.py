"""How much the published weights shift how often items appear (user 2026-12-09).
usage: python tuning/item_drift.py [publish_dir] [mode ...]   (default library/publish_files, all 7 modes)

Per mode and per part of the game (base spins, each Bonus tier, Heroic / Treasure hunt), for every item key of
event_census.py (weapons, chest coins/bags, Treasure kinds, Wild events, powers ...):
  sim  = mean count per round over the generated books, Max Win books left out (forced / boosted, not natural play);
  live = mean count per round with the lookup weights (what a player sees, Max Win books included).
A round is put in the group of its Bonus tier (or "base" when it has no Bonus), so the forced Bonus share of the books
does not count as drift; 0x rounds form their own group too (book quotas and "0" fences set their share).
Lines with |live/sim - 1| > 20% and at least 200 sim rounds carrying the item are marked "!"."""
import collections
import csv
import io
import json
import os
import sys

import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from event_census import keys  # noqa: E402

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
PUB = args.pop(0) if args and os.path.isdir(args[0]) else os.path.join(GAME, "library", "publish_files")
MODES = args or ["base", "ante", "super_ante", "feature", "buy3", "buy4", "random_bonus"]
SKIP = ("win ", "bonusStart", "stage=", "bossDefeated", "destroy cause", "feature=")  # not items
TOL, MIN_N = 0.20, 200


def drift(mode):
    weight = {int(b): int(w) for b, w, _ in csv.reader(open(os.path.join(PUB, f"lookUpTable_{mode}_0.csv")))}
    sim = collections.defaultdict(collections.Counter)  # group -> key -> count
    live = collections.defaultdict(collections.Counter)
    has = collections.defaultdict(collections.Counter)  # group -> key -> sim rounds carrying it
    n_sim, w_tot = collections.Counter(), collections.Counter()
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            book = json.loads(line)
            tier, group, cnt = "base", "base", collections.Counter()
            for e in book["events"]:
                if e["type"] == "bonusStart":
                    tier = group = e.get("tier")
                elif e["type"] == "featureSpin":
                    tier = group = e.get("feature")
                cnt.update(k for k in keys(e, tier) if not k.startswith(SKIP))
            if book["payoutMultiplier"] == 0:  # the "0" fences set the 0x share, not the books' quotas: own group
                group += " 0x"
            w = weight[book["id"]]
            w_tot[group] += w
            for k, c in cnt.items():
                live[group][k] += w * c
            if book["payoutMultiplier"] < 2_500_000:
                n_sim[group] += 1
                for k, c in cnt.items():
                    sim[group][k] += c
                    has[group][k] += 1
    flagged = 0
    for g in sorted(w_tot, key=lambda g: -w_tot[g]):
        if not n_sim[g] or not w_tot[g]:
            continue
        print(f"\n{mode} / {g}: {n_sim[g]:,} sim rounds, live share {w_tot[g] / sum(w_tot.values()):.4%}")
        rows = []
        for k in set(sim[g]) | set(live[g]):
            s, lv = sim[g][k] / n_sim[g], live[g][k] / w_tot[g]
            r = lv / s if s else float("inf")
            mark = "!" if has[g][k] >= MIN_N and abs(r - 1) > TOL else " "
            flagged += mark == "!"
            rows.append((mark, k, s, lv, r))
        for mark, k, s, lv, r in sorted(rows, key=lambda t: (t[0] != "!", -t[2])):
            print(f"  {mark} {k:45s} sim {s:10.4f}  live {lv:10.4f}  x{r:6.2f}")
    return flagged


if __name__ == "__main__":
    total = 0
    for m in MODES:
        total += drift(m)
        sys.stdout.flush()
    print(f"\n{total} items shifted by more than {TOL:.0%} (with >= {MIN_N} sim rounds carrying them)")
