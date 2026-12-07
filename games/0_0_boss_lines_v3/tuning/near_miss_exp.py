"""Experiment: more "almost Max Win" rounds (10,000x - 24,999x) without changing RTP, tier means or Max Win rates.
usage: python tuning/near_miss_exp.py RATIO [mode ...]      (RATIO = near-miss rounds per Max Win round of the tier)
Same exact-fence fit as exact_weights.py, from the optimizer's lookups (*_0.opt.csv, LOOKUP_DIR to read a backup),
but inside every tier / feature fence the books paying 10k-25k first get RATIO x the tier's Max Win rate of the
fence's probability (if they have less), then the other books are scaled to keep the fence's probability and RTP.
Writes tuning/results/near_miss_<RATIO>/lookUpTable_<mode>_0.csv only (publish_files is not touched)."""
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exact_weights import COST, LIB, TOTAL, matches  # noqa: E402

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LO, HI = 10000 * 100, 25000 * 100  # payout units (x base bet x 100)
sys.path[:0] = [os.path.dirname(os.path.dirname(GAME)), GAME]
from game_config import GameConfig  # noqa: E402

CFG = GameConfig()
MW_RATE = {**CFG.tier_maxwin_rate, "heroic": CFG.feature_maxwin_rates["heroic"],
           "treasure_hunt": CFG.feature_maxwin_rates["treasure_hunt"]}


def fit(books, prob, avg, near_share):
    """{book: weight} with total `prob` and mean `avg`; the near-miss books (LO <= payout < HI) get at least
    near_share of the probability."""
    near = [(b, w, p) for b, w, p in books if LO <= p < HI]
    rest = [(b, w, p) for b, w, p in books if not LO <= p < HI]
    wn = sum(w for _, w, _ in near)
    have = wn / sum(w for _, w, _ in books)
    out = {}
    if near and have < near_share:
        k = near_share * prob / wn
        for b, w, p in near:
            out[b] = w * k
        prob_r = prob * (1 - near_share)
        sum_r = prob * avg - sum(w * k * p for _, w, p in near)
        books = rest
        avg = sum_r / prob_r
        prob = prob_r
    hi = [(b, w, p) for b, w, p in books if p >= avg]
    lo = [(b, w, p) for b, w, p in books if p < avg]
    if not lo or not hi:
        k = prob / sum(w for _, w, _ in books)
        out.update({b: w * k for b, w, _ in books})
        return out
    wh, sh = sum(w for _, w, _ in hi), sum(w * p for _, w, p in hi)
    wl, sl = sum(w for _, w, _ in lo), sum(w * p for _, w, p in lo)
    det = wh * sl - wl * sh
    a = (prob * sl - wl * prob * avg) / det
    b_ = (wh * prob * avg - prob * sh) / det
    if a <= 0 or b_ <= 0:
        raise ValueError(f"no positive scaling (a={a}, b={b_})")
    out.update({b: w * a for b, w, _ in hi})
    out.update({b: w * b_ for b, w, _ in lo})
    return out


def run(mode, ratio, out_dir):
    src = os.environ.get("LOOKUP_DIR", os.path.join(LIB, "publish_files"))
    rows = [(int(r[0]), int(r[1]), int(r[2])) for r in csv.reader(open(os.path.join(src, f"lookUpTable_{mode}_0.opt.csv")))]
    fences = {f["bet_mode"]: f["fences"] for f in json.load(open(os.path.join(LIB, "configs", "math_config.json")))["fences"]}[mode]
    recs = [dict(r, ids=set(r["bookIds"])) for r in json.load(open(os.path.join(LIB, "forces", f"force_record_{mode}.json")))]
    cost = COST[mode]
    groups = collections.defaultdict(list)
    for bid, w, p in rows:
        for i, f in enumerate(fences):
            if matches(f, bid, p, recs):
                groups[i].append((bid, w, p))
                break
    fixed = sum(1 / float(f["hr"]) for f in fences if f.get("hr") not in ("x", None))
    new, report = {}, []
    for i, f in enumerate(fences):
        books = groups[i]
        prob = 1 / float(f["hr"]) if f.get("hr") not in ("x", None) else 1 - fixed
        avg = float(f["rtp"]) * cost * 100 / prob
        search = f["identity_condition"]["search"]
        key = search[0]["value"] if search and search[0]["name"] in ("bonus_tier", "feature") else None
        share = ratio * MW_RATE.get(key, 0) if key and not f["name"].startswith("wincap") else 0.0
        before = sum(w for _, w, p in books if LO <= p < HI) / max(1, sum(w for _, w, _ in books))
        new.update(fit(books, prob, avg, share))
        after = sum(new[b] for b, _, p in books if LO <= p < HI) / prob
        if key:
            report.append((f["name"], key, prob, before, after, sum(1 for _, _, p in books if LO <= p < HI)))
    tot = sum(new.values())
    ints = {b: max(1, round(v / tot * TOTAL)) for b, v in new.items()}
    pay = {b: p for b, _, p in rows}
    W = sum(ints.values())
    target = sum(float(f["rtp"]) for f in fences)
    excess = sum(ints[b] * pay[b] for b in ints) - target * W * 100 * cost
    hi = max(ints, key=lambda b: (pay[b], ints[b]))
    lo = min(ints, key=lambda b: (pay[b], -ints[b]))
    step = int(-(-excess // (pay[hi] - pay[lo]))) if excess > 0 else -int(-excess // (pay[hi] - pay[lo]))
    ints[hi] -= step
    ints[lo] += step
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"lookUpTable_{mode}_0.csv"), "w", newline="") as fh:
        for b, _, p in rows:
            fh.write(f"{b},{ints[b]},{p}\n")
    W = sum(ints.values())
    rtp = sum(ints[b] * pay[b] for b in ints) / (W * 100 * cost)
    near = sum(ints[b] for b in ints if LO <= pay[b] < HI) / W
    mw = sum(ints[b] for b in ints if pay[b] >= HI) / W
    nw = sorted((ints[b] for b in ints if LO <= pay[b] < HI), reverse=True)
    eff = (sum(nw) ** 2 / sum(x * x for x in nw)) if nw else 0
    print(f"{mode:13s} RTP {100 * rtp:.10f}%  near-miss 1 in {1 / near:,.0f}  Max Win 1 in {1 / mw:,.0f}  "
          f"near/MW {near / mw:.2f}  near-miss books {len(nw)} (effective {eff:.0f})")
    for name, key, prob, before, after, n in report:
        print(f"   {name:14s} ({key}): 10k-25k {100 * before:.3f}% -> {100 * after:.3f}% of the tier ({n} books)")


if __name__ == "__main__":
    ratio = float(sys.argv[1])
    modes = sys.argv[2:] or ["base", "ante", "feature", "buy3", "buy4", "random_bonus"]
    out = os.path.join(GAME, "tuning", "results", f"near_miss_{sys.argv[1]}")
    for m in modes:
        try:
            run(m, ratio, out)
        except ValueError as e:
            print(f"{m:13s} FAILED: {e}")
        sys.stdout.flush()
