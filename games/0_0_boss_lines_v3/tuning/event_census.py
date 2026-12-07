"""Census of what actually happens in the published books: every event type and its main sub-kinds, per mode.
usage: python tuning/event_census.py [mode ...]   (default: the six modes; writes tuning/results/event_census_<T>.json)
Counts books (not weighted): a key with 0 books never happens in the game."""
import collections
import io
import json
import os
import sys
import time

import zstandard

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(GAME, "library", "publish_files")
MODES = sys.argv[1:] or ["base", "ante", "feature", "buy3", "buy4", "random_bonus"]


def keys(e, tier):
    """Sub-kind keys of one event (besides its type)."""
    t = e["type"]
    out = []
    if t == "powerActivated":
        out.append(f"power={e.get('power')}@{tier}")
        if e.get("power") == "enhance":
            out.append(f"enhance x{e.get('factor')}@{tier}")
        elif e.get("power") == "transform":
            out.append(f"transform cells={len(e.get('cells', []))}@{tier}")
        elif e.get("power") == "upgrade":
            out += sorted({f"upgrade to={c.get('symbol')}@{tier}" for c in e.get("cells", [])})
    elif t == "chestOpened":
        out.append(f"chest={e.get('chest')}@{tier}")
        for g in e.get("gifts", []):
            if g.get("kind") in ("coin", "bag"):
                out.append(f"chest {g['kind']} {g.get('value')}")
        if e.get("upgradedTo"):
            out.append(f"chestUpgradedTo={e['upgradedTo']}@{tier}")
        for g in e.get("gifts", []):
            k = g.get("kind")
            out.append(f"gift={k}{'/' + str(g.get('power')) if k == 'power' else ''}"
                       f"{'/x' + str(g.get('factor')) if k == 'multi' else ''}@{tier}")
    elif t == "weapon":
        out.append(f"weapon={e.get('weapon')}@{tier}")
        if e.get("weapon") != "arrow":
            out.append(f"weapon x{e.get('factor')}")
    elif t == "bossDefeated":
        out.append(f"bossDefeated reason={e.get('reason')}@{tier}")
    elif t in ("wildEvents", "wildEvent"):
        for w in e.get("wilds", []) if t == "wildEvents" else [e]:
            out.append(f"wildEvent={w.get('event')}{'/' + str(w.get('power')) if w.get('power') else ''}@{tier}")
            if w.get("event") in ("multiplier", "collect"):
                out.append(f"wild {w['event']} x{w.get('factor')}")
            elif w.get("event") == "coin":
                out.append(f"wild coin {w.get('value')}")
    elif t == "treasureSymbols":
        for c in e.get("cells", []):
            out.append(f"treasure={c.get('kind')}{'/' + str(c.get('coin')) if c.get('coin') else ''}@{tier}")
            if c.get("kind") in ("clover", "golden", "global", "star"):
                out.append(f"treasure {c['kind']} {c.get('value')}")
        if e.get("addedSpins"):
            out.append(f"treasureScatterSpins@{tier}")
    elif t in ("bonusStart",):
        out.append(f"bonusStart tier={e.get('tier')} stage={e.get('stage')}")
    elif t == "freeSpinStart":
        out.append(f"stage={e.get('stage')}@{tier}")
    elif t == "lineWins":
        for w in e.get("wins", []):
            out.append(f"win {w.get('kind')}x{w.get('symbol')}{' ways' if w.get('ways') else ''}@{tier}")
    elif t == "destroy":
        out.append(f"destroy cause={e.get('cause')}@{tier}")
    elif t == "bigSpin":
        out.append(f"bigSpin boost={e.get('boost')}@{tier}")
    elif t == "bossDrop":
        out.append(f"bossDrop={e.get('kind')}{'/' + str(e.get('power')) if e.get('power') else ''}@{tier}")
    elif t == "safetyCap":
        out.append(f"safetyCap={e.get('cap')}")
    elif t == "featureSpin":
        out.append(f"feature={e.get('feature')}")
    return out


def census(mode):
    seen = collections.Counter()  # books containing the key
    n = 0
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            book = json.loads(line)
            n += 1
            tier, ks = "base", set()
            for e in book["events"]:
                if e["type"] == "bonusStart":
                    tier = e.get("tier")
                elif e["type"] == "featureSpin":
                    tier = e.get("feature")
                ks.add(e["type"])
                ks.update(keys(e, tier))
            if book.get("payoutMultiplier", 0) >= 2_500_000:
                ks.add("MAX WIN book")
            seen.update(ks)
    return n, seen


if __name__ == "__main__":
    out = {}
    for m in MODES:
        t = time.time()
        n, seen = census(m)
        out[m] = {"books": n, "keys": dict(sorted(seen.items()))}
        print(m, n, "books", len(seen), "keys", f"{time.time() - t:.0f}s", flush=True)
    path = os.path.join(GAME, "tuning", "results", f"event_census_{time.strftime('%Y%m%d_%H%M')}.json")
    json.dump(out, open(path, "w"), indent=1)
    print(path)
