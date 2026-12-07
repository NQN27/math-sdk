"""Optimizer setup for Boss Lines v3.

Designer 2026-10-12 (tuning/targets/mode_targets_2026-10-12.csv): every tier mean must be EXACT in the
published tables, not only each mode's RTP. So every bet mode gets one fence per tier, found through the
force records written by the game:
  {"bonus_tier": t}    every Bonus session of tier t           (gamestate.run_bonus)
  {"maxwin_tier": t}   that session hit the 25,000x Max Win
  {"feature": f}       Feature spin type, f = heroic | treasure_hunt
  {"maxwin_feature": f}
A fence fixes its books' total weight (hr) and its average win (rtp), so
  tier mean = (non-Max-Win fence avg) * (1 - mw) + 25,000 * mw   is exact by construction.
Max Win fences come first (the optimizer gives each book to the first fence that matches). A tier whose
expected Max Win books are too few for its own fence (MIN_MW_PROB) keeps its Max Win books inside the
tier fence instead; its mean is still exact, only its Max Win rate is then free.
rtp = fraction of the mode cost; hr = 1 / probability per round.
"""

import json
import math
import os

from optimization_program.optimization_config import (
    ConstructScaling,
    ConstructParameters,
    ConstructConditions,
    ConstructFenceBias,
    verify_optimization_input,
)

TARGET = 0.967  # 96.7% RTP for every bet mode (designer, 2026-10-07)
MIN_MW_PROB = 2e-5  # below this per-round Max Win probability a separate Max Win fence would be empty
TIER_ORDER = ("legendary", "epic", "super", "bonus")  # rarest first; the last tier present is named "freegame"


def _mw_book_tiers(mode):
    """Tiers that have Max Win books in this mode's current books (force records), or None before any books
    exist. A Max Win fence for a tier with no such book would match 0 books and stop the optimizer, so that
    tier keeps its (absent) Max Win inside its tier fence instead."""
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library", "forces", f"force_record_{mode}.json")
    if not os.path.exists(f):
        return None
    recs = json.load(open(f))
    gap = {i for r in recs if r["search"] == [{"name": "maxwin_gap", "value": 1}] for i in r["bookIds"]}
    return {r["search"][0]["value"] for r in recs  # the gap Max Win books belong to the gap fence
            if len(r["search"]) == 1 and r["search"][0]["name"] == "maxwin_tier" and set(r["bookIds"]) - gap}


def _params(test_spins):
    return ConstructParameters(
        num_show=5000, num_per_fence=10000, min_m2m=4, max_m2m=8, pmb_rtp=1.0, sim_trials=5000,
        test_spins=test_spins, test_weights=[0.3, 0.4, 0.3], score_type="rtp",
    ).return_dict()


def _no_bias():
    return ConstructFenceBias(applied_criteria=[], bias_ranges=[], bias_weights=[]).return_dict()


def tier_fences(cfg, prob, cost, extra_per_book=0.0, pooled_wincap=False, mw_tiers=None):
    """Fence plan [(name, rtp, hr, search)] for tiers entered with probability prob[t] per round.
    extra_per_book: x-bet added to every tier book (the trigger spin's share of the designer's gap).
    mw_tiers: only these tiers get a Max Win fence (others keep their Max Win books in the tier fence)."""
    cap = cfg.wincap
    tiers = [t for t in TIER_ORDER if prob.get(t, 0) > 0]
    plan, mw_fences, pooled = [], [], 0.0
    for t in tiers:
        p, mw = prob[t], cfg.tier_maxwin_rate[t]
        if pooled_wincap:
            pooled += p * mw * cap / cost
        elif mw_tiers is not None:
            if t in mw_tiers:
                mw_fences.append((t, p * mw * cap / cost, 1 / (p * mw), {"maxwin_tier": t}))
        elif p * mw >= MIN_MW_PROB:
            mw_fences.append((t, p * mw * cap / cost, 1 / (p * mw), {"maxwin_tier": t}))
    for i, (t, rtp, hr, search) in enumerate(mw_fences):
        plan.append(("wincap" if i == 0 else f"wincap_{t}", rtp, hr, search))
    for t in tiers:
        p, mw, m = prob[t], cfg.tier_maxwin_rate[t], cfg.tier_mean_targets[t] + extra_per_book
        # Max Win books already taken by a Max Win fence
        own_mw = pooled_wincap or (t in mw_tiers if mw_tiers is not None else p * mw >= MIN_MW_PROB)
        if own_mw:
            rtp, hr = p * (m - mw * cap) / cost, 1 / (p * (1 - mw))
        else:
            rtp, hr = p * m / cost, 1 / p
        plan.append((t, rtp, hr, {"bonus_tier": t}))
    return plan, pooled


def _conditions(plan, cost, cap=None, rename_last_tier="freegame"):
    """ConstructConditions per fence; the last tier fence takes the name the bet mode's distributions use."""
    last_tier = [n for n, *_ in plan if not n.startswith("wincap")][-1]
    out = {}
    for name, rtp, hr, search in plan:
        key = rename_last_tier if name == last_tier else name
        if name.startswith("wincap"):
            r, h = _exact_mw(rtp, cost, cap)
            out[key] = ConstructConditions(rtp=r, hr=h, search_conditions=search).return_dict()
        else:
            out[key] = ConstructConditions(rtp=round(rtp, 13), hr=round(hr, 10), search_conditions=search).return_dict()
    return out


def _exact_mw(rtp, cost, cap):
    """(rtp, hr) for an identity Max Win fence whose avg win the optimizer computes as hr x rtp x cost:
    it must equal the cap EXACTLY in floating point (all its books pay exactly cap), so search the ulps."""
    target = cap / cost
    for k in range(0, 2001):
        for r in {round(rtp + k * 1e-9, 9), round(rtp - k * 1e-9, 9)}:
            if r <= 0:
                continue
            h = target / r
            for _ in range(64):
                if h * r * cost == cap and h * r == target:
                    return r, h
                h = math.nextafter(h, math.inf if h * r < target else 0.0)
    raise ValueError(f"no exact Max Win hr for rtp {rtp}")


def _wincap_fence(rtp, cap):
    """All Max Win books in one RANGE fence (payout == cap, x base bet). An identity fence (e.g. maxwin_tier)
    cannot hit 25,000x exactly: the optimizer derives its avg win from the rounded rtp x hr."""
    return ConstructConditions(rtp=round(rtp, 7), av_win=cap, search_conditions=cap).return_dict()


def _close(conds, last_key):
    """Put the rounding residual on one fence so the fences add up to TARGET exactly."""
    total = sum(c["rtp"] for c in conds.values())
    conds[last_key]["rtp"] = round(conds[last_key]["rtp"] + TARGET - total, 13)
    return conds


def plan_summary(cfg):
    """{mode: {fence: (rtp, hr, avg_win_x_bet)}} for reports/tests."""
    out = {}
    cost = {bm.get_name(): bm.get_cost() for bm in cfg.bet_modes}
    for mode, conds in cfg.opt_params.items():
        out[mode] = {k: (c["rtp"], c.get("hr"), (c["rtp"] * cost[mode] * c["hr"]) if c.get("hr") not in (None, "x")
                         else c.get("av_win") * cost[mode] if c.get("av_win") is not None else None)
                     for k, c in conds["conditions"].items()}
    return out


class OptimizationSetup:
    def __init__(self, game_config):
        cfg = self.game_config = game_config
        cap = cfg.wincap
        cost = {bm.get_name(): bm.get_cost() for bm in cfg.bet_modes}
        caps = {bm.get_name(): bm.get_wincap() for bm in cfg.bet_modes}
        opt = {}

        # ---- buy modes (buy3, buy4, Random Bonus): forced 3/4/5 Scatters, tier mix from the designer table ------------------------
        for mode in ("buy3", "buy4", "random_bonus"):
            mix = cfg.tier_mix[mode]
            tot = sum(mix.values())
            prob = {cfg.scatter_to_tier[n]: w / tot for n, w in mix.items()}
            base = sum(p * cfg.tier_mean_targets[t] for t, p in prob.items())
            gap = TARGET * cost[mode] - base
            q = 0.0
            if cfg.buy_gap_to_maxwin:
                # the gap Max Win books take the place of a share q of the rounds (every tier keeps its relative
                # share and its mean): (1 - q) * base + q * cap = 96.7% x cost exactly
                q = gap / (cap - base)
                prob = {t: p * (1 - q) for t, p in prob.items()}
            have = _mw_book_tiers(mode)
            mw_tiers = None if have is None else {t for t, p in prob.items()
                                                  if p * cfg.tier_maxwin_rate[t] >= MIN_MW_PROB and t in have}
            # buy_gap_to_maxwin (designer 2026-11-26): the gap pays as extra Max Win books in a fence of their own,
            # first, so every tier keeps its exact mean; otherwise the gap is spread over every book
            plan, _ = tier_fences(cfg, prob, cost[mode], extra_per_book=0.0 if cfg.buy_gap_to_maxwin else gap,
                                  mw_tiers=mw_tiers)
            conds = _conditions(plan, cost[mode], cap)
            if cfg.buy_gap_to_maxwin:
                r, h = _exact_mw(q * cap / cost[mode], cost[mode], cap)
                conds = {"gapwin": ConstructConditions(rtp=r, hr=h, search_conditions={"maxwin_gap": 1}).return_dict(),
                         **conds}
            opt[mode] = {
                "conditions": _close(conds, "freegame"),
                "scaling": ConstructScaling([]).return_dict(),
                "parameters": _params([10, 20, 50]),
                # No bias: the tier shapes are tuned into the books (designer curves).
                "distribution_bias": _no_bias(),
            }

        # ---- base / ante: natural trigger rates per tier from the designer table -------------------------
        for mode in ("base", "ante", "super_ante"):
            prob = cfg.tier_trigger_rate[mode]
            # Max Win only through the tiers in base_maxwin_fence_tiers, each at its exact rate; the other
            # tiers' (very rare) Max Win books stay in their tier fence, so every tier mean is exact.
            have = _mw_book_tiers(mode)
            fenced = getattr(cfg, "base_maxwin_fence_tiers_by_mode", {}).get(mode, cfg.base_maxwin_fence_tiers)
            plan, _ = tier_fences(cfg, prob, cost[mode], mw_tiers=tuple(t for t in fenced
                                                                         if have is None or t in have))
            conds = _conditions(plan, cost[mode], cap)
            # tier fences before "0": a Bonus that pays 0x (rare) must stay in its tier fence, else the
            # "0" fence takes it and the tier's share/mean drift (f17: base Normal 1 in 339, mean 88)
            conds = {**{k: v for k, v in conds.items() if k.startswith("wincap")},
                     **{k: v for k, v in conds.items() if not k.startswith("wincap")},
                     "0": ConstructConditions(rtp=0, av_win=0, search_conditions=0).return_dict()}
            # base game proper (line wins, Treasure at stage 0) pays the rest - the designer's "gap"; Super Ante has
            # no gap (its Bonuses pay all 96.7%): no basegame fence, a spin without a Bonus pays 0
            last = "freegame"
            if mode in cfg.basegame_fence_hr:
                conds["basegame"] = ConstructConditions(hr=cfg.basegame_fence_hr[mode], rtp=0.0).return_dict()
                last = "basegame"
            opt[mode] = {
                "conditions": _close(conds, last),
                "scaling": ConstructScaling([]).return_dict(),
                "parameters": _params([50, 100, 200]),
                "distribution_bias": ConstructFenceBias(applied_criteria=["basegame"], bias_ranges=[(2.0, 3.0)],
                                                        bias_weights=[0.5]).return_dict(),
            }

        # ---- Feature: Heroic / Treasure hunt, each mean exact -------------------------------------------
        p_h = cfg.feature_heroic_chance
        share = {"heroic": p_h, "treasure_hunt": 1 - p_h}
        conds = {}
        for i, f in enumerate(("heroic", "treasure_hunt")):  # each feature's Max Win rate exact
            r, h = _exact_mw(share[f] * cfg.feature_maxwin_rates[f] * cap / cost["feature"], cost["feature"], cap)
            conds["wincap" if i == 0 else f"wincap_{f}"] = ConstructConditions(
                rtp=r, hr=h, search_conditions={"maxwin_feature": f}).return_dict()
        z = cfg.feature_zero_share["heroic"]
        conds["0"] = ConstructConditions(rtp=0, av_win=0, hr=round(1 / (share["heroic"] * z), 10),
                                         search_conditions=0).return_dict()
        # Treasure hunt spins that enter a Bonus: own fences (before the Treasure hunt fence) fix their share
        entry = cfg.feature_bonus_entry
        for t, (s, avg) in entry.items():
            p = share["treasure_hunt"] * s
            conds[f"th_{t}"] = ConstructConditions(rtp=round(p * avg / cost["feature"], 13), hr=round(1 / p, 10),
                                                   search_conditions={"bonus_tier": t}).return_dict()
        for f, key in (("heroic", "heroic"), ("treasure_hunt", "basegame")):
            p, mw, m = share[f], cfg.feature_maxwin_rates[f], cfg.feature_mean_targets[f]
            zero = cfg.feature_zero_share[f]
            nonzero = 1 - zero - mw  # Max Win books are taken by the feature's own Max Win fence
            if f == "treasure_hunt":  # minus the Bonus-entry books fenced above
                nonzero -= sum(s for s, _ in entry.values())
                m -= sum(s * avg for s, avg in entry.values())
            rtp = p * (m - mw * cap) / cost["feature"]
            conds[key] = ConstructConditions(rtp=round(rtp, 13), hr=round(1 / (p * nonzero), 10),
                                             search_conditions={"feature": f}).return_dict()
        opt["feature"] = {
            "conditions": _close(conds, "basegame"),
            "scaling": ConstructScaling([]).return_dict(),
            "parameters": _params([10, 20, 50]),
            "distribution_bias": _no_bias(),
        }

        self.game_config.opt_params = opt
        verify_optimization_input(self.game_config, self.game_config.opt_params)
