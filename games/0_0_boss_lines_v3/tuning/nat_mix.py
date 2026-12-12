"""Natural base / ante play for a MIX of base-game reels (natB tuning, 2026-12-11: cold / warm / hot Scatter reels).

usage: python tuning/nat_mix.py MIX.json TAG
MIX.json: {"mode": "base", "strips": {"BR0N": {"weight": 0.978, "n": 200000, "spec": {...}},
                                       "BR0W": {"weight": 0.021, "n": 40000, "spec": {"from": "BR0N", ...}}, ...}}
Each strip is simulated on its own (base_stats.py, no forcing, a triggered Bonus not played); the results are
combined with the weights, so a rare hot reel is measured as precisely as the common one. Prints, next to the
fence targets: win spins (no trigger, pay > 0), base RTP and pay per win, and the rate of every Bonus tier.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
mix, tag = json.load(open(sys.argv[1])), sys.argv[2]
mode = mix["mode"]
cost = {"base": 1, "ante": 3}[mode]
fences = {f["bet_mode"]: f["fences"] for f in json.load(open(os.path.join(GAME, "library", "configs", "math_config.json")))["fences"]}[mode]
fx = {f["name"]: f for f in fences}
hit_t, rtp_t = 1 / float(fx["basegame"]["hr"]), float(fx["basegame"]["rtp"]) * cost
tier_t = {"bonus": 1 / float(fx["freegame"]["hr"]), "super": 1 / float(fx["super"]["hr"]),
          "epic": 1 / float(fx["epic"]["hr"]), "legendary": 1 / float(fx["legendary"]["hr"])}
specs = {name: s["spec"] for name, s in mix["strips"].items() if s.get("spec")}
tot = {"hit": 0.0, "rtp": 0.0, **{t: 0.0 for t in tier_t}}
wsum = sum(s["weight"] for s in mix["strips"].values())
odir = os.path.join(HERE, "overrides", "natB")
os.makedirs(odir, exist_ok=True)
for name, s in mix["strips"].items():
    ov = os.path.join(odir, f"{tag}_{name}.json")
    json.dump({"_reel_specs": specs, "_reel_weights": {mode: {name: 1}}, **mix.get("overrides", {})}, open(ov, "w"))
    out = subprocess.run([sys.executable, "-u", os.path.join(HERE, "base_stats.py"), mode, str(s["n"]), ov, f"{tag}_{name}"],
                         capture_output=True, text=True, cwd=GAME)
    saved = [l.split("saved ", 1)[1].strip() for l in out.stdout.splitlines() if "saved " in l]
    if not saved:
        sys.exit(out.stdout + out.stderr)
    base = saved[0][:-5]
    wins = [float(x) for x in open(base + ".csv")]
    tiers = [x.strip() for x in open(base + "_tiers.csv")]
    n = len(wins)
    r = {"hit": sum(1 for w, t in zip(wins, tiers) if t == "-" and w > 0) / n,
         "rtp": sum(w for w, t in zip(wins, tiers) if t == "-") / n,
         **{t: sum(1 for x in tiers if x == t) / n for t in tier_t}}
    w = s["weight"] / wsum
    for k in tot:
        tot[k] += w * r[k]
    print(f"  {name:6s} w {w:.5f} n {n}: win {100 * r['hit']:.2f}%  RTP {r['rtp']:.4f}  "
          + "  ".join(f"{t} 1/{1 / r[t]:,.0f}" if r[t] else f"{t} -" for t in tier_t), flush=True)
print(f"[{tag}] {mode} mix")
print(f"  win spins  {100 * tot['hit']:6.2f}%   target {100 * hit_t:6.2f}%   x{tot['hit'] / hit_t:5.2f}")
print(f"  base RTP   {tot['rtp']:7.4f}    target {rtp_t:7.4f}    x{tot['rtp'] / rtp_t:5.2f}   "
      f"(per win {tot['rtp'] / max(tot['hit'], 1e-9):.3f} vs {rtp_t / hit_t:.3f}, x{tot['rtp'] / tot['hit'] / (rtp_t / hit_t):.2f})")
for t, p_t in tier_t.items():
    p = tot[t]
    print(f"  {t:10s} 1 in {1 / p if p else float('inf'):9,.0f}   target 1 in {1 / p_t:9,.0f}   x{p / p_t:5.2f}")
