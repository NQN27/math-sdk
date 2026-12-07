# Boss Lines v3: báo cáo đêm 2026-12-06 → 07

Tất cả số liệu tính trên book submit (base/ante 125k, feature/buy3/random_bonus 100k, buy4 / super_ante 102k), trọng số
bảng lookup đã tối ưu. Chưa commit gì. Book của 6 mode cũ **không** chạy lại đêm nay.

## 0. Đang nộp (`library/publish_files`), RTP tính lại chính xác (phân số) từ bảng lookup lúc 07:20

| Mode | Giá | Số book | RTP | Lệch so với 96.7% |
|---|---|---|---|---|
| base | 1 | 125.000 | 96.699999999781% | −2.2e-12 |
| ante | 3 | 125.000 | 96.699999999323% | −6.8e-12 |
| super_ante | 25 | 102.000 | 96.699999999962% | −3.8e-13 |
| feature | 500 | 100.000 | 96.699999999996% | −4.3e-14 |
| buy3 | 100 | 100.000 | 96.699999999985% | −1.5e-13 |
| buy4 | 300 | 102.000 | 96.699999999999% | −1.2e-14 |
| random_bonus | 400 | 100.000 | 96.699999999998% | −1.9e-14 |

Mọi mode ≤ 96.7% và lệch < 1e-10. `index.json` có đủ 7 mode (Super Ante giá 25, trỏ `lookUpTable_super_ante_0.csv`).

## 1. Luật có ghi nhưng không bao giờ xảy ra trong game

Đếm trên toàn bộ 652.000 book (file `event_census_20261207_0037.json`, script `tuning/event_census.py`).

### 1a. Không xảy ra vì designer đã đổi / tắt (có ghi lại trong config)

| Mục trong luật (`Proposal_KichBan1`) | Trong book | Lý do |
|---|---|---|
| Hold and Spin | 0 | Bỏ hẳn 2026-10-07 (QUESTIONS B3) |
| Power Cải tiến (Enhance) | 0 | Không có trong `power_pick_weights`; thay bằng Shuffle (không có trong luật gốc) |
| Sự kiện Wild "nhân thưởng" khi kết nối | 0 | 2026-10-29: Wild mang hệ số từ lúc xuất hiện, kết nối thì cộng vào Global ("collect": x2 162k, x3 94k, x4 34k, x5 18k, x10 3k book) |
| Wild rơi đồng xu (xu đồng/bạc/vàng/kim cương) | 0 | Cùng thay đổi 2026-10-29. **Chỉ còn xu Wild 25.000x trong book Max Win ép (558 book)**, xem mục 1c |
| Ngôi sao (Star) trong Treasure | 0 | Trọng số 0 mọi tier |
| Hệ số toàn cục (Global multiplier) trong Treasure | 0 | Trọng số 0 mọi tier (Global chỉ còn từ Wild collect) → luật "đổi loại xu khi nhân Global" cũng không bao giờ chạy |
| Hệ số vũ khí 2x–10x | 0 | `weapon_factor_weights = {1: 1}`: mọi vũ khí x1 (307.961 book) |
| Boss rơi Wild / Power khi bị đánh | 0 | `boss_drop_chance = 0` |
| Hệ số dòng Heroic > 1 | 0 | `heroic_line_mult_weights = {1: 1}` |
| Super bắt đầu chặng 2, Epic chặng 3, Treasure đầu Epic | 0 | Mọi tier bắt đầu chặng 1 (`bonus_tiers`), không có Treasure đầu Epic |
| Endless 1 boss trên 6 cột | 0 | Designer 2026-12-06: 3 boss |
| Cung tên ÷3 ở Endless | 0 | Designer 2026-12-06: bỏ chia 3 |

### 1b. Không xảy ra và KHÔNG thấy ghi chú quyết định (cần xác nhận)

| Mục | Trong book | Ghi chú |
|---|---|---|
| **Vũ khí ở vòng quay cơ bản / ante / Heroic** | 0 | Reel `BR0`, `ANTE`, `HERO` có 0 vũ khí. Luật: Heroic "đảm bảo ≥ 5 Wild **hoặc Vũ khí**" → thực tế chỉ Wild; base đánh boss chặng 0 chỉ bằng dòng |
| **Không xu Đồng trong Epic (N6)** | Xu Đồng ở Treasure Epic: 43.386 book (gần như mọi phiên Epic) | `epic_min_coin = 0` và Epic bắt đầu chặng 1 (xu tối thiểu 0.2x). Luật N6 bị vô hiệu theo thay đổi chặng bắt đầu, nhưng không thấy ghi rõ |
| Power trong Legendary | Chỉ Replace / Transform / Upgrade (lên H5) | Không Destroy, không Shuffle, Upgrade không ra Wild (theo CN39) |
| Clover vàng x20 | 3 book / 652k | Có xảy ra nhưng cực hiếm; x10: 191 book |
| **Dự trữ tới 3 Power cùng loại** (luật mục 6) | Không bao giờ quá 1 | `power_reserve_cap = 1` (bản bake), không thấy ghi chú quyết định |

### 1c. Ngược lại: book Max Win ép có sự kiện mà chơi thường không bao giờ có

SDK ép Max Win (book `wincap` / `gapwin`) bằng cách đổi xu / túi kế tiếp thành 25.000x (`force_wincap`):
- Mọi tier đã tắt sự kiện Wild từ 2026-10-29, nên cách ép này **làm hiện ra "Wild rơi xu"**, một sự kiện không còn
  tồn tại khi chơi thường.
- Túi 25.000x trong book ép mở ra từ **rương xanh / lam** (base 18, buy3 154 book). Chơi thường, rương xanh trả tối
  đa 4x, rương lam 15x; chỉ rương đỏ có túi 25.000x.

| Mode | Max Win do xu Wild 25.000x | Max Win do túi 25.000x từ rương xanh / lam | Tổng Max Win "không thể có khi chơi thường" |
|---|---|---|---|
| base | 9.95% | 1.57% | 11.5% |
| ante | 1.44% | 0.17% | 1.6% |
| feature (Heroic) | 15.64% | – | 15.6% |
| buy3 | 42.90% | 55.83% (1 book rương đỏ tự nhiên) | **≈ 98.7%** |
| buy4 | 26.80% | 38.84% | **≈ 65.6%** |
| random_bonus | 8.47% | 9.05% | 17.5% |
| super_ante | 13.24% | 14.07% (68 / 69 túi từ rương xanh / lam) | ≈ 27.1% |

Đề xuất: cho `force_wincap` ép bằng đường có thật, ví dụ nâng rương lên đỏ rồi trả túi 25.000x, hoặc xu Treasure
25.000x (có trong bảng xu mọi tier). Không ép qua sự kiện Wild. Cách này phải đổi code và chạy lại book (khoảng 3–4
giờ với 6 luồng); RTP và các tỉ lệ không đổi.

### 1d. Luật bị làm trái (xảy ra dù luật cấm)

| Luật | Thực tế | Lý do |
|---|---|---|
| N6: Epic không có xu Đồng (xu Wild, xu rương, xu Treasure, Star) | Xu Đồng trong Treasure Epic ở 43.386 book (≈ mọi phiên Epic) | Epic bắt đầu chặng 1 (xu tối thiểu 0.2x) và `epic_min_coin = 0`. Nếu N6 còn hiệu lực thì cần đặt lại `epic_min_coin = 5` (đổi phân phối Epic, phải tune lại) |

## 2. Max Win đến từ đâu (theo trọng số thật)

Script `tuning/maxwin_mix.py`, kết quả `maxwin_mix_*.txt`; `tuning/maxwin_coin_share.py`, `maxwin_coin_share_*.txt`.

| Mode | Max Win | Từ 1 xu / túi 25.000x | Dòng x hệ số | Túi rương x hệ số | Treasure + Clover / Clover vàng | Book hiệu dụng* |
|---|---|---|---|---|---|---|
| base | 1 / 1,86 triệu | 36.5% | 12.9% | 37.2% | 1.1% | **12.6** (top 5 book = 61.9%) |
| ante | 1 / 540k | 10.1% | – | 60.0% | 30.0% | **3.7** (top 5 book = 91.1%) |
| feature | 1 / 429 | 46.0% | 36.3% | 3.0% | 14.7% | 285 |
| buy3 | 1 / 23,7k | **98.9%** | 0.9% | 0.1% | 0.04% | 159 |
| buy4 | 1 / 2.938 | 78.5% | 4.1% | 12.4% | 4.1% | 189 |
| random_bonus | 1 / 1.124 | 61.4% | 10.1% | 22.7% | 3.6% | 165 |

\* Book hiệu dụng = (tổng trọng số)² / tổng bình phương trọng số: số book Max Win "thật sự khác nhau" người chơi gặp.

Nhận xét:
- **Mode mua: Max Win gần như chỉ đến từ 1 xu / túi 25.000x** (buy3 98.9%), và phần lớn trong số đó là book ép
  (mục 1c). "Multi cao" hay "rương xịn" gần như không bao giờ là đường tới Max Win.
- **Legendary**: Max Win đến từ xu Treasure 25.000x (base 96%, buy4 88%, random_bonus 94% Max Win Legendary).
- **base / ante: trọng số Max Win dồn vào rất ít book.** Ante: 3 book gánh 90% Max Win; base: 7 book gánh 64%.
  Người chơi trúng Max Win ở base/ante sẽ thường gặp lại đúng những ván đó. Lý do: book `wincap` của base/ante bị ép
  ngay ở vòng quay thường, còn vùng Max Win Epic (0.5%) chỉ có vài book Max Win Epic tự nhiên.
  Cách sửa (cùng lượt chạy lại với mục 1c): cho book `wincap` của base/ante ép Max Win trong Bonus (nhiều Epic),
  như đã làm cho Super Ante.

### 2b. Thử nghiệm: bỏ hết xu / túi 25.000x (`_scratch/ov/mw/NO25K.json`, tune_harness, cùng seed)

| Tier | Phiên | Max Win (hiện tại) | Trong đó từ xu 25.000x | Max Win khi bỏ xu 25.000x |
|---|---|---|---|---|
| Legendary | 10.000 | 217 (2.17%) | 212 (97.7%) | **5 (0.05%)** |
| Epic | 4.000 | 5 (0.13%) | 0 | 5 (không đổi) |
| Super | 40.000 | 5 (0.013%) | 0 | 5 (không đổi) |

Max Win tự nhiên (cộng dồn) ở mọi tier đều từ Treasure có Clover / Nam châm. Legendary đạt 2% Max Win **chỉ nhờ xu
Treasure 25.000x**; bỏ xu này thì phải tune lại Treasure Legendary (Clover / Clover vàng mạnh hơn) mới có lại 2%.

Trung bình Legendary (10.000 phiên, cùng seed, chưa qua optimizer):

| | Trung bình | Trung vị | p90 | p99 | Max Win |
|---|---|---|---|---|---|
| Hiện tại | 4.019x | 3.122x | 5.741x | 25.000x | 1 / 46 |
| Bỏ xu 25.000x | **3.570x** (−11%, dưới mục tiêu 3.850x) | 3.099x | 5.377x | 10.409x | 1 / 2.000 |

Bỏ xu 25.000x thì Legendary mất khoảng 450x trung bình và gần như hết Max Win. Muốn giữ 2% Max Win theo đường "cộng dồn",
phần bù phải nằm ở Clover / Clover vàng / Nam châm của Treasure Legendary, tức là phải tune lại.

## 3. Phiên "suýt Max Win" (10.000x – 24.999x)

### Hiện tại (bảng đang nộp)

| Mode | 5k–10k | 10k–15k | 15k–20k | 20k–25k | Max Win | Phiên ≥10k mỗi Max Win |
|---|---|---|---|---|---|---|
| base | 1/187k | 1/702k | 1/1,29 tr | 1/18,2 tr | 1/1,86 tr | 4.2 |
| ante | 1/21k | 1/125k | 1/382k | 1/508k | 1/540k | 6.8 |
| feature | 1/927 | 1/3.106 | 1/9.724 | 1/16.545 | 1/429 | **0.21** |
| buy3 | 1/12k | 1/52k | 1/202k | 1/395k | 1/23,7k | **0.63** |
| buy4 | 1/2.235 | 1/25k | 1/88k | 1/265k | 1/2.938 | **0.16** |
| random_bonus | 1/1.174 | 1/41,6k | 1/141k | 1/444k | 1/1.124 | **0.04** |

Ở các mode mua, Max Win nhiều hơn hẳn phiên suýt Max Win: người chơi hoặc nổ Max Win (thường từ 1 xu 25.000x),
hoặc dừng dưới 10k. Gần như không có cảm giác "suýt nữa".

### Thử nghiệm (chưa áp dụng): ép phần 10k–25k trong mỗi tier = RATIO x tỉ lệ Max Win của tier

Script `tuning/near_miss_exp.py RATIO`. Kết quả nằm ở `tuning/results/near_miss_<RATIO>/`, **không** nằm trong
`publish_files`. RTP, trung bình từng tier và tỉ lệ Max Win có vùng ép riêng vẫn đúng tuyệt đối. Chỉ có trọng số
trong cùng tier được dời sang các phiên 10k–25k.

| Mode | Hiện tại (phiên ≥10k mỗi Max Win) | RATIO 1 | RATIO 2 |
|---|---|---|---|
| base | 4.19 | 4.31 | 4.43 |
| ante | 6.80 | 6.97 | 7.72 |
| feature | 0.21 | 0.83 | 1.62 |
| buy3 | 0.63 | 1.33 | 2.10 |
| buy4 | 0.16 | 0.94 | 1.87 |
| random_bonus | 0.04 | 0.99 | 1.98 |

Lưu ý:
- **ante, RATIO 2**: Max Win ante đổi từ 1/539.533 thành 1/543.947. Lý do: Max Win Legendary ở ante không có vùng ép
  riêng, nên bị co theo khi dời trọng số.
- **buy3**: phần tăng thêm dồn vào ít book. Số book hiệu dụng của phiên suýt Max Win là 24 ở RATIO 1 và 15 ở RATIO 2;
  riêng tier Normal chỉ có 6 book 10k–25k. Nên chạy thêm book trước khi áp dụng cho buy3.
- Muốn áp dụng thì phải: đưa bước này vào `exact_weights.py` (sau một cờ), chạy lại `exact_weights` và
  `verify_opt`. Không phải chạy lại book.

## 4. Super Ante (mode mới, đã có book + bảng tối ưu)

Sheet designer (tab "Tỷ lệ", `tuning/targets/mode_rates_2026-12-06.csv`) giá 10x; theo yêu cầu 2026-12-07: **giá 25x,
mọi tỉ lệ x 2.5**. Reel ANTE, quay không vào Bonus thì trả 0. Book `super_ante` 102.000 (6 luồng), Max Win ép luôn
nằm trong Bonus, vùng Max Win riêng cho Epic (0.5%) và Legendary (2%).

| | Mục tiêu | Kết quả (`verify_exact_superante_20261207_0634.txt`) |
|---|---|---|
| RTP | 96.7%, không vượt | 96.699999999962% (sai số 3.8e-12) |
| Normal | 1.875% (1/53), TB 91 | 1/53.3, 91.0000 |
| Super | 1.017% (1/98), TB 250 | 1/98.3, 250.0000 |
| Epic | 0.5025% (1/199), TB 2050 | 1/199.0, 2050.0000 |
| Legendary | 0.25% (1/400), TB 3850 | 1/400.0, 3850.0000 |
| Max Win Epic | 0.5% phiên Epic | 1/39.801 ván = 0.5% |
| Max Win Legendary | 2% phiên Legendary | 1/20.000 ván = 2.0% |
| Max Win tổng | | 1 / 13.297 ván (mức trần 25.000x cược gốc = 1.000 lần cược Super Ante) |
| Quay trắng | | 96.36% |
| Phiên ≥10k mỗi Max Win | | 0.30 (10k–15k 1/77,6k; 15k–20k 1/147k; 20k–25k 1/343k) |
| Nguồn Max Win | | 88% từ 1 xu / túi 25.000x (xu Treasure 60.9%, túi 14.1%, xu Wild 13.2%); book hiệu dụng 115 |
| Max Win "không thể có khi chơi thường" | | ≈ 27% (xu Wild 13.2% + túi 25.000x từ rương xanh / lam): book tạo khi `force_wincap_natural` còn tắt, xem mục 1c |

Sáu mode cũ không bị đụng: fence trong `math_config.json` giống hệt, bảng lookup đã tối ưu được sao lưu rồi đặt lại
(so byte). Bản sao lưu: `library/_backup_before_superante_*`.

## 5. Việc cần bạn quyết định

1. **Chạy lại book để Max Win ép đi đường có thật** (mục 1c) và cho base/ante ép Max Win trong Bonus (mục 2):
   bật `force_wincap_natural = True` (đã code + test, đang tắt), đổi `wincap` của base/ante sang trong Bonus,
   chạy lại book 7 mode với 6 luồng (~3–4 giờ) + optimizer + exact.
2. **Phiên suýt Max Win**: chọn RATIO (1 hoặc 2) để đưa vào `exact_weights` (mục 3), không cần chạy lại book.
3. **Legendary dựa vào xu Treasure 25.000x** cho 98% Max Win (mục 2b): giữ, hay tune lại cho Max Win đến từ Clover /
   Nam châm.
4. **N6 (không xu Đồng trong Epic)**: còn hiệu lực không (mục 1d)?
5. Vũ khí ở base / ante / Heroic: xác nhận không có là đúng ý (mục 1b).

## 6. Thay đổi chưa commit (chờ "chốt")

- `game_config.py`: Endless 3 boss + Super SE3 (`designer_endless_2026_12_06`); Super Ante (`super_ante`, giá 25,
  tỉ lệ, `base_maxwin_fence_tiers_by_mode`); cờ `force_wincap_natural` (tắt).
- `game_executables.py`: HP Endless theo từng boss; `cells` trong `wildCollect`; nhánh `force_wincap_natural`.
- `game_optimization.py`: Super Ante (không có fence basegame), fence Max Win theo mode.
- `run.py`, `tuning/run_candidate.py` (`BOOK_THREADS`), `tuning/exact_weights.py` (chỉnh cả khi RTP hụt dưới mục tiêu),
  `exact_rtp.py`, `sample_rtp_lookup.py`, `verify_opt.py` (giá Super Ante).
- Test: `test_endless_three_bosses_each_grow_from_own_hp`, `test_legendary_wild_collect_names_its_cells`, Super Ante
  trong `test_round_invariants`, `test_forced_maxwin_natural_path` (130 test qua).
- Script mới: `tuning/event_census.py`, `maxwin_coin_share.py`, `maxwin_mix.py`, `near_miss_exp.py`.
- Ngoài thư mục game có sẵn thay đổi không phải của đêm nay: `optimization_program/src/setup.toml` (optimizer tự ghi
  mỗi lần chạy), `src/calculations/symbol.py`.
- Player (ngoài repo): `D:\Stake Engine\BossLines_Special_2026-12-07.html` (phiên đặc biệt) và
  `BossLines_Player_2026-12-06.html` có nút "Lượt trước".

**Đang nộp** (`library/publish_files`): 6 mode cũ (bảng exact đêm 06/12, đã sửa base về sai số 2.2e-12) + Super Ante.
**Thử nghiệm, không nộp**: `tuning/results/near_miss_1/`, `near_miss_2/`, override `_scratch/ov/mw/NO25K.json`.
