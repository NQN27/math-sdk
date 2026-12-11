"""Base / Ante natural play vs the optimizer fences (user 2026-12-10, option A: tune the code so natural play is near
the fences and the weights only make small fixes).

usage: python tuning/nat_fit.py MODE N overrides.json TAG      (MODE: base | ante)
Runs base_stats.py (natural spins, a triggered Bonus not played) and prints, next to the fence targets:
  win spins = spins without a trigger that pay > 0; base RTP = their pay per spin (x base bet); trigger rate per tier.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
mode, n, ov, tag = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
COST = {"base": 1, "ante": 3}[mode]
out = subprocess.run([sys.executable, "-u", os.path.join(HERE, "base_stats.py"), mode, n, ov, tag],
                     capture_output=True, text=True, cwd=GAME)
saved = [l.split("saved ", 1)[1].strip() for l in out.stdout.splitlines() if "saved " in l]
if not saved:
    sys.exit(out.stdout + out.stderr)
base = saved[0][:-5]
wins = [float(x) for x in open(base + ".csv")]
tiers = [x.strip() for x in open(base + "_tiers.csv")]
N = len(wins)
fences = {f["bet_mode"]: f["fences"] for f in json.load(open(os.path.join(GAME, "library", "configs", "math_config.json")))["fences"]}[mode]
fx = {f["name"]: f for f in fences}
hit_t = 1 / float(fx["basegame"]["hr"])
rtp_t = float(fx["basegame"]["rtp"]) * COST
tier_t = {"bonus": 1 / float(fx["freegame"]["hr"]), "super": 1 / float(fx["super"]["hr"]),
          "epic": 1 / float(fx["epic"]["hr"]), "legendary": 1 / float(fx["legendary"]["hr"])}
hit = sum(1 for w, t in zip(wins, tiers) if t == "-" and w > 0) / N
rtp = sum(w for w, t in zip(wins, tiers) if t == "-") / N
print(f"[{tag}] {mode} n={N}")
print(f"  win spins  {100 * hit:6.2f}%   target {100 * hit_t:6.2f}%   x{hit / hit_t:5.2f}")
print(f"  base RTP   {rtp:7.4f}    target {rtp_t:7.4f}    x{rtp / rtp_t:5.2f}   (per win {rtp / max(hit, 1e-9):.3f} vs {rtp_t / hit_t:.3f})")
for t, p_t in tier_t.items():
    p = sum(1 for x in tiers if x == t) / N
    print(f"  {t:10s} 1 in {1 / p if p else float('inf'):9,.0f}   target 1 in {1 / p_t:9,.0f}   x{p / p_t:5.2f}")
print("  " + [l for l in out.stdout.splitlines() if "source" in l][0].strip())
