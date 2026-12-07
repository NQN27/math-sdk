"""Make the optimized lookup tables hit every optimizer fence EXACTLY (designer 2026-12-01: RTP must be exact).

usage: python tuning/exact_weights.py [mode ...]      (default: all six modes)
The Rust optimizer lands each fence within ~1e-5 of its probability / RTP. Here each fence's books (first matching
fence, in math_config.json order, like the optimizer) are split into those paying at least the fence's average win
and those paying less; the two groups are scaled so the fence gets exactly its probability (1 / hr) and its RTP.
Every tier / feature mean and Max Win rate then holds exactly, and the mode RTP is the sum of the fence RTPs (96.7%).
Weights stay integers (total 2^50); the rounding residue (< 1e-12) is printed. The originals are kept as *_0.opt.csv.
"""
import csv
import json
import os
import shutil
import sys
from fractions import Fraction

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(GAME, "library")
COST = {"base": 1, "ante": 3, "super_ante": 25, "feature": 500, "buy3": 100, "buy4": 300, "random_bonus": 400}
TOTAL = 2 ** 50
CAP = 25000 * 100  # Max Win payout (x base bet x 100)
# user 2026-12-07: inside each fence every Max Win book gets the same weight (the fence's Max Win total is kept, so
# probability and RTP do not move); the player then meets every Max Win book equally often, not a few of them
SPREAD_MAXWIN = os.environ.get("SPREAD_MAXWIN", "1") == "1"


def matches(fence, book_id, payout, recs):
    cond = fence["identity_condition"]
    lo, hi = cond.get("win_range_start", -1), cond.get("win_range_end", -1)
    if lo != -1 and not (lo <= payout / 100 <= hi):
        return False
    if cond["search"]:
        return any(r["search"] == cond["search"] and book_id in r["ids"] for r in recs)
    return True


def fix(mode):
    pub = os.path.join(LIB, "publish_files", f"lookUpTable_{mode}_0.csv")
    orig = pub.replace("_0.csv", "_0.opt.csv")
    # a newer lookup = a new optimizer run: keep it as the original (orig is touched after each fix below)
    if not os.path.exists(orig) or os.path.getmtime(pub) > os.path.getmtime(orig) + 1:
        shutil.copy(pub, orig)
    rows = [(int(r[0]), int(r[1]), int(r[2])) for r in csv.reader(open(orig))]
    fences = {f["bet_mode"]: f["fences"] for f in json.load(open(os.path.join(LIB, "configs", "math_config.json")))["fences"]}[mode]
    recs = [dict(r, ids=set(r["bookIds"])) for r in json.load(open(os.path.join(LIB, "forces", f"force_record_{mode}.json")))]
    cost = COST[mode]
    groups = {i: [] for i in range(len(fences))}
    for bid, w, p in rows:
        for i, f in enumerate(fences):
            if matches(f, bid, p, recs):
                groups[i].append((bid, w, p))
                break
        else:
            raise SystemExit(f"{mode}: book {bid} matches no fence")
    new = {}
    fixed = sum(1 / float(f["hr"]) for f in fences if f.get("hr") not in ("x", None))
    for i, f in enumerate(fences):
        books = groups[i]
        # a fence without hr (the "0" fence) takes the probability the other fences leave
        prob = 1 / float(f["hr"]) if f.get("hr") not in ("x", None) else 1 - fixed
        rtp = float(f["rtp"])
        avg = rtp * cost * 100 / prob  # target average payout of the fence, in payout units (x100)
        hi = [(b, w, p) for b, w, p in books if p >= avg]
        lo = [(b, w, p) for b, w, p in books if p < avg]
        if not lo or not hi:  # all books pay the same (Max Win / 0 fences): only the probability matters
            k = prob / sum(w for _, w, _ in books)
            for bid, w, p in books:
                new[bid] = w * k
            continue
        wh, sh = sum(w for _, w, _ in hi), sum(w * p for _, w, p in hi)
        wl, sl = sum(w for _, w, _ in lo), sum(w * p for _, w, p in lo)
        # a * wh + b * wl = prob ; a * sh + b * sl = prob * avg
        det = wh * sl - wl * sh
        a = (prob * sl - wl * prob * avg) / det
        b = (wh * prob * avg - prob * sh) / det
        if a <= 0 or b <= 0:
            raise SystemExit(f"{mode} fence {f['name']}: no positive scaling (a={a}, b={b})")
        for bid, w, p in hi:
            new[bid] = w * a
        for bid, w, p in lo:
            new[bid] = w * b
    if SPREAD_MAXWIN:
        for books in groups.values():
            mw = [b for b, _, p in books if p >= CAP]
            if len(mw) > 1:
                each = sum(new[b] for b in mw) / len(mw)
                new.update({b: each for b in mw})
    tot = sum(new.values())
    ints = {bid: max(1, round(v / tot * TOTAL)) for bid, v in new.items()}
    # designer 2026-12-02: the RTP may sit below the target, never above. Integer rounding can leave it ~1e-12 over:
    # move just enough weight from the highest-paying book to the lowest-paying one (total weight unchanged)
    target = sum(Fraction(f["rtp"]) for f in fences)
    pay = {bid: p for bid, _, p in rows}
    W = sum(ints.values())
    excess = sum(ints[b] * pay[b] for b in ints) - target * W * 100 * cost
    hi = max(ints, key=lambda b: (pay[b], ints[b]))
    lo = min(ints, key=lambda b: (pay[b], -ints[b]))
    if excess > 0:
        step = -(-excess // (pay[hi] - pay[lo]))  # ceil
        ints[hi] -= int(step)
        ints[lo] += int(step)
    elif excess < 0:  # the rounding (and max(1, ...)) can also leave it ~4e-10 under: move back, staying at or below
        step = -excess // (pay[hi] - pay[lo])  # floor
        ints[lo] -= int(step)
        ints[hi] += int(step)
    with open(pub, "w", newline="") as fh:
        for bid, _, p in rows:
            fh.write(f"{bid},{ints[bid]},{p}\n")
    os.utime(orig)  # orig newer than the fixed file: a re-run fixes from orig again
    W = sum(ints.values())
    pay = {bid: p for bid, _, p in rows}
    rtp = Fraction(sum(ints[b] * pay[b] for b in ints), W * 100 * cost)
    mw = [ints[b] for b in ints if pay[b] >= CAP]
    eff = sum(mw) ** 2 / sum(x * x for x in mw) if mw else 0
    print(f"{mode:13s} RTP {float(rtp) * 100:.12f}%  (target {sum(float(f['rtp']) for f in fences) * 100:.12f}%)  "
          f"Max Win 1 in {W / max(1, sum(mw)):,.0f}, {len(mw)} books (effective {eff:.1f})")


if __name__ == "__main__":
    for m in sys.argv[1:] or list(COST):
        fix(m)
