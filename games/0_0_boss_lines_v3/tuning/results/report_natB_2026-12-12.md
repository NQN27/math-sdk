# natB report (2026-12-12): base Bonus rate + base-game pay (user items 1 and 3)

Duplicate `0_0_boss_lines_v3_fix` only; main `0_0_boss_lines_v3` unchanged. Backup before natB:
`library/_backup_before_natB_20261211_2317` (code + library).

## Code changes
- Base / ante spins draw one of three reels per spin (`game_config.base_reel_mix`):
  base BR0N 97.386% / BR0W 2.6% / BR0H 0.014%; ante ANTEN 97.228% / ANTEW 2.72% / ANTEH 0.052%.
  Same symbols, Scatter density cold / warm / hot (gen_reels.py, natB m1). With one reel, Bonus and Super cannot both
  be right (Super/Bonus ~ (3/4) q/(1-q)); the mix fits all four tiers.
- Shape: Wild 0.3% -> 0.15%, seg 6 -> 4, high symbols x1.15 (fewer H made pay go UP through cascades; Wild is the lever).
- Paytable, damage, HP, coin values unchanged. tune_harness `_reel_weights`, tuning/nat_mix.py (per-reel sims combined).

## Natural vs target (each reel simulated on its own, combined by weight)
| | natA base | natB base | natA ante | natB ante |
|---|---|---|---|---|
| win spins | x0.90 | x0.99 | x0.95 | x1.03 |
| base-game RTP | x1.10 | x0.96 | x1.16 | x0.96 |
| pay per win | x1.22 | x0.96 | x1.22 | x0.93 |
| Bonus | x1.93 | x0.99 | x1.35 | x1.00 |
| Super | x0.72 | x0.90* | x0.76 | x0.89* |
| Epic | 0 | x1.08 | ~0 | x0.95 |
| Legendary | 0 | x1.10 | ~0 | x1.01 |
*measured before the warm reel weight was raised ~5%.
(Correction: the earlier report's "about 12% above target" pay per win was really 22%.)

fence_gap basegame (natural mean / needed): base 0.879 -> 1.101, ante 0.885 -> 1.124 (now slightly below, so the
tilt lifts big wins a little instead of pulling them down).

## Books (base 504k, ante 400k) + min-tilt weights
- RTP 96.7% in all 7 modes (largest gap 1.1e-9). Max Win: base 1 in 1,201,562, ante 1 in 252,116; single 25k item
  share <= 30%.
- Near-miss per Max Win: base Legendary 2.9, ante 2.9, super_ante 3.2, buy4 2.7, random_bonus 2.9 (all >= 2.5).
- submit_check 0 problems, 0 warnings; Studio 6 of 6; 135 tests; config.json hashes match publish_files.
- std: base 42.16 -> 42.46, ante 31.9 -> 31.49, other modes unchanged.
- Upload folder: `library/upload_natB_20261211_2342`.

## Item drift (min-tilt, items off by >20%)
| mode | natA | natB |
|---|---|---|
| base | 10 | 3 (coin dong x1.21, chest bag 12 x1.20, bag 15 x1.25) |
| ante | 9 | 0 |
| others | 1 (buy3) | 1 (buy3, unchanged) |
Base / ante chest bags 8-15: x0.62-0.77 before, x1.14-1.25 now. Median shift 0-2% in every mode.
