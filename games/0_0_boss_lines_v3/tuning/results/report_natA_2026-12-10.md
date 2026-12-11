# Option A report (2026-12-10): code tuned first, weights only for small fixes

All work is in the duplicate `games/0_0_boss_lines_v3_fix` (`game_id = 0_0_boss_lines_v3_fix`). The main
`0_0_boss_lines_v3` and its backups are unchanged; this was checked by an independent agent.

## Code changes (duplicate only)

1. `feature_bonus_entry` Bonus target 260x -> 700x. Natural play pays about 705x (v5b books) / 773x (20k sim).
2. New reels for base / ante only, built by `gen_reels.py` (`BR0N`, `ANTEN`, natA r2 / e5). BR0 is still used by the
   buy modes and ANTE by Super Ante. The reels use three symbol groups in segments of 6, wild 0.3%, weapons 0.1% and
   per-column Scatter `col_sc`. Paytable, damage and HP are unchanged.
3. `exact_weights.py` TILT: near-miss books are only topped up when the tilt gives them less than the target, never
   pulled down. Reviewed by an agent; its fixes don't change any result.

## Natural play vs targets (200k natural spins, no forcing)

| | before (v5b) | after |
|---|---|---|
| base: spins that win | x2.29 | x0.90 |
| base: base-game RTP | x2.63 | x1.10 |
| base: Bonus / Super trigger | x2.36 / x0.83 | x1.93 / x0.72 |
| ante: spins that win | x2.32 | x0.95 |
| ante: base-game RTP | x2.76 | x1.16 |
| ante: Bonus / Super trigger | x2.80 / x1.77 | x1.35 / x0.76 |
| feature: Treasure hunt -> Bonus mean | x0.37 | x0.99 |

Epic / Legendary can't be reached naturally with independent reels (5-6 Scatters), so the weights keep boosting
them.

## New books and results

- base 504,000 and ante 400,000 books on the new reels; 0 payouts off 0.1x; forced books OK.
- Both weightings:
  - RTP <= 96.7% in all 7 modes, with the largest gap 2e-11.
  - Tier rates and means exactly as set.
  - Max Win: base 1 in 1,161,446 (1,764 books, 1,474 effective); ante 1 in 254,926.
  - The single 25k item share of Max Win is <= 30%.
  - `submit_check` 0 problems, 0 warnings; Studio check 6 of 6 risk checks pass.
- Near-miss per Max Win (min-tilt): every tier >= 2.5. The lowest are buy4 Legendary 2.7 (topped up with
  NEAR_RATIO 3.3) and random_bonus Legendary 2.9. With the current weights, buy4 Legendary is 2.2 (below 2.5).

## Item drift (live vs natural, within each group)

| mode | items >20% off (current) | items >20% off (min-tilt) | median shift (current) | median shift (min-tilt) |
|---|---|---|---|---|
| base | 143 | 10 | 55% | 1% |
| ante | 139 | 9 | 48.5% | 2% |
| super_ante | 77 | 0 | 51% | 0% |
| feature | 32 | 0 | 45.5% | 1% |
| buy3 | 76 | 1 | 54.5% | 2% |
| buy4 | 65 | 0 | 27% | 1% |
| random_bonus | 114 | 0 | 32% | 1% |

What is left with min-tilt is base/ante base spins: rarer items x0.6-0.8. Their base-game mean per win is still
about 12% above target.

## Recommendation

Use the duplicate's books with the min-tilt weights (`library/tilt_natA`).

The duplicate's `library/publish_files` and `library/upload_natA_20261210_1444` hold the CURRENT-method weights.
The min-tilt lookups are only in `library/tilt_natA`. Nothing has been published, committed or pushed.

## 2026-12-11: min-tilt chosen by the user

- `library/publish_files` lookups = `library/tilt_natA` (byte-identical); books and index.json unchanged.
- Upload folder: `library/upload_natA_tilt_20261211` (15 files, real copies). submit_check 0 problems, 0 warnings;
  Studio 6 of 6 risk checks pass.
- `tuning/exact_weights.py`: TILT=1 is now the default (TILT=0 gives the old method); buy4 uses NEAR_RATIO 3.3 by
  default. A default run reproduces tilt_natA byte for byte in all 7 modes.
- `library/configs/config.json` regenerated: hashes match publish_files. std (volatility) goes up with min-tilt:
  base 39.57 -> 42.16, ante 25.14 -> 31.9, super_ante 13.03 -> 14.31, feature 2.73 -> 3.3, buy3 2.53 -> 3.8,
  buy4 2.26 -> 3.38, random_bonus 2.59 -> 3.19.
- Backup of the previous (current-method) weights and configs: `library/_backup_before_tiltswitch_20261211_1030`.
- The main 0_0_boss_lines_v3 is untouched. Nothing committed or pushed.

## 2026-12-11: merged into 0_0_boss_lines_v3 (user: "Just accept all")

- Copied from the duplicate: game_config.py (game_id kept 0_0_boss_lines_v3), gen_reels.py, reels BR0N / ANTEN,
  tuning/exact_weights.py (TILT=1 default), nat_fit.py, nat_grid.sh, overrides/natA; library publish_files,
  lookup_tables, forces, book_flags and the base / ante verification + event configs. config.json regenerated.
- Checks in main: 135 tests pass; a default exact_weights run gives the published lookups byte for byte in all 7
  modes; upload folder `library/upload_natA_tilt_20261211` (byte-identical to the duplicate's) passes submit_check
  and Studio.
- Backup of main before the merge: `library/_backup_before_natA_merge_20261211_1047` (hard links, so no extra disk).
  Older backups and upload folders are unchanged (size + mtime checked against a listing taken before the merge).
