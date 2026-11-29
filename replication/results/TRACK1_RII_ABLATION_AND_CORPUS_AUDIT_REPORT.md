---
title: "Track 1 RII_r Ablation, Honest Corpus Utilization Audit, and TypeSafe Jev Power Verification"
intent: "Reports the deterministic ablation of RII_r against simpler baselines and 5-fold CV covariates, establishes an honest deduplicated Track 1 corpus inventory under study scope boundary, and quantifies post-hoc power and MDE across all TypeSafe Jev sub-regime cells."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-25"
---

# Track 1 — `RII_r` Baseline Ablation, Honest Corpus Inventory, & `TypeSafe Jev` Power Audit

**Generated UTC:** `2026-11-25T02:26:25.711561+00:00`  
**Script:** `src/pipelines/p18c_track1_rii_and_corpus_ablation.py` (Zero Data Fabrication · Zero RNG · Zero API Keys)  
**`RII_r` Verdict:** **`RETIRE_RII_USE_COVARIATES`**

---

## 1. Audit A — `RII_r` Baseline Ablation & Independent Bare-Git SZZ Validation
- **Active AIDev Repos (`>= 3` agent PRs):** `N = 1,138` (`394` with incidents > 0; `149` with defect incidents > 0).
- **Bare-Git 30d SZZ Overlap:** `N = 232` repos all-files; `N = 219` repos cold-files (`>= 3` SZZ PRs sensitivity: `N = 193`).
- **Recommendation (`RETIRE_RII_USE_COVARIATES`):** Current B6_rii_w050 (tot_inc rho=0.3845, def/pr rho=0.2908, szz30_all rho=0.2661, szz30_cold rho=0.2297) never significantly outperforms zero-weight B4_product_w0 (tot_inc rho=0.4124, MRR p=5.668e-04; B6 is significantly WORSE on total_incidents, Z=-3.447). On defects_per_pr, single-term B1_log_agent_prs alone (rho=0.3073, AUC=0.78) exceeds B6 (rho=0.2908, AUC=0.7611). On independent bare-git 30d SZZ, B6 adds zero significant lift over single-term B2_sqrt_mean_commits (rho=0.2412 all / 0.2016 cold; MRR p=0.618 / 0.579) while losing cold-file CV R^2 (0.0107 vs B2=0.0408 and B9=0.04). B9_additive_cv_model outperforms B6 on 5-fold CV Log-Loss (instability 0.564 vs 0.5738; defect 0.3104 vs 0.3318) and CV AUC (defect 0.7957 vs 0.7595), while standardized regressions show volume (log10 agent_prs) drives cumulative incidents whereas commit thrashing (mean_commits) drives per-PR bare-git SZZ.

| Model ID | `tot_inc` $\rho$ (MRR $p$ vs B6) | `inc/pr` $\rho$ (MRR $p$) | `def/pr` $\rho$ (MRR $p$) | `SZZ30 All` $\rho$ (`N=232`) | `SZZ30 Cold` $\rho$ (`N=219`) | `AUC(inc)` / `AUC(def)` | 5-Fold CV `R^2` (`SZZ Cold`) / `LogLoss(inc,def)` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `B1_log_agent_prs` | `+0.3840` (`p=9.81e-01`) | `+0.2604` (`p=1.09e-01`) | `+0.3073` (`p=5.21e-01`) | `+0.1317` (`p=6.40e-03`) | `+0.0967` (`p=9.62e-03`) | `0.7123` / `0.7800` | `-0.0053` / (`0.5823`, `0.3202`) |
| `B2_sqrt_mean_commits` | `+0.2147` (`p=0.00e+00`) | `+0.2071` (`p=9.91e-08`) | `+0.1123` (`p=0.00e+00`) | `+0.2412` (`p=6.18e-01`) | `+0.2016` (`p=5.79e-01`) | `0.6311` / `0.5963` | `0.0408` / (`0.6334`, `0.3862`) |
| `B3_non_codex_share` | `+0.1018` (`p=0.00e+00`) | `+0.1087` (`p=4.55e-14`) | `+0.0959` (`p=3.20e-14`) | `+0.1769` (`p=1.64e-01`) | `+0.1905` (`p=5.60e-01`) | `0.5635` / `0.5695` | `0.0378` / (`0.6402`, `0.3840`) |
| `B4_product_w0` | `+0.4124` (`p=5.67e-04`) | `+0.3154` (`p=1.06e-01`) | `+0.2973` (`p=4.43e-01`) | `+0.2540` (`p=5.44e-01`) | `+0.2074` (`p=2.81e-01`) | `0.7357` / `0.7700` | `0.0014` / (`0.5625`, `0.3235`) |
| `B5_rii_w025` | `+0.4004` (`p=2.64e-06`) | `+0.3111` (`p=8.23e-03`) | `+0.2966` (`p=1.02e-01`) | `+0.2629` (`p=7.05e-01`) | `+0.2213` (`p=3.50e-01`) | `0.7310` / `0.7676` | `0.0069` / (`0.5679`, `0.3276`) |
| `B6_rii_w050` | `+0.3845` (`p=1.00e+00`) | `+0.3019` (`p=1.00e+00`) | `+0.2908` (`p=1.00e+00`) | `+0.2661` (`p=1.00e+00`) | `+0.2297` (`p=1.00e+00`) | `0.7233` / `0.7611` | `0.0107` / (`0.5738`, `0.3318`) |
| `B7_rii_w100` | `+0.3564` (`p=5.61e-11`) | `+0.2838` (`p=4.27e-05`) | `+0.2777` (`p=3.19e-03`) | `+0.2637` (`p=8.31e-01`) | `+0.2334` (`p=7.57e-01`) | `0.7089` / `0.7477` | `0.0150` / (`0.5825`, `0.3381`) |
| `B8_rii_w200` | `+0.3245` (`p=3.25e-13`) | `+0.2623` (`p=2.95e-06`) | `+0.2596` (`p=2.32e-04`) | `+0.2576` (`p=7.03e-01`) | `+0.2308` (`p=9.63e-01`) | `0.6923` / `0.7297` | `0.0185` / (`0.5917`, `0.3446`) |
| `B9_additive_cv_model` | `+0.4030` (`p=3.32e-01`) | `+0.0838` (`p=1.06e-12`) | `+0.2017` (`p=3.61e-04`) | `+0.2159` (`p=1.46e-01`) | `+0.1690` (`p=3.17e-01`) | `0.7308` / `0.7957` | `0.0400` / (`0.5640`, `0.3104`) |
| `B10_mean_commits_x_non_codex` | `+0.1895` (`p=0.00e+00`) | `+0.1852` (`p=1.88e-11`) | `+0.1194` (`p=0.00e+00`) | `+0.2437` (`p=6.32e-01`) | `+0.2184` (`p=8.18e-01`) | `0.6187` / `0.6007` | `0.0555` / (`0.6347`, `0.3854`) |

### Standardized Covariate Decomposition (`[log10(1+agent_prs), log1p(mean_commits), non_codex_share]`)
| Outcome | `log10(1+agent_prs)` (Stat, $p$) | `log1p(mean_commits)` (Stat, $p$) | `non_codex_share` (Stat, $p$) |
| :--- | :---: | :---: | :---: |
| `ols_log1p_total_incidents_n1138` | $\beta=+0.3604$ ($t=16.553$, $p=2.74e-55$) | $\beta=+0.1253$ ($t=4.64$, $p=3.88e-06$) | $\beta=+0.0008$ ($t=0.031$, $p=9.76e-01$) |
| `logit_any_instability_n1138` | OR=2.3164 ($z=11.106$, $p=0.00e+00$) | OR=1.4539 ($z=4.473$, $p=7.70e-06$) | OR=1.1419 ($z=1.551$, $p=1.21e-01$) |
| `logit_any_defect_n1138` | OR=2.9293 ($z=11.742$, $p=0.00e+00$) | OR=1.0946 ($z=0.685$, $p=4.94e-01$) | OR=1.6014 ($z=3.464$, $p=5.32e-04$) |
| `ols_bare_git_szz30_all_n232` | $\beta=+0.0231$ ($t=1.119$, $p=2.64e-01$) | $\beta=+0.0663$ ($t=2.819$, $p=5.24e-03$) | $\beta=+0.0275$ ($t=1.174$, $p=2.42e-01$) |
| `ols_bare_git_szz30_cold_n219` | $\beta=-0.0116$ ($t=-0.522$, $p=6.02e-01$) | $\beta=+0.0506$ ($t=1.951$, $p=5.24e-02$) | $\beta=+0.0466$ ($t=1.8$, $p=7.33e-02$) |

---

## 2. Audit B1 — Honest Track 1 Corpus Utilization & Scope Inventory (Zero Headline Padding)
- **Old Mixed-Cohort Headline (Retired):** `379,177` coding-agent PRs / `596,498` artifacts.
- **Honest Deduplicated Track 1 Primary Corpora PRs:** **`47,348`** unique PRs (`-87.51%` vs. mixed headline) = `AIDev` `40,158` (`33,596` agent + `6,618` human - `56` AI/human `(repo, PR)` overlap across `2,807` repos) + `Jev` `6,055` (`0` overlap with `AIDev`) + `CodeReviewBench` `1,135` (`150` human Task-2 audits).
- **Exact Track 1 Bare-Git Clone & Analytical Sample Counts:** **`437` / `513`** bare-git clones linked in Track 1 (`76` clones on disk unused by Track 1), spanning `10,799` unique bare-git SZZ PRs (`10,401` unique PRs across `10,410` canonical rows). Module 1 curated reviews `N = 6,004`; Module 3 SZZ regressions `N = 5,916` + line-level `git blame` `N = 233`.

| Corpus / Component | Manifest? | Classification | Raw Scale | Track 1 Role & Boundary Note |
| :--- | :---: | :--- | :--- | :--- |
| `DS-01_aidev` | `Yes` | **`TRACK1_PRIMARY_CORE`** | 33,596 agent + 6,618 human PR rows (40,158 deduplicated across 2,807 repos) | Core of p18 M1 (N=6,004 human-reviewed), M2 (58 SAST repos), M3 (N=5,916 u30 SZZ), Mode I/II (22,624), 810-repo paired penalty (16,319), RII_r (N=1,138 active). |
| `DS-01_aidev::aidev_all_repo` | `No` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 116,211 repos (MSR 2026 932,791-PR census) | Checked once in p14 Ring-6 census verification; zero Track 1 statistical tests. |
| `DS-10_jev_pr_reviews` | `Yes` | **`TRACK1_PRIMARY_CORE`** | 6,055 mined PRs / 215 repos (553 reparsed Jev PRs; 410 linked non-Overdrafter Jev PRs) | Core of p12, p16, and p18 M4 TypeSafe Jev sub-regime case study & refreshed SZZ (excl. Overdrafter). |
| `DS-11_tier1_git_clones` | `Yes` | **`TRACK1_PRIMARY_CORE`** | 513 bare-git clones on disk (437 linked in Track 1; 76 unused/Track-2) | Ground-truth bare-git SZZ across 437 unique repos (10,799 union PRs = 10,401 unique canonical ledger PRs from 10,410 rows + 241 net-new SAST + 157 net-new Jev) + N=233 line-level git blame. |
| `DS-07_code_review_bench` | `Yes` | **`TRACK1_PRIMARY_CORE`** | 1,135 online bot PRs (15 tools), 150 Task-2 human audits (125 Task-1 & 136 offline unused) | p12 & p13 Prose-Bot Plausibility Trap proof (98.67% actionable-sounding vs 24.00% factually accurate; precision=0.597, recall=0.387). |
| `DS-04_coderabbit::yaml_configs` | `Yes` | **`TRACK1_SUPPORTING_CONTEXT`** | 345 .coderabbit.yaml configs (323 repos / 76,734 PRs in SM-06) | study scope boundary Track 1 Axis-2 tool-binding context (SM-06: semgrep/ast-grep cuts chill noise -33.9%). |
| `DS-04_coderabbit::pull_requests` | `Yes` | **`COMPANION_STUDY_EXCLUSIVE`** | Companion practitioner longitudinal corpus | Excluded from Track 1; cross-cited via Zenodo `10.5281/zenodo.24452362`. |
| `DS-02_agenticflict` | `Yes` | **`TRACK1_SUPPORTING_CONTEXT`** | 105,533 evaluated PRs (142,652 raw) | study scope boundary Macro Synthesis Economics context (RV-08 blast-radius beta=0.450, 28.06% conflicts). |
| `DS-06_agentic_prs` | `Yes` | **`TRACK1_SUPPORTING_CONTEXT`** | 334,039 PRs / 49,042 test evals | study scope boundary Macro Synthesis Economics context (RV-09 5.83 vs 40.42 file cliff; 44.36% test adaptedness). |
| `DS_EXTRA_codereviewer` | `No` | **`TRACK1_SUPPORTING_CONTEXT`** | 11,013 test reviews / 11,626 qual0 / 10,169 gen | study scope boundary Macro Synthesis Economics pre-LLM human review baseline (116.1 chars, 37.36% critique). |
| `DS_EXTRA_swe_prbench` | `No` | **`TRACK1_SUPPORTING_CONTEXT`** | 350 PRs / 100 eval tasks | p12b offline Arm-0 deductive gate slice + RVS=0.500 context (live Jev inference pending API credentials). |
| `DS_EXTRA_gitinject` | `No` | **`TRACK1_SUPPORTING_CONTEXT`** | 19 adversarial scenarios (11 malicious, 8 benign) | p12b offline Arm-0 static INV-02/INV-05 gate check (10/11 recall, 0/8 FPR); not a PR population. |
| `DS_09_gharchive_streams::hourly_2025_07_15` | `Yes` | **`TRACK1_SUPPORTING_CONTEXT`** | 164,140 events / 6,185 PRs | p05 macro background check for global bot-only approval skew (171 approve vs 5 reject = 34.2:1). |
| `EXCLUDED_MULTI_LANGUAGE_AST_BENCHMARK` | `No` | **`OUT_OF_SCOPE_EXCLUSIVE`** | 2,110 multi-language AST tasks (JS/TS/Py/Java) | Explicitly excluded from Track 1 under study scope boundary. |
| `EXCLUDED_UNUSED_RULE_BENCHMARK` | `No` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 100 open PRs (580 issues) + 8 repo rule JSONLs | Unused cataloged reference; zero Track 1 empirical tests read or evaluate it. |
| `DS_03_devgpt` | `Yes` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 1,690 PRs / 40,866 conversation turns | Only read in exploratory p05/p01/p02; cognitive-debt narrative closed under Rule 11 (BP-24). |
| `DS_EXTRA_codechat` | `No` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 351 dialogues (1,087 turns) | Only read in exploratory p05/p01/p02; zero Track 1 p12-p18 dependency. |
| `DS_05_codage` | `Yes` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 10,000 events / 1,309 repos (99.5% Sweep) | Only summarized in exploratory p05/p06; zero Track 1 p12-p18 causal/SZZ tests rely on it. |
| `DS_09_gharchive_streams::3day_and_3month` | `Yes` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 510,132 stream events (5,798 PR decisions across 10 snapshots) | Only verified in p01/p02/p05; zero Track 1 p12-p18 causal/SZZ tests rely on it. |
| `DS_EXTRA_swebench_verified` | `No` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 500 verified Python benchmark tasks | Only used in p02/p05 descriptive patch-to-test ratio; zero Track 1 p12-p18 dependency. |
| `DS_EXTRA_live_pr_sample` | `No` | **`CATALOGED_ONLY_UNUSED_IN_TRACK1`** | 30 live GitHub PRs | Small N=30 exploratory probe in p01/p02; zero Track 1 p12-p18 dependency. |

---

## 3. Audit B2 — `TypeSafe Jev` UX Sub-Regime Post-Hoc Power & 80% MDE (`p18` Module 4)
| Sub-Regime | Author Origin | Clean (`k/n`, `%`) | Flagged (`k/n`, `%`) | Shift (`pp`) | Fisher $p$ | Exact Fisher Power | Power for `-23.34 pp` | Exact Fisher 80%-MDE (Down / Up) | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `jev_decision_model_linter` | `Coding_Agent` | `10/18` (55.56%) | `23/40` (57.5%) | **+1.94** | `1.0000` | **4.31%** (asym `5.22%`) | **35.2%** | `-38.9 / 35.18 pp` | `UNDERPOWERED_EXPLORATORY` |
| `jev_decision_model_linter` | `Human_Engineer` | `26/31` (83.87%) | `46/76` (60.53%) | **-23.34** | `0.0233` | **63.95%** (asym `70.44%`) | **63.93%** | `-28.01 / 15.23 pp` | `MODERATELY_POWERED_SIGNIFICANT (60-79% exact Fisher)` |
| `jev_pr_risk_histogram` | `Coding_Agent` | `129/132` (97.73%) | `129/131` (98.47%) | **+0.75** | `1.0000` | **1.72%** (asym `7.3%`) | **100.0%** | `-8.31 / None pp` | `POWERED_NULL_AGAINST_DETERRENCE_BENCHMARK` |
| `jev_review_router` | `Human_Engineer` | `10/10` (100.0%) | `31/41` (75.61%) | **-24.39** | `0.1782` | **18.0%** (asym `81.92%`) | **14.03%** | `-36.86 / None pp` | `UNDERPOWERED_EXPLORATORY` |

### Single-Arm Jev Cells (`contrast_feasible = False`, Zero Internal Contrast)
| Sub-Regime | Author Origin | Arm | `k/n` (`%`, Wilson 95% CI) | Repos | Verdict |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `jev_loop_review_gate` | `Human_Engineer` | `Jev_Flagged` | `0/1` (0.0%, `[0.0, 79.35]`) | `1` | `UNPOWERED_SINGLE_ARM_NO_CONTRAST` |
| `jev_pr_risk_histogram` | `Human_Engineer` | `Jev_Flagged` | `18/22` (81.82%, `[61.48, 92.69]`) | `4` | `UNPOWERED_SINGLE_ARM_NO_CONTRAST` |
| `jev_taste_policy_gate` | `Coding_Agent` | `Jev_Clean` | `4/18` (22.22%, `[9.0, 45.21]`) | `1` | `UNPOWERED_SINGLE_ARM_NO_CONTRAST` |
| `jev_way_of_working_advisor` | `Human_Engineer` | `Jev_Flagged` | `0/1` (0.0%, `[0.0, 79.35]`) | `1` | `UNPOWERED_SINGLE_ARM_NO_CONTRAST` |

### Refreshed `2026-11-24` Bare-Git Jev SZZ Window Power (`Jev_Flagged` vs `Jev_Clean`)
| Horizon | `Jev_Flagged` (`k/n`, `%`) | `Jev_Clean` (`k/n`, `%`) | Within-Repo `OR_MH` ($p$) | Exact Fisher Power | Asymptotic `MDE_80` (Down / Up) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `active_repo_horizon_14d_all` | `68/111` (61.26%) | `60/92` (65.22%) | `2.4734` (`p=0.109`, `5`r) | `7.56%` | `-19.5 / 17.16 pp` |
| `active_repo_horizon_14d_cold` | `14/45` (31.11%) | `46/68` (67.65%) | `1.1429` (`p=0.859`, `4`r) | `96.25%` | `-26.48 / 21.49 pp` |
| `active_repo_horizon_30d_all` | `0/1` (0.0%) | `1/1` (100.0%) | `None` (`p=0.317`, `1`r) | `0.0%` | `None / None pp` |
| `active_repo_horizon_30d_cold` | `0/0` (0.0%) | `0/0` (0.0%) | `None` (`p=1.000`, `0`r) | `0.0%` | `None / None pp` |
| `snapshot_horizon_30d_all` | `7/104` (6.73%) | `45/77` (58.44%) | `1.1924` (`p=0.822`, `4`r) | `100.0%` | `-20.89 / 19.41 pp` |
| `snapshot_horizon_30d_cold` | `4/98` (4.08%) | `43/75` (57.33%) | `1.4216` (`p=0.684`, `3`r) | `100.0%` | `-21.28 / 19.94 pp` |
