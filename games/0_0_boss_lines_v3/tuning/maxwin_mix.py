"""How the Max Win is reached in the published books, weighted by the optimized lookup tables.
usage: python tuning/maxwin_mix.py [mode ...]        (LOOKUP_DIR=... to read the lookups from a backup)
Each Max Win book gets one way: a single 25,000x item (Wild coin / chest bag / Treasure coin), else the source that paid
most of it: lines x multi (Wild multis, chest multis, Legendary Wild count), chest bags, Wild coins, Treasure (with or
without Clover / Golden Clover). Also per Bonus tier and how concentrated the weight is on few books."""
import collections
import csv
import io
import json
import os
import re
import sys

import zstandard

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(GAME, "library", "publish_files")
MODES = sys.argv[1:] or ["base", "ante", "feature", "buy3", "buy4", "random_bonus"]
CAP = 25000


def way(events):
    tier, src, mods, pending = "base game", collections.Counter(), set(), 0.0
    for e in events:
        t = e["type"]
        if t == "bonusStart":
            tier = e.get("tier")
        elif t == "featureSpin":
            tier = e.get("feature")
        elif t in ("wildEvent", "wildEvents"):
            for w in e.get("wilds", []) if t == "wildEvents" else [e]:
                if w.get("event") == "coin":
                    if w.get("value", 0) >= CAP:
                        return tier, "1 xu Wild 25.000x"
                    src["xu Wild"] += w.get("paid", 0)
        elif t == "chestOpened":
            for g in e.get("gifts", []):
                if g.get("kind") in ("coin", "bag"):
                    if g.get("value", 0) >= CAP:
                        return tier, "1 túi rương 25.000x"
                    if g.get("pending"):
                        pending += g.get("value", 0)  # paid later inside the spin's tumbleWin (x the spin's multi)
                    else:
                        src["túi rương"] += g.get("paid", g.get("value", 0))
        elif t == "treasureStart":
            mods = set()
        elif t == "treasureSymbols":
            if any(c.get("kind") == "coin" and (c.get("value") or 0) >= CAP for c in e.get("cells", [])):
                return tier, "1 xu Treasure 25.000x"
            mods |= {c["kind"] for c in e.get("cells", []) if c.get("kind") in ("clover", "golden")}
        elif t in ("treasureEnd", "treasureMaxwin"):
            key = "Treasure" + (" + Clover vàng" if "golden" in mods else " + Clover" if "clover" in mods else " (chỉ xu)")
            src[key] += e.get("paid", e.get("value", 0))
        elif t == "lineWins" and not any(x["type"] == "tumbleWin" for x in events):
            src["dòng x hệ số"] += sum(w.get("win", 0) for w in e.get("wins", []))
        elif t == "tumbleWin":
            base, paid = e.get("base", 0) or 0, e.get("paid", 0) or 0
            bag = min(pending, base)
            if base > 0:
                src["túi rương x hệ số"] += paid * bag / base
                src["dòng x hệ số"] += paid * (base - bag) / base
            pending = 0.0
    if not src:
        return tier, "?"
    main, v = src.most_common(1)[0]
    return tier, (main if v >= 0.5 * sum(src.values()) else "nhiều nguồn, không nguồn nào ≥ 50%")


def main(mode):
    lut = os.path.join(os.environ.get("LOOKUP_DIR", PUB), f"lookUpTable_{mode}_0.csv")
    rows = [(int(a), int(w), int(p)) for a, w, p in csv.reader(open(lut))]
    total = sum(w for _, w, _ in rows)
    mw = {b: w for b, w, p in rows if p >= CAP * 100}
    W = sum(mw.values())
    by_way, by_tier, books = collections.Counter(), collections.Counter(), collections.Counter()
    idre = re.compile(r'"id":\s*(\d+)')
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            bid = int(idre.search(line[:40]).group(1))
            if bid in mw:
                book = json.loads(line)
                tier, w = way(book["events"])
                forced = book.get("criteria") in ("wincap", "gapwin")
                by_way[w] += mw[bid]
                by_tier[(tier, w)] += mw[bid]
                books[w] += 1
    ws = sorted(mw.values(), reverse=True)
    eff = W * W / sum(x * x for x in ws)
    print(f"\n{mode}: Max Win 1 in {total / W:,.0f} rounds, {len(mw)} books; top 1 book {100 * ws[0] / W:.1f}%, "
          f"top 5 {100 * sum(ws[:5]) / W:.1f}% of the Max Win weight; effective books {eff:.1f}")
    for w, v in by_way.most_common():
        print(f"   {100 * v / W:6.2f}%  {w}  ({books[w]} books)")
    tiers = collections.Counter()
    for (t, _), v in by_tier.items():
        tiers[t] += v
    for t, v in tiers.most_common():
        parts = ", ".join(f"{w} {100 * x / v:.0f}%" for (tt, w), x in sorted(by_tier.items(), key=lambda i: -i[1]) if tt == t)
        print(f"      {t}: {100 * v / W:.1f}% of Max Win -> {parts}")


if __name__ == "__main__":
    for m in MODES:
        main(m)
        sys.stdout.flush()
