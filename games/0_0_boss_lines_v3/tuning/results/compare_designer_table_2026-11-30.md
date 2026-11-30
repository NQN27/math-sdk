# Boss Lines v3 vs designer table ("Tỷ lệ" tab), 2026-11-30

Current config = committed tuning + designer_targets_2026_11_26() + Legendary WY66 (accepted 2026-11-30, baked, not committed).
Measured with tune_harness on the current config (tag NOW, _scratch/results/fb/fNOW_*), Legendary = baked WY66 check run.

## Bonus tiers

| Tier | Target mean | Now (sessions) | Gap | Max Win now | Max Win target | Candidate |
|---|---|---|---|---|---|---|
| Bonus (3 SC) | 91 | 90.34 (20k) | -0.7% | 0 / 20k | 0.0028% | - |
| Super (4 SC) | 250 | 242.70 (10k) | -2.9% | 0 / 10k | 0.0194% | - |
| Epic (5 SC) | 2050 | 1895.58 (EP34, 5k) | -7.5% | 0.28% | 0.5% | EP37 2060.6 (+0.5%), MW 0.32% |
| Legendary (6 SC) | 3850 | 3841.02 (WY66, 4k) | -0.2% | 1.75% | 2% | baked |

## Feature (500x)

| Mode | Target | Now | Gap | Max Win | Candidate |
|---|---|---|---|---|---|
| Treasure hunt | 564 | 562.72 (10k) | -0.2% | 0.17% | - |
| Heroic (35% zero) | 403 | 426.6 (HR30; raw 449.5, 31.5% zero) | +5.9% | 0.27% | HR33 408.5 (+1.4%), MW 0.26% |
| Feature 50/50 | 483.5 (96.70%) | 494.7 (98.93%) | +2.3% | | with HR33 485.6 (97.12%) |

## Buy modes (tier mix x tier means)

| Mode | Target | Now | With EP37 |
|---|---|---|---|
| 3+ Scatter 100x (98/1.9/.08/.02) | 96.34 (96.34%) | 95.43 (95.43%) | 95.56 (95.56%) |
| 4+ Scatter 300x (-/98/1.8/.2) | 289.6 (96.53%) | 279.6 (93.22%) | 282.6 (94.21%) |
| Random Bonus 400x (50/40/8/2) | 386.5 (96.62%) | 370.7 (92.68%) | 383.9 (95.98%) |

Gap to 96.7% per buy -> Max Win fence (designer: "Max Win for spins that would be dead"; interpretation unconfirmed).

## Base / Ante (40k spins, raw before optimizer)

| | Base now (baked) | Base BS15 | Ante now (baked) | Ante BS15 / BS16 |
|---|---|---|---|---|
| Mean / spin | 2.10 | 1.094 | 2.06 | 1.253 / - |
| Hit | 60.8% | 54.9% | 59.3% | 53.4% |
| Win per hit (needed at hr 4.2 / 4.4) | 3.45 (2.01) | 1.99 (2.01) | 3.47 (2.04) | 2.35 / 2.04 (2.04) |
| Trigger | 1/174 | 1/233 | 1/31 | 1/34 |
| Dead spin after optimizer (hr fence) | 75.7% / 75.1% target | | | |

## After baking EP37 + HR33 + BS15 base / BS16 ante (verified, current config)

| Mode | Target | Now | Gap | Max Win |
|---|---|---|---|---|
| Bonus | 91 | 90.34 | -0.7% | 0 / 20k |
| Super | 250 | 242.70 | -2.9% | 0 / 10k |
| Epic | 2050 | 2060.59 | +0.5% | 0.32% (target 0.5%) |
| Legendary | 3850 | 3841.02 | -0.2% | 1.75% (target 2%) |
| Treasure hunt | 564 | 563.10 (own reel TH = pre-BS15 BR0; was 582.72 on the BS15 reel) | -0.2% | 0.17% |
| Heroic (35% zero) | 403 | 408.5 (raw 430.5) | +1.4% | 0.26% |
| Feature 50/50 | 483.5 (96.70%) | 485.8 (97.16%) | +0.5% | |
| 3+ Scatter 100x | 96.34 | 95.56 | | |
| 4+ Scatter 300x | 289.6 | 282.6 (94.21%) | -2.4% | |
| Random Bonus 400x | 386.5 | 383.9 (95.98%) | -0.7% | |
| Base (raw) | win/hit 2.01 at hr 4.2 | 1.094/spin, hit 54.9%, win/hit 1.99, trigger 1/233 | | 0 |
| Ante (raw) | win/hit 2.04 at hr 4.4 | 1.087/spin, hit 53.3%, win/hit 2.04, trigger 1/34.5 | | 0 |
