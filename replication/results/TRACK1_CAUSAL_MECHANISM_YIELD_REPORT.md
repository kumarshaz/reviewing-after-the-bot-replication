---
title: "Track 1 Causal Mechanism (ZeroInline / ZeroCommit) and Same-Repo Defect Throughput Yield Report"
intent: "Reports the evidence-first empirical refutation of benign pre-merge bot absorption and reverse causality on all 6,004 curated human-reviewed AIDev PRs, plus same-repo defect throughput yield per 100 submitted PRs."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-25"
---

# Track 1 — Causal Mechanism Decomposition & Same-Repo Defect Throughput Yield

**Generated UTC:** `2026-11-25T02:42:20.697417+00:00`  
**Script:** `src/pipelines/p18b_track1_causal_mechanism_and_yield.py` (Zero GitHub/LLM API keys; deterministic statistics only)

---

## 1. Test A — Refuting Benign Pre-Merge Bot Absorption (`ZeroInline` Decomposition)

- **Corpus:** `N = 6,004` curated human-reviewed AIDev PRs (`Cohort C = 1,676`; `Bot_First = 1,284` [`ZeroInline = 765`, `WithInline = 519`]; `Human_First = 392`; `No_Tier1_Bot = 4,328`).
- **Inline Attribution Precision Fix:** Inline comments in `pr_review_comments_v2.parquet` posted by `copilot-pull-request-reviewer[bot]` record `rc.user = 'Copilot'` with `r.user = 'copilot-pull-request-reviewer[bot]'` and `rc.user_type = 'Bot'`. Both direct `rc.user` matches and parent-review `r.user` bot matches (excluding `copilot-swe-agent[bot]`) are counted.

| Arm | `N` | `first_rev_cr` (`k/n`, `%` `[95% CI]`) | `any_cr` (`k/n`, `%` `[95% CI]`) | `merge_rate` (`k/n`, `%` `[95% CI]`) |
| :--- | :---: | :---: | :---: | :---: |
| `1a_Bot_First_ZeroInline` | `765` | `35/765` (**4.58%** `[3.31, 6.3]`) | `48/765` (**6.27%** `[4.76, 8.22]`) | `647/765` (**84.58%** `[81.84, 86.96]`) |
| `1b_Bot_First_WithInline` | `519` | `25/519` (**4.82%** `[3.28, 7.01]`) | `47/519` (**9.06%** `[6.88, 11.83]`) | `410/519` (**79.0%** `[75.29, 82.28]`) |
| `1_Bot_First_Pooled` | `1,284` | `60/1284` (**4.67%** `[3.65, 5.97]`) | `95/1284` (**7.4%** `[6.09, 8.96]`) | `1057/1284` (**82.32%** `[80.14, 84.31]`) |
| `2_Human_First` | `392` | `55/392` (**14.03%** `[10.94, 17.82]`) | `77/392` (**19.64%** `[16.01, 23.86]`) | `303/392` (**77.3%** `[72.9, 81.17]`) |
| `3_No_Tier1_Bot` | `4,328` | `604/4328` (**13.96%** `[12.96, 15.02]`) | `746/4328` (**17.24%** `[16.14, 18.39]`) | `3210/4328` (**74.17%** `[72.84, 75.45]`) |

### Within-Repo Mantel-Haenszel & Fisher Exact Contrasts (`first_rev_cr`, `any_cr`, `is_merged`)

| Contrast | Outcome | Treat `%` | Ctrl `%` | Fisher $p$ | Within-Repo `OR_MH` `[95% CI]` (Repos, CMH $p$) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `Bot_First_ZeroInline_vs_Human_First` | `first_rev_cr` | `4.58%` (`35/765`) | `14.03%` (`55/392`) | `4.47e-08` | `0.2716` `[0.1112, 0.6632]` (`61`r, `p=6.26e-03`) |
| `Bot_First_ZeroInline_vs_Human_First` | `any_cr` | `6.27%` (`48/765`) | `19.64%` (`77/392`) | `2.30e-11` | `0.2274` `[0.1057, 0.489]` (`61`r, `p=1.56e-04`) |
| `Bot_First_ZeroInline_vs_Human_First` | `is_merged` | `84.58%` (`647/765`) | `77.3%` (`303/392`) | `2.69e-03` | `1.0752` `[0.6132, 1.8854]` (`61`r, `p=9.15e-01`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `first_rev_cr` | `4.58%` (`35/765`) | `13.96%` (`604/4328`) | `2.24e-15` | `0.3631` `[0.1971, 0.6687]` (`107`r, `p=7.84e-04`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `any_cr` | `6.27%` (`48/765`) | `17.24%` (`746/4328`) | `5.43e-17` | `0.6035` `[0.3652, 0.9974]` (`107`r, `p=5.60e-02`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `is_merged` | `84.58%` (`647/765`) | `74.17%` (`3210/4328`) | `1.67e-10` | `1.8173` `[1.3061, 2.5285]` (`107`r, `p=4.12e-04`) |
| `Bot_First_WithInline_vs_Human_First` | `first_rev_cr` | `4.82%` (`25/519`) | `14.03%` (`55/392`) | `1.49e-06` | `0.2593` `[0.0892, 0.7539]` (`64`r, `p=2.14e-02`) |
| `Bot_First_WithInline_vs_Human_First` | `any_cr` | `9.06%` (`47/519`) | `19.64%` (`77/392`) | `5.82e-06` | `0.3628` `[0.1644, 0.8005]` (`64`r, `p=1.05e-02`) |
| `Bot_First_WithInline_vs_Human_First` | `is_merged` | `79.0%` (`410/519`) | `77.3%` (`303/392`) | `5.70e-01` | `0.6861` `[0.382, 1.2324]` (`64`r, `p=2.40e-01`) |
| `Bot_First_WithInline_vs_No_Tier1_Bot` | `first_rev_cr` | `4.82%` (`25/519`) | `13.96%` (`604/4328`) | `1.21e-10` | `0.3484` `[0.1747, 0.695]` (`106`r, `p=1.86e-03`) |
| `Bot_First_WithInline_vs_No_Tier1_Bot` | `any_cr` | `9.06%` (`47/519`) | `17.24%` (`746/4328`) | `5.98e-07` | `0.6942` `[0.4001, 1.2046]` (`106`r, `p=2.07e-01`) |
| `Bot_First_WithInline_vs_No_Tier1_Bot` | `is_merged` | `79.0%` (`410/519`) | `74.17%` (`3210/4328`) | `1.62e-02` | `0.9945` `[0.6961, 1.4206]` (`106`r, `p=9.75e-01`) |
| `Bot_First_ZeroInline_vs_WithInline` | `first_rev_cr` | `4.58%` (`35/765`) | `4.82%` (`25/519`) | `8.93e-01` | `1.0959` `[0.5127, 2.3423]` (`98`r, `p=9.65e-01`) |
| `Bot_First_ZeroInline_vs_WithInline` | `any_cr` | `6.27%` (`48/765`) | `9.06%` (`47/519`) | `6.53e-02` | `0.6793` `[0.3646, 1.2657]` (`98`r, `p=2.75e-01`) |
| `Bot_First_ZeroInline_vs_WithInline` | `is_merged` | `84.58%` (`647/765`) | `79.0%` (`410/519`) | `1.12e-02` | `1.5855` `[1.013, 2.4816]` (`98`r, `p=4.86e-02`) |
| `Bot_First_Pooled_vs_No_Tier1_Bot` | `first_rev_cr` | `4.67%` (`60/1284`) | `13.96%` (`604/4328`) | `8.63e-23` | `0.3297` `[0.2026, 0.5365]` (`153`r, `p=3.07e-06`) |
| `Bot_First_Pooled_vs_No_Tier1_Bot` | `any_cr` | `7.4%` (`95/1284`) | `17.24%` (`746/4328`) | `3.16e-20` | `0.6046` `[0.407, 0.898]` (`153`r, `p=1.25e-02`) |
| `Bot_First_Pooled_vs_No_Tier1_Bot` | `is_merged` | `82.32%` (`1057/1284`) | `74.17%` (`3210/4328`) | `9.38e-10` | `1.4711` `[1.1371, 1.9032]` (`153`r, `p=3.52e-03`) |
| `Human_First_vs_No_Tier1_Bot_Placebo` | `first_rev_cr` | `14.03%` (`55/392`) | `13.96%` (`604/4328`) | `9.39e-01` | `1.3098` `[0.7905, 2.1703]` (`100`r, `p=3.37e-01`) |
| `Human_First_vs_No_Tier1_Bot_Placebo` | `any_cr` | `19.64%` (`77/392`) | `17.24%` (`746/4328`) | `2.37e-01` | `1.87` `[1.2044, 2.9034]` (`100`r, `p=4.98e-03`) |
| `Human_First_vs_No_Tier1_Bot_Placebo` | `is_merged` | `77.3%` (`303/392`) | `74.17%` (`3210/4328`) | `1.84e-01` | `1.5011` `[1.0311, 2.1853]` (`100`r, `p=3.73e-02`) |

### Strictly Pre-Treatment Multivariable Logistic Regressions (`first_rev_cr`)

| Model | `N` | `Bot_First_ZeroInline` `OR` `[95% CI]` ($p$) | `Bot_First_WithInline` `OR` `[95% CI]` ($p$) | `Human_First` `OR` `[95% CI]` ($p$) |
| :--- | :---: | :---: | :---: | :---: |
| Cohort C (`ref=Human_First`) | `1,676` | **`0.4054`** `[0.2454, 0.6698]` (`p=4.25e-04`) | **`0.4213`** `[0.2379, 0.7463]` (`p=3.05e-03`) | ref |
| Cohort C No-Summon (`ref=Human_First`) | `1,424` | **`0.474`** `[0.2691, 0.835]` (`p=9.76e-03`) | **`0.5609`** `[0.2936, 1.0718]` (`p=8.01e-02`) | ref |
| All `6,004` (`ref=No_Tier1_Bot`) | `6,004` | **`0.4843`** `[0.3315, 0.7075]` (`p=1.77e-04`) | **`0.4751`** `[0.3021, 0.7471]` (`p=1.27e-03`) | `1.1236` `[0.8038, 1.5707]` (`p=0.495`) |
| All No-Summon (`ref=No_Tier1_Bot`) | `5,179` | **`0.5139`** `[0.3453, 0.765]` (`p=1.04e-03`) | **`0.5584`** `[0.3451, 0.9036]` (`p=1.76e-02`) | `0.9579` `[0.6283, 1.4603]` (`p=0.842`) |

### Pre-Human Bot-Fix Commit Check (`pr_timeline.parquet`) & `ZeroInline x ZeroCommit` Core
- **Schema Note:** `pr_commits.parquet` omits commit timestamps (`['sha', 'pr_id', 'author', 'committer', 'message']`), so commit sequencing uses `pr_timeline.parquet` (`exact` matched review positions where `n_tl_rev == n_pr_reviews` [`N = 754`] and tight timestamped brackets otherwise).
- **`Zero_Commit_Between_Bot_And_Human` (`N = 742`):** `first_rev_cr = 4.72%` (`35/742`); **`Has_Commit_Between_Bot_And_Human` (`N = 542`):** `first_rev_cr = 4.61%` (`25/542`).
- **Purest Null-Information Core (`Bot_First_ZeroInline & Zero_Commit`, `N = 462`):** `first_rev_cr = 4.33%` (`20/462`), `merge_rate = 83.98%`; within-repo `OR_MH` vs `Human_First` = **`0.3203`** (`p = 0.0296`), vs `No_Tier1_Bot` = **`0.33`** (`p = 1.5810e-03`).

### Per-Bot Stratification (`N >= 15` in `Cohort C`)

| Bot Login | `N` | `BF` (`ZI`) | `BF` `first_rev_cr` | `BF` `merge` | `HF` (`N`, `f1_cr`) | Same-Repo `NoBot` (`N`, `f1_cr`) | `OR_MH` (`BF` vs `NoBot` `f1_cr`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `copilot-pull-request-reviewer[bot]` | `544` | `387` (`200`) | `4.39%` | `82.17%` | `157`, `14.65%` | `1173`, `12.53%` | `0.1682` (`p=0.000`, `94`r) |
| `coderabbitai[bot]` | `497` | `445` (`261`) | `4.94%` | `85.62%` | `52`, `13.46%` | `491`, `3.46%` | `0.9489` (`p=0.955`, `20`r) |
| `qodo-merge-for-open-source[bot]` | `148` | `94` (`88`) | `0.0%` | `93.62%` | `54`, `1.85%` | `88`, `0.0%` | N/A |
| `cursor[bot]` | `88` | `62` (`52`) | `1.61%` | `80.65%` | `26`, `11.54%` | `269`, `1.49%` | `0.581` (`p=0.621`, `22`r) |
| `sonarqubecloud[bot]` | `78` | `34` (`33`) | `5.88%` | `85.29%` | `44`, `20.45%` | `11`, `27.27%` | N/A |
| `greptile-apps[bot]` | `71` | `69` (`35`) | `11.59%` | `88.41%` | `2`, `50.0%` | `35`, `20.0%` | `0.6141` (`p=0.551`, `4`r) |
| `github-advanced-security[bot]` | `47` | `29` (`4`) | `6.9%` | `51.72%` | `18`, `22.22%` | `209`, `9.09%` | `0.7357` (`p=0.710`, `18`r) |
| `delve-auditor[bot]` | `34` | `29` (`29`) | `3.45%` | `79.31%` | `5`, `20.0%` | `85`, `4.71%` | `0.7976` (`p=0.844`, `3`r) |
| `claude[bot]` | `28` | `10` (`7`) | `10.0%` | `60.0%` | `18`, `16.67%` | `136`, `0.0%` | N/A |
| `gemini-code-assist[bot]` | `26` | `25` (`4`) | `12.0%` | `72.0%` | `1`, `100.0%` | `1`, `0.0%` | N/A |
| `cubic-dev-ai[bot]` | `24` | `22` (`16`) | `0.0%` | `77.27%` | `2`, `0.0%` | `71`, `5.63%` | N/A |
| `ellipsis-dev[bot]` | `17` | `16` (`7`) | `0.0%` | `62.5%` | `1`, `0.0%` | `16`, `0.0%` | N/A |

---

## 2. Test B — Same-Repo Merge Selection Audit, SZZ Parity & Simpson-Proof Yield

- **Same-Repo `153` Shared Repos (`Bot_First` vs `No_Tier1_Bot`):** `is_merged` `OR_MH = 1.4711` (`p = 3.522e-03`); `first_rev_cr` `OR_MH = 0.3297` (`p = 3.075e-06`).

### Merge Selection & PR-Lifetime Survival Audit (`#10` Vulnerability 2)
- **Selection Diagnosis:** Both Bot_First (OR_MH=1.47) and Human_First (OR_MH=1.50, surviving >=60m OR_MH=1.60, p=0.0195) merge more often than No_Tier1_Bot in shared repos, proving bot-eligibility/readiness selection confounds Bot_First vs No_Tier1_Bot merge comparisons. Within Cohort C (100% bot-reviewed), ZeroInline merges more than WithInline (OR_MH=1.59, p=0.0486; logit OR=1.71, p=0.00112), while ZeroInline vs Human_First is null within shared repos (OR_MH=1.08, p=0.915) despite Cohort-C logit OR=1.62.
- **Cohort-C-Only (`N = 1,676`, 100% Bot-Reviewed) `is_merged` Logit (`ref=Human_First`):** `Bot_First_ZeroInline` **`OR = 1.6228`** (`p = 6.72e-03`), `Bot_First_WithInline` **`OR = 0.9684`** (`p = 0.866`); `Bot_First`-only (`ZeroInline` vs `WithInline`, `N = 1,284`): **`OR = 1.708`** (`p = 1.12e-03`).

| Survival Threshold | `BF vs NoBot` `OR_MH` ($p$) | `ZeroInline vs NoBot` `OR_MH` ($p$) | `Human_First vs NoBot` `OR_MH` ($p$) | `ZeroInline vs HF` `OR_MH` ($p$) | `ZeroInline vs WithInline` `OR_MH` ($p$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `surviving_ge_0m` | `1.4711` (`p=3.52e-03`) | `1.8173` (`p=4.12e-04`) | `1.5011` (`p=3.73e-02`) | `1.0752` (`p=9.15e-01`) | `1.5855` (`p=4.86e-02`) |
| `surviving_ge_5m` | `1.4684` (`p=3.90e-03`) | `1.8075` (`p=5.17e-04`) | `1.4953` (`p=4.16e-02`) | `1.0967` (`p=8.66e-01`) | `1.5861` (`p=4.85e-02`) |
| `surviving_ge_15m` | `1.4784` (`p=3.54e-03`) | `1.8161` (`p=5.77e-04`) | `1.5302` (`p=3.29e-02`) | `1.0991` (`p=8.60e-01`) | `1.5743` (`p=5.72e-02`) |
| `surviving_ge_60m` | `1.4692` (`p=5.54e-03`) | `1.8126` (`p=9.36e-04`) | `1.6034` (`p=1.95e-02`) | `1.1071` (`p=8.51e-01`) | `1.4845` (`p=1.14e-01`) |

### Primary Simpson-Proof PR-Level Outcome: `Y_escaped_bug_30d` (`N = 2,057` Calendar-Eligible PRs Across `252` Cloned Repos)
- **Definition:** Binary PR-level indicator `Y_escaped_bug_30d = 1` iff `(is_merged == 1 AND szz_bugfix_30d == 1)` among cloned-repo PRs with `open_dt <= repo_max_dt - 30d` that are either unmerged (`Y=0`) or linked uncensored-30d merges.

| Arm | Eligible `N` | `Y_escaped_all` (`k/n`, `%` `[95% CI]`) | Calibrated Strict / `+-5L` (per 100) | `Y_escaped_cold` (`k/n`, `%` `[95% CI]`) |
| :--- | :---: | :---: | :---: | :---: |
| `1a_Bot_First_ZeroInline` | `267` | `90/267` (**33.71%** `[28.3, 39.57]`) | `7.38` / `16.35` | `34/267` (**12.73%** `[9.26, 17.27]`) |
| `1b_Bot_First_WithInline` | `235` | `90/235` (**38.3%** `[32.32, 44.65]`) | `8.38` / `18.57` | `35/235` (**14.89%** `[10.91, 20.01]`) |
| `1_Bot_First_Pooled` | `502` | `180/502` (**35.86%** `[31.78, 40.14]`) | `7.85` / `17.39` | `69/502` (**13.75%** `[11.01, 17.03]`) |
| `2_Human_First` | `111` | `37/111` (**33.33%** `[25.25, 42.53]`) | `7.3` / `16.16` | `17/111` (**15.32%** `[9.79, 23.16]`) |
| `3_No_Tier1_Bot` | `1444` | `453/1444` (**31.37%** `[29.03, 33.81]`) | `6.87` / `15.21` | `200/1444` (**13.85%** `[12.16, 15.73]`) |

| Contrast (`Y_escaped_30d`) | Outcome | Treat `%` | Ctrl `%` | Within-Repo `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` (Repos, CMH $p$) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `Bot_First_vs_No_Tier1_Bot` | `y_escaped_bug_30d` | `39.15%` (`83/212`) | `25.84%` (`176/681`) | `1.3846` `[0.9238, 2.0753]` | `+6.03 pp` `[-0.67, +12.74]` (`47`r, `p=0.1408`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `y_escaped_bug_30d` | `39.73%` (`58/146`) | `25.32%` (`160/632`) | `1.4199` `[0.9048, 2.2282]` | `+6.94 pp` `[-1.19, +15.07]` (`35`r, `p=0.1541`) |
| `Bot_First_ZeroInline_vs_Human_First` | `y_escaped_bug_30d` | `41.61%` (`57/137`) | `31.82%` (`21/66`) | `1.2523` `[0.5481, 2.8614]` | `+3.89 pp` `[-6.70, +14.47]` (`23`r, `p=0.7457`) |
| `Bot_First_ZeroInline_vs_WithInline` | `y_escaped_bug_30d` | `30.77%` (`56/182`) | `37.25%` (`76/204`) | `0.5889` `[0.3518, 0.9857]` | `-10.24 pp` `[-19.15, -1.34]` (`39`r, `p=0.0573`) |
| `Human_First_vs_No_Tier1_Bot` | `y_escaped_bug_30d` | `29.21%` (`26/89`) | `30.79%` (`198/643`) | `0.7017` `[0.372, 1.3237]` | `-6.48 pp` `[-14.42, +1.46]` (`30`r, `p=0.3388`) |
| `Bot_First_vs_No_Tier1_Bot` | `y_escaped_cold_bug_30d` | `12.74%` (`27/212`) | `12.19%` (`83/681`) | `1.1324` `[0.6719, 1.9085]` | `+1.37 pp` `[-3.74, +6.48]` (`47`r, `p=0.7332`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `y_escaped_cold_bug_30d` | `13.01%` (`19/146`) | `11.39%` (`72/632`) | `1.1841` `[0.6411, 2.1869]` | `+1.77 pp` `[-4.08, +7.61]` (`35`r, `p=0.6987`) |
| `Bot_First_ZeroInline_vs_Human_First` | `y_escaped_cold_bug_30d` | `15.33%` (`21/137`) | `13.64%` (`9/66`) | `1.3614` `[0.4846, 3.8245]` | `+3.57 pp` `[-3.51, +10.65]` (`23`r, `p=0.7303`) |
| `Bot_First_ZeroInline_vs_WithInline` | `y_escaped_cold_bug_30d` | `14.29%` (`26/182`) | `14.22%` (`29/204`) | `0.8477` `[0.4625, 1.5537]` | `-2.27 pp` `[-9.92, +5.38]` (`39`r, `p=0.6893`) |
| `Human_First_vs_No_Tier1_Bot` | `y_escaped_cold_bug_30d` | `12.36%` (`11/89`) | `13.22%` (`85/643`) | `0.6019` `[0.2632, 1.3766]` | `-5.90 pp` `[-11.60, -0.20]` (`30`r, `p=0.3032`) |

- **Simpson-Proof Logit `y_escaped_bug_30d` (`N = 2057`, `ref=No_Tier1_Bot`):** `ZeroInline` `OR = 0.9878` (`p = 0.937`), `WithInline` `OR = 1.2916` (`p = 0.143`), `Human_First` `OR = 0.9479` (`p = 0.815`).
- **Simpson-Proof Logit `y_escaped_cold_bug_30d` (`N = 2057`, `ref=No_Tier1_Bot`):** `ZeroInline` `OR = 0.8614` (`p = 0.472`), `WithInline` `OR = 1.0129` (`p = 0.955`).

### Bare-Git 30d SZZ by Arrival Arm (`uncensored_30d == 1` Merged PRs)

| Arm | `u30 N` | 30d SZZ (`k/n`, `%` `[95% CI]`) | Cold-File `u30 N` | Cold-File 30d SZZ (`k/n`, `%` `[95% CI]`) |
| :--- | :---: | :---: | :---: | :---: |
| `1_Bot_First_Pooled` | `428` | `180/428` (**42.06%** `[37.47, 46.78]`) | `266` | `69/266` (**25.94%** `[21.04, 31.52]`) |
| `1a_Bot_First_ZeroInline` | `222` | `90/222` (**40.54%** `[34.3, 47.11]`) | `141` | `34/141` (**24.11%** `[17.8, 31.8]`) |
| `1b_Bot_First_WithInline` | `206` | `90/206` (**43.69%** `[37.09, 50.52]`) | `125` | `35/125` (**28.0%** `[20.88, 36.44]`) |
| `2_Human_First` | `86` | `37/86` (**43.02%** `[33.08, 53.56]`) | `62` | `17/62` (**27.42%** `[17.88, 39.59]`) |
| `3_No_Tier1_Bot` | `1180` | `453/1180` (**38.39%** `[35.66, 41.2]`) | `779` | `200/779` (**25.67%** `[22.73, 28.86]`) |

### Descriptive Product Projections: `merge_rate * szz_30d_rate` per 100 Submitted PRs (Simpson-Sensitive)
> **Caveat:** Multiplying pooled merge_rate * pooled szz_30d_rate across heterogeneous repositories is sensitive to repo-weight Simpson's paradox (e.g., the 38-repo crude product +14.01 overstates within-repo Mantel-Haenszel RD_MH=+6.03 pp). Treat these product tables as descriptive projections and rely on `simpson_proof_pr_level_y_escaped_30d` for causal inference.

| Frame & Arm | Merge % | SZZ-30d % | Uncalibrated Yield / 100 `[95% CI]` | Strict `git blame` (`21.89%`) / 100 | Strict+`+-5L` (`48.50%`) / 100 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Descriptive Full All-Files · `1a_Bot_First_ZeroInline` | `84.58%` | `40.54%` | **`34.29`** `[29.15, 40.32]` | `7.5` `[5.61, 10.05]` | `16.63` `[13.49, 20.5]` |
| Descriptive Full All-Files · `1_Bot_First_Pooled` | `82.32%` | `42.06%` | **`34.62`** `[30.89, 38.8]` | `7.58` `[5.8, 9.91]` | `16.79` `[14.1, 20.0]` |
| Descriptive Full All-Files · `2_Human_First` | `77.3%` | `43.02%` | **`33.26`** `[25.92, 42.66]` | `7.28` `[5.14, 10.31]` | `16.13` `[12.16, 21.38]` |
| Descriptive Full All-Files · `3_No_Tier1_Bot` | `74.17%` | `38.39%` | **`28.47`** `[26.43, 30.67]` | `6.23` `[4.84, 8.03]` | `13.81` `[11.86, 16.07]` |
| Descriptive Full Cold-Files · `1a_Bot_First_ZeroInline` | `84.58%` | `24.11%` | **`20.39`** `[15.19, 27.37]` | `4.46` `[3.05, 6.54]` | `9.89` `[7.16, 13.66]` |
| Descriptive Full Cold-Files · `1_Bot_First_Pooled` | `82.32%` | `25.94%` | **`21.35`** `[17.4, 26.2]` | `4.67` `[3.4, 6.42]` | `10.36` `[8.12, 13.21]` |
| Descriptive Full Cold-Files · `2_Human_First` | `77.3%` | `27.42%` | **`21.19`** `[14.09, 31.89]` | `4.64` `[2.88, 7.46]` | `10.28` `[6.69, 15.79]` |
| Descriptive Full Cold-Files · `3_No_Tier1_Bot` | `74.17%` | `25.67%` | **`19.04`** `[16.88, 21.49]` | `4.17` `[3.18, 5.47]` | `9.23` `[7.72, 11.05]` |
| Descriptive Shared-38r All · `1a_Bot_First_ZeroInline` | `83.69%` | `49.57%` | **`41.48`** `[34.02, 50.57]` | `9.08` `[6.64, 12.42]` | `20.12` `[15.85, 25.53]` |
| Descriptive Shared-38r All · `1_Bot_First_Pooled` | `81.77%` | `50.31%` | **`41.14`** `[34.82, 48.6]` | `9.01` `[6.71, 12.09]` | `19.95` `[16.13, 24.68]` |
| Descriptive Shared-38r All · `2_Human_First` | `82.35%` | `33.93%` | **`27.94`** `[19.08, 40.93]` | `6.12` `[3.89, 9.61]` | `13.55` `[9.05, 20.3]` |
| Descriptive Shared-38r All · `3_No_Tier1_Bot` | `80.63%` | `33.65%` | **`27.13`** `[23.93, 30.77]` | `5.94` `[4.52, 7.81]` | `13.16` `[10.96, 15.8]` |
| Descriptive Shared-27r Cold · `1a_Bot_First_ZeroInline` | `82.93%` | `29.03%` | **`24.08`** `[16.18, 35.82]` | `5.27` `[3.31, 8.39]` | `11.68` `[7.68, 17.75]` |
| Descriptive Shared-27r Cold · `1_Bot_First_Pooled` | `80.34%` | `29.41%` | **`23.63`** `[16.86, 33.11]` | `5.17` `[3.41, 7.84]` | `11.46` `[7.98, 16.46]` |
| Descriptive Shared-27r Cold · `2_Human_First` | `81.25%` | `16.22%` | **`13.18`** `[6.27, 27.67]` | `2.88` `[1.32, 6.29]` | `6.39` `[3.01, 13.58]` |
| Descriptive Shared-27r Cold · `3_No_Tier1_Bot` | `80.03%` | `21.33%` | **`17.07`** `[13.95, 20.88]` | `3.74` `[2.73, 5.12]` | `8.28` `[6.51, 10.54]` |

---

## 3. Benjamini-Hochberg FDR Adjusted Primary Hypotheses

| Hypothesis Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |
| :--- | :---: | :---: | :---: |
| `A1_ZeroInline_vs_HumanFirst_first_rev_cr_CMH` | `6.259e-03` | `1.146e-02` | `True` |
| `A2_ZeroInline_vs_NoBot_first_rev_cr_CMH` | `7.843e-04` | `3.137e-03` | `True` |
| `A3_WithInline_vs_HumanFirst_first_rev_cr_CMH` | `2.142e-02` | `3.115e-02` | `True` |
| `A4_Placebo_HumanFirst_vs_NoBot_first_rev_cr_CMH` | `3.373e-01` | `3.598e-01` | `False` |
| `A5_Logit_CohortC_ZeroInline_first_rev_cr` | `4.248e-04` | `2.266e-03` | `True` |
| `A6_Logit_6004_ZeroInline_first_rev_cr` | `1.773e-04` | `2.266e-03` | `True` |
| `A7_Logit_NoSummon_6004_ZeroInline_first_rev_cr` | `1.038e-03` | `3.321e-03` | `True` |
| `A8_ZeroInline_ZeroCommit_vs_NoBot_first_rev_cr_CMH` | `1.581e-03` | `4.216e-03` | `True` |
| `B1_SameRepo_BF_vs_NoBot_is_merged_CMH` | `3.522e-03` | `8.051e-03` | `True` |
| `B2_SameRepo_ZI_vs_NoBot_is_merged_CMH` | `4.121e-04` | `2.266e-03` | `True` |
| `B3_CohortC_Logit_ZeroInline_vs_HF_is_merged` | `6.719e-03` | `1.146e-02` | `True` |
| `B4_SameRepo_ZI_vs_WI_is_merged_CMH` | `4.860e-02` | `6.480e-02` | `False` |
| `B5_SimpsonProof_Y_escaped_All_BF_vs_NoBot_CMH` | `1.408e-01` | `1.733e-01` | `False` |
| `B6_SimpsonProof_Y_escaped_All_ZI_vs_NoBot_CMH` | `1.541e-01` | `1.761e-01` | `False` |
| `B7_SimpsonProof_Y_escaped_Cold_BF_vs_NoBot_CMH` | `7.332e-01` | `7.332e-01` | `False` |
| `B8_Descriptive_Yield100_Full_All_BF_vs_NoBot` | `7.164e-03` | `1.146e-02` | `True` |
