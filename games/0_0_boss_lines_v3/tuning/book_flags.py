"""Per-book flags for exact_weights.py (user 2026-12-07), read from the published books.
usage: python tuning/book_flags.py [mode ...]   -> library/book_flags/book_flags_<mode>.json (kept out of publish_files, the upload folder)
  near:  no Max Win, and a Bonus that had a x30+ multi or ended with the stage's last boss at <= 10% HP
         (near_miss_state.py's definition);
  item:  a Max Win reached through a single 25,000x coin / bag (maxwin_mix.py's "1 xu / túi 25.000x")."""
import io
import json
import os
import re
import sys

import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maxwin_mix import way  # noqa: E402
from near_miss_state import sessions  # noqa: E402

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(GAME, "library", "publish_files")
CAP = 25000


def run(mode):
    near, item = [], []
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            if '"type": "bonusStart"' not in line and '"payoutMultiplier": 2500000' not in line:
                continue  # neither a Bonus nor a Max Win: no flag
            b = json.loads(line)
            if b["payoutMultiplier"] >= CAP * 100:
                if way(b["events"])[1].startswith("1 "):
                    item.append(b["id"])
            elif any(m >= 30 or (s is not None and s <= 0.1) for _, m, s, _ in sessions(b["events"])):
                near.append(b["id"])
    os.makedirs(os.path.join(GAME, "library", "book_flags"), exist_ok=True)
    json.dump({"near": near, "item": item}, open(os.path.join(GAME, "library", "book_flags", f"book_flags_{mode}.json"), "w"))
    print(f"{mode:13s} near {len(near):6d}  item {len(item):4d}")
    sys.stdout.flush()


if __name__ == "__main__":
    for m in sys.argv[1:] or ["base", "ante", "super_ante", "feature", "buy3", "buy4", "random_bonus"]:
        run(m)
