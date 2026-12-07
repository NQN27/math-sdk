"""Where the Max Win (25,000x) comes from in the published books, weighted by the optimized lookup tables.
usage: python tuning/maxwin_coin_share.py [mode ...]
A Max Win book "from a 25,000x coin" holds a coin / bag / Treasure cell worth exactly 25,000x (Wild coin drop, chest
bag, Treasure coin); the others reach the cap by adding up smaller wins."""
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


def source(events):
    """Which 25,000x item the book holds, else None."""
    for e in events:
        t = e["type"]
        if t in ("wildEvent", "wildEvents"):
            for w in e.get("wilds", []) if t == "wildEvents" else [e]:
                if w.get("event") == "coin" and w.get("value", 0) >= CAP:
                    return "Wild coin"
        elif t == "chestOpened":
            if any(g.get("kind") in ("coin", "bag") and g.get("value", 0) >= CAP for g in e.get("gifts", [])):
                return "chest bag / coin"
        elif t == "treasureSymbols":
            if any(c.get("value") is not None and c.get("kind") == "coin" and c["value"] >= CAP for c in e.get("cells", [])):
                return "Treasure coin"
    return None


def main(mode):
    lut = os.path.join(os.environ.get("LOOKUP_DIR", PUB), f"lookUpTable_{mode}_0.csv")  # LOOKUP_DIR: e.g. a backup
    rows = [(int(a), int(w), int(p)) for a, w, p in csv.reader(open(lut))]
    total = sum(w for _, w, _ in rows)
    mw = {b: w for b, w, p in rows if p >= CAP * 100}
    by_src, by_crit, n = {}, {}, {}
    idre = re.compile(r'"id":\s*(\d+)')
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            bid = int(idre.search(line[:40]).group(1))
            if bid not in mw:
                continue
            book = json.loads(line)
            s = source(book["events"]) or "other (wins add up)"
            key = (s, book.get("criteria"))
            by_src[s] = by_src.get(s, 0) + mw[bid]
            by_crit[key] = by_crit.get(key, 0) + mw[bid]
            n[s] = n.get(s, 0) + 1
    w_mw = sum(mw.values())
    print(f"{mode:13s} Max Win 1 in {total / w_mw:,.0f}  ({len(mw)} books)")
    for s, w in sorted(by_src.items(), key=lambda x: -x[1]):
        print(f"   {s:22s} {100 * w / w_mw:6.2f}% of Max Win weight  ({n[s]} books)")
    for (s, c), w in sorted(by_crit.items(), key=lambda x: -x[1]):
        print(f"      {s:22s} criteria {c:9s} {100 * w / w_mw:6.2f}%")


if __name__ == "__main__":
    for m in MODES:
        main(m)
        sys.stdout.flush()
