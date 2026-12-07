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
# user 2026-12-07 (needs library/book_flags/book_flags_<mode>.json from tuning/book_flags.py; skipped without it):
# a Max Win through one 25,000x coin / bag takes at most ITEM_MAX of a fence's Max Win weight ("still there, ~30%")
ITEM_MAX = float(os.environ.get("ITEM_MAX", "0.30"))
# ... and every Bonus tier has at least NEAR_RATIO near-miss sessions (x30+ multi, or the stage's last boss <= 10% HP
# when the spins run out) per Max Win session of the tier ("2 to 3 times the Max Win sessions")
NEAR_RATIO = float(os.environ.get("NEAR_RATIO", "2.5"))


def tier_mw_rate():
    sys.path[:0] = [os.path.dirname(os.path.dirname(GAME)), GAME]
    from game_config import GameConfig
    return dict(GameConfig().tier_maxwin_rate)


def two_group(books, prob, avg):
    """{book: weight}: the books paying >= avg and < avg each scaled so the total is prob and the mean avg."""
    hi = [(b, w, p) for b, w, p in books if p >= avg]
    lo = [(b, w, p) for b, w, p in books if p < avg]
    if not lo or not hi:  # all books pay the same (Max Win / 0 fences): only the probability matters
        k = prob / sum(w for _, w, _ in books)
        return {b: w * k for b, w, _ in books}
    wh, sh = sum(w for _, w, _ in hi), sum(w * p for _, w, p in hi)
    wl, sl = sum(w for _, w, _ in lo), sum(w * p for _, w, p in lo)
    # a * wh + b * wl = prob ; a * sh + b * sl = prob * avg
    det = wh * sl - wl * sh
    a = (prob * sl - wl * prob * avg) / det
    b = (wh * prob * avg - prob * sh) / det
    if a <= 0 or b <= 0:
        raise ValueError(f"no positive scaling (a={a}, b={b})")
    return {**{bid: w * a for bid, w, _ in hi}, **{bid: w * b for bid, w, _ in lo}}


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
    new, report = {}, []
    fpath = os.path.join(LIB, "book_flags", f"book_flags_{mode}.json")
    flags = {k: set(v) for k, v in json.load(open(fpath)).items()} if os.path.exists(fpath) else {}
    flags = flags or {"near": set(), "item": set()}
    mw_rate = tier_mw_rate()
    fixed = sum(1 / float(f["hr"]) for f in fences if f.get("hr") not in ("x", None))
    for i, f in enumerate(fences):
        books = groups[i]
        # a fence without hr (the "0" fence) takes the probability the other fences leave
        prob = 1 / float(f["hr"]) if f.get("hr") not in ("x", None) else 1 - fixed
        rtp = float(f["rtp"])
        avg = rtp * cost * 100 / prob  # target average payout of the fence, in payout units (x100)
        search = f["identity_condition"]["search"]
        tier = search[0]["value"] if len(search) == 1 and search[0]["name"] == "bonus_tier" else None
        near = [(b, w, p) for b, w, p in books if b in flags["near"]]
        want = NEAR_RATIO * mw_rate.get(tier, 0) if tier and flags else 0
        try:
            if near and want and sum(w for _, w, _ in near) / sum(w for _, w, _ in books) < want < 1:
                # the near-miss books first get `want` of the fence; the rest keeps the probability and the mean
                k = want * prob / sum(w for _, w, _ in near)
                part = {b: w * k for b, w, _ in near}
                rest = [x for x in books if x[0] not in part]
                part.update(two_group(rest, prob * (1 - want), (prob * avg - sum(part[b] * p for b, _, p in near))
                                      / (prob * (1 - want))))
                report.append(f"{f['name']}: near-miss {want / mw_rate[tier]:.1f} per Max Win")
            else:
                part = two_group(books, prob, avg)
        except ValueError as e:
            raise SystemExit(f"{mode} fence {f['name']}: {e}")
        new.update(part)
    if SPREAD_MAXWIN:
        for books in groups.values():
            mw = [b for b, _, p in books if p >= CAP]
            if len(mw) > 1:
                tot_mw = sum(new[b] for b in mw)
                item = [b for b in mw if b in flags["item"]]
                other = [b for b in mw if b not in flags["item"]]
                if item and other and len(item) / len(mw) > ITEM_MAX:  # equal weights would give items more
                    new.update({b: ITEM_MAX * tot_mw / len(item) for b in item})
                    new.update({b: (1 - ITEM_MAX) * tot_mw / len(other) for b in other})
                else:
                    new.update({b: tot_mw / len(mw) for b in mw})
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
          f"Max Win 1 in {W / max(1, sum(mw)):,.0f}, {len(mw)} books (effective {eff:.1f})"
          f"{'' if os.path.exists(fpath) else '  [no book flags]'}")
    item = sum(ints[b] for b in ints if pay[b] >= CAP and b in flags["item"])
    print(f"{'':13s} Max Win from one 25,000x item {100 * item / max(1, sum(mw)):.1f}%" + "".join(f"; {r}" for r in report))


if __name__ == "__main__":
    for m in sys.argv[1:] or list(COST):
        fix(m)
