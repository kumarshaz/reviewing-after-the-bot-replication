---
title: "Track 1 Pipeline 19B N=1,000 Line-Level git blame SZZ Validation & Precision Parity Report"
intent: "Reports the deterministic SHA-256 stratified N=1,000 (250/arm) line-level git blame SZZ precision audit and dedicated arrival-order audit across the 1,171-repo census, with Wilson 95% CIs, Fisher/chi2 parity, TOST equivalence power, and calibrated 30d SZZ rates."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-29"
---

# Track 1 — `N = 1,000` Line-Level `git blame` SZZ Validation & Parity Report (`p19b`)

**Generated UTC:** `2026-11-29T00:15:54.341219+00:00`  
**Script:** `src/pipelines/p19b_track1_line_blame_n1000.py` (Zero Fabrication · Zero RNG · Bounded `--first-parent --since=<merged_dt - 14d>` · Zero Writes to `scratch/git_clones/`)

---

## 1. Review-Arm Line-Level `git blame` Audit (`N = 1,000` Sampled, `980` Verifiable)
- **Pooled File-to-Line Precision:** Strict `git blame` = **`30.82%`** `[28.01, 33.78]` | Strict + Proximity (`±5L`) = **`50.1%`** `[46.98, 53.23]`.
- **4-Arm Omnibus $\chi^2$ Homogeneity:** Strict $\chi^2 = 0.9844$ ($p = 0.8050$); Strict+`±5L` $\chi^2 = 4.6621$ ($p = 0.1983$).

| Review Arm | Sampled (`Verifiable`) | Strict `git blame` (`k/n`, `%` `[95% CI]`) | Strict+`±5L` (`k/n`, `%` `[95% CI]`) | File 30d SZZ | Calibrated Strict 30d SZZ `[95% CI]` | Calibrated `±5L` 30d SZZ `[95% CI]` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Agent+SilentOrSelfMerge` | `250` (`243`) | `80/243` (**32.92%** `[27.32, 39.06]`) | `135/243` (**55.56%** `[49.27, 61.67]`) | `46.72%` | **`15.38%`** `[12.51, 18.25]` | **`25.96%`** `[22.76, 29.15]` |
| `Agent+HumanOnly` | `250` (`246`) | `75/246` (**30.49%** `[25.07, 36.5]`) | `122/246` (**49.59%** `[43.4, 55.8]`) | `34.34%` | **`10.47%`** `[8.42, 12.52]` | **`17.03%`** `[14.7, 19.36]` |
| `Agent+ProseBot+Human` | `250` (`243`) | `70/243` (**28.81%** `[23.48, 34.8]`) | `120/243` (**49.38%** `[43.16, 55.63]`) | `40.39%` | **`11.63%`** `[9.19, 14.08]` | **`19.95%`** `[17.02, 22.87]` |
| `Human_Baseline` | `250` (`248`) | `77/248` (**31.05%** `[25.62, 37.06]`) | `114/248` (**45.97%** `[39.87, 52.18]`) | `41.79%` | **`12.98%`** `[10.51, 15.44]` | **`19.21%`** `[16.5, 21.92]` |

### Review-Arm Precision Parity, Achieved Power & TOST Equivalence Tests

| Contrast | Metric | Diff (`pp`) | Fisher $p$ | Exact Diff Power (80% MDE) | TOST `±10pp` $p$ (Equiv Power) | TOST `±15pp` $p$ (Equiv Power) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Agent+SilentOrSelfMerge_vs_Agent+HumanOnly` | `strict_line_precision` | `+2.43` | `0.6271` | `7.84%` (`-11.02/12.25 pp`) | `0.0361` (`53.54%`) | `0.0014` (`94.51%`) |
| `Agent+SilentOrSelfMerge_vs_Agent+HumanOnly` | `strict_or_proximity_precision` | `+5.96` | `0.2051` | `24.88%` (`-12.82/12.82 pp`) | `0.1852` (`43.09%`) | `0.0225` (`90.63%`) |
| `Agent+ProseBot+Human_vs_Agent+HumanOnly` | `strict_line_precision` | `-1.68` | `0.6933` | `6.5%` (`-11.02/12.25 pp`) | `0.0220` (`56.22%`) | `0.0006` (`95.3%`) |
| `Agent+ProseBot+Human_vs_Agent+HumanOnly` | `strict_or_proximity_precision` | `-0.21` | `1.0000` | `4.67%` (`-12.82/12.82 pp`) | `0.0152` (`42.9%`) | `0.0005` (`90.55%`) |
| `Human_Baseline_vs_Agent+HumanOnly` | `strict_line_precision` | `+0.56` | `0.9225` | `4.65%` (`-11.06/12.22 pp`) | `0.0115` (`55.45%`) | `0.0003` (`95.08%`) |
| `Human_Baseline_vs_Agent+HumanOnly` | `strict_or_proximity_precision` | `-3.63` | `0.4712` | `11.71%` (`-12.77/12.79 pp`) | `0.0779` (`43.8%`) | `0.0057` (`90.94%`) |

---

## 2. Dedicated Arrival-Order Line-Level `git blame` Breakdown (`N = 617` Sampled, `605` Verifiable)

| Arrival / ZeroInline Arm | Sampled (`Verifiable`) | Strict `git blame` (`k/n`, `%` `[95% CI]`) | Strict+`±5L` (`k/n`, `%` `[95% CI]`) | File 30d SZZ | Calibrated Strict 30d SZZ | Calibrated `±5L` 30d SZZ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `1_Bot_First` | `250` (`244`) | `73/244` (**29.92%** `[24.52, 35.94]`) | `118/244` (**48.36%** `[42.16, 54.61]`) | `39.33%` | **`11.77%`** `[9.31, 14.23]` | **`19.02%`** `[16.1, 21.95]` |
| `1a_Bot_First_ZeroInline` | `142` (`136`) | `36/136` (**26.47%** `[19.78, 34.46]`) | `61/136` (**44.85%** `[36.75, 53.24]`) | `36.66%` | **`9.7%`** `[6.77, 12.63]` | **`16.44%`** `[12.86, 20.03]` |
| `1b_Bot_First_WithInline` | `108` (`108`) | `37/108` (**34.26%** `[25.99, 43.61]`) | `57/108` (**52.78%** `[43.43, 61.94]`) | `43.35%` | **`14.85%`** `[10.58, 19.13]` | **`22.88%`** `[17.96, 27.81]` |
| `2_Human_First` | `117` (`115`) | `38/115` (**33.04%** `[25.12, 42.07]`) | `58/115` (**50.43%** `[41.43, 59.41]`) | `44.83%` | **`14.81%`** `[10.47, 19.15]` | **`22.61%`** `[17.51, 27.71]` |
| `3_No_Tier1_Bot` | `250` (`246`) | `75/246` (**30.49%** `[25.07, 36.5]`) | `122/246` (**49.59%** `[43.4, 55.8]`) | `34.34%` | **`10.47%`** `[8.42, 12.52]` | **`17.03%`** `[14.7, 19.36]` |

| Arrival Contrast | Metric | Diff (`pp`) | Fisher $p$ | Exact Diff Power | TOST `±10pp` $p$ (`±15pp` $p$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `1_Bot_First_vs_3_No_Tier1_Bot` | `strict_line_precision` | `-0.57` | `0.9218` | `4.71%` | `0.0115` (`0.0003`) |
| `1_Bot_First_vs_3_No_Tier1_Bot` | `strict_or_proximity_precision` | `-1.23` | `0.7872` | `5.56%` | `0.0261` (`0.0012`) |
| `1a_Bot_First_ZeroInline_vs_3_No_Tier1_Bot` | `strict_line_precision` | `-4.02` | `0.4803` | `11.73%` | `0.1057` (`0.0109`) |
| `1a_Bot_First_ZeroInline_vs_3_No_Tier1_Bot` | `strict_or_proximity_precision` | `-4.74` | `0.3936` | `12.81%` | `0.1616` (`0.0270`) |
| `1_Bot_First_vs_2_Human_First` | `strict_line_precision` | `-3.13` | `0.5437` | `8.25%` | `0.0963` (`0.0122`) |
| `1_Bot_First_vs_2_Human_First` | `strict_or_proximity_precision` | `-2.07` | `0.7353` | `5.55%` | `0.0805` (`0.0111`) |

---

## 3. Benjamini-Hochberg FDR Adjusted Parity Tests

| Parity Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |
| :--- | :---: | :---: | :---: |
| `ReviewArm_Omnibus_Chi2_Strict` | `0.8050` | `0.9935` | `False` |
| `ReviewArm_Omnibus_Chi2_StrictOrProx` | `0.1983` | `0.9935` | `False` |
| `ReviewArm_Agent+SilentOrSelfMerge_vs_Agent+HumanOnly_strict_line_precision` | `0.6271` | `0.9935` | `False` |
| `ReviewArm_Agent+SilentOrSelfMerge_vs_Agent+HumanOnly_strict_or_proximity_precision` | `0.2051` | `0.9935` | `False` |
| `ReviewArm_Agent+ProseBot+Human_vs_Agent+HumanOnly_strict_line_precision` | `0.6933` | `0.9935` | `False` |
| `ReviewArm_Agent+ProseBot+Human_vs_Agent+HumanOnly_strict_or_proximity_precision` | `1.0000` | `1.0000` | `False` |
| `ReviewArm_Human_Baseline_vs_Agent+HumanOnly_strict_line_precision` | `0.9225` | `0.9935` | `False` |
| `ReviewArm_Human_Baseline_vs_Agent+HumanOnly_strict_or_proximity_precision` | `0.4712` | `0.9935` | `False` |
| `Arrival_1_Bot_First_vs_3_No_Tier1_Bot_strict_line_precision` | `0.9218` | `0.9935` | `False` |
| `Arrival_1_Bot_First_vs_3_No_Tier1_Bot_strict_or_proximity_precision` | `0.7872` | `0.9935` | `False` |
| `Arrival_1a_Bot_First_ZeroInline_vs_3_No_Tier1_Bot_strict_line_precision` | `0.4803` | `0.9935` | `False` |
| `Arrival_1a_Bot_First_ZeroInline_vs_3_No_Tier1_Bot_strict_or_proximity_precision` | `0.3936` | `0.9935` | `False` |
| `Arrival_1_Bot_First_vs_2_Human_First_strict_line_precision` | `0.5437` | `0.9935` | `False` |
| `Arrival_1_Bot_First_vs_2_Human_First_strict_or_proximity_precision` | `0.7353` | `0.9935` | `False` |
