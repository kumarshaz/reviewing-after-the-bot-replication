---
title: "Track 1 (Reviewing After the Bot) Phase-1 IEEE TSE Causal, SAST, Line-Level SZZ & Jev Hardening Report"
intent: "Documents the four IEEE TSE empirical hardenings closing Reviewer #2 vulnerabilities: NQ-05 Bot-First causal identification, RV-06 SAST bare-git SZZ reconciliation, multivariable SZZ regressions with deterministic line-level git blame validation, and TypeSafe Jev sub-regime + refreshed 30d SZZ audit."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-24"
---

# Track 1 (Reviewing After the Bot) — Phase-1 IEEE TSE Empirical & Causal Hardening Report

**Generated UTC:** `2026-11-24T18:35:38.433483+00:00`  
**Script:** `src/pipelines/p18_track1_tse_hardening.py` (Zero Synthetic Data · Zero GitHub/LLM API Keys · 100% Observable Telemetry)

---

## 1. Module 1 — Causal Identification of the Bot-First Anchoring Law (`NQ-05`, Full Curated `AIDev`)
- **Full Curated Human-Reviewed Corpus:** `N = 6,004` PRs (`Cohort C = 1,676` Bot+Human; `No-Bot = 4,328` with `any_cr = 17.24%`, `first_rev_cr = 13.96%`; **`85` shared repos** hosting both arrival orders).

| Stratum | Outcome | `Bot_First` (`k/n`, `%`) | `Human_First` (`k/n`, `%`) | Ratio (`HF/BF`) | Fisher $p$ | Within-Repo `OR_MH` `[95% CI]` (CMH $p$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `1_Full_Curated_CohortC_AllPRs` | `any_cr` | `95/1284` (**7.4%**) | `77/392` (**19.64%**) | **2.65x** | `6.37e-11` | `0.2767` `[0.1489, 0.514]` (`p=1.72e-05`, `85` repos) |
| `1_Full_Curated_CohortC_AllPRs` | `first_rev_cr` | `60/1284` (**4.67%**) | `55/392` (**14.03%**) | **3.0x** | `3.56e-09` | `0.2385` `[0.1111, 0.5119]` (`p=2.88e-04`, `85` repos) |
| `2_Full_Curated_CohortC_MergedOnly` | `any_cr` | `51/1057` (**4.82%**) | `46/303` (**15.18%**) | **3.15x** | `1.51e-08` | `0.1558` `[0.0684, 0.3548]` (`p=4.98e-06`, `66` repos) |
| `2_Full_Curated_CohortC_MergedOnly` | `first_rev_cr` | `36/1057` (**3.41%**) | `34/303` (**11.22%**) | **3.29x** | `8.46e-07` | `0.2503` `[0.1, 0.6264]` (`p=5.03e-03`, `66` repos) |
| `3_Full_Curated_CohortC_UnmergedOnly` | `any_cr` | `44/227` (**19.38%**) | `31/89` (**34.83%**) | **1.8x** | `5.09e-03` | `0.2828` `[0.0736, 1.0864]` (`p=1.49e-01`, `24` repos) |
| `3_Full_Curated_CohortC_UnmergedOnly` | `first_rev_cr` | `24/227` (**10.57%**) | `21/89` (**23.6%**) | **2.23x** | `4.15e-03` | `0.1694` `[0.0279, 1.0282]` (`p=2.08e-01`, `24` repos) |
| `4_Shared_85_Repos_AllPRs` | `any_cr` | `41/596` (**6.88%**) | `49/301` (**16.28%**) | **2.37x** | `1.83e-05` | `0.2767` `[0.1489, 0.514]` (`p=1.72e-05`, `85` repos) |
| `4_Shared_85_Repos_AllPRs` | `first_rev_cr` | `24/596` (**4.03%**) | `35/301` (**11.63%**) | **2.89x** | `4.32e-05` | `0.2385` `[0.1111, 0.5119]` (`p=2.88e-04`, `85` repos) |
| `5_No_Manual_Summon_AllPRs` | `any_cr` | `81/1124` (**7.21%**) | `45/300` (**15.0%**) | **2.08x** | `8.00e-05` | `0.2613` `[0.117, 0.5835]` (`p=1.27e-03`, `69` repos) |
| `5_No_Manual_Summon_AllPRs` | `first_rev_cr` | `54/1124` (**4.8%**) | `31/300` (**10.33%**) | **2.15x** | `8.34e-04` | `0.3955` `[0.1516, 1.0319]` (`p=1.12e-01`, `69` repos) |
| `6_No_Manual_Summon_SharedRepos` | `any_cr` | `31/506` (**6.13%**) | `32/244` (**13.11%**) | **2.14x** | `1.84e-03` | `0.2613` `[0.117, 0.5835]` (`p=1.27e-03`, `69` repos) |
| `6_No_Manual_Summon_SharedRepos` | `first_rev_cr` | `20/506` (**3.95%**) | `20/244` (**8.2%**) | **2.07x** | `2.29e-02` | `0.3955` `[0.1516, 1.0319]` (`p=1.12e-01`, `69` repos) |
| `7_Fast_Human_LE_15m_BothArms` | `any_cr` | `8/176` (**4.55%**) | `16/95` (**16.84%**) | **3.71x** | `1.25e-03` | `0.1905` `[0.0187, 1.9445]` (`p=3.65e-01`, `9` repos) |
| `7_Fast_Human_LE_15m_BothArms` | `first_rev_cr` | `5/176` (**2.84%**) | `7/95` (**7.37%**) | **2.59x** | `1.19e-01` | N/A |
| `8_Auto_Bot_LE_5m_AllPRs` | `any_cr` | `53/789` (**6.72%**) | `3/21` (**14.29%**) | **2.13x** | `1.72e-01` | `0.1955` `[0.0399, 0.9588]` (`p=1.09e-01`, `10` repos) |
| `8_Auto_Bot_LE_5m_AllPRs` | `first_rev_cr` | `37/789` (**4.69%**) | `0/21` (**0.0%**) | **0.0x** | `6.18e-01` | N/A |
| `9_Late_Bot_GT_10m_AllPRs` | `any_cr` | `38/452` (**8.41%**) | `74/356` (**20.79%**) | **2.47x** | `6.10e-07` | `0.4049` `[0.1964, 0.8344]` (`p=1.92e-02`, `67` repos) |
| `9_Late_Bot_GT_10m_AllPRs` | `first_rev_cr` | `21/452` (**4.65%**) | `55/356` (**15.45%**) | **3.33x** | `1.95e-07` | `0.2911` `[0.1177, 0.7198]` (`p=1.02e-02`, `67` repos) |

### Pre-Treatment Causal Logistic Regression (`first_rev_cr`, Strictly Pre-Treatment Covariates: Repo Baseline, PR Body Chars, Issue Oracle, Latency & Agent)
- **All Cohort C (`N = 1676`):** `is_bot_first` **`OR = 0.408`** (`95% CI [0.2599, 0.6406]`, $z = -3.895$, **$p = 9.800e-05$**).
- **Excluding Manual `@bot` Summons (`N = 1424`):** `is_bot_first` **`OR = 0.4984`** (`95% CI [0.2954, 0.8409]`, $z = -2.609$, **$p = 9.074e-03$**).

---

## 2. Module 2 — Powered Bare-Git SZZ Reconciliation for `RV-06` (`1_Deterministic_SAST_Brain`)
- **Cloned & Linked SAST Repositories:** `58 / 72` (`141` linked SAST PRs).

| Cohort | Uncensored 30d `N` | 14d SZZ (%) | 30d SZZ (%) `[95% CI]` | Cold-File 30d SZZ (`n`, `%`) | Mean Files | Mean Pre-30d Hotspots |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `SAST_All_Expanded` | `139` | `42.45%` | **`51.08%`** `[42.85, 59.25]` | `27/73` (**36.99%**) | `9.8` | `1.63` |
| `SAST_Pure_No_RAG` | `96` | `42.71%` | **`53.12%`** `[43.22, 62.79]` | `20/52` (**38.46%**) | `9.21` | `1.18` |
| `SAST_Plus_RAG` | `43` | `41.86%` | **`46.51%`** `[32.51, 61.08]` | `7/21` (**33.33%**) | `11.12` | `2.65` |
| `SameRepo_NonSAST_Control` | `510` | `23.33%` | **`31.76%`** `[27.87, 35.93]` | `70/371` (**18.87%**) | `4.76` | `0.88` |
| `Baseline_AIDev_ProseBot_Human` | `500` | `30.8%` | **`41.2%`** `[36.97, 45.57]` | `81/320` (**25.31%**) | `5.98` | `1.12` |
| `Baseline_AIDev_HumanOnly` | `1180` | `29.66%` | **`38.39%`** `[35.66, 41.2]` | `200/779` (**25.67%**) | `6.27` | `1.04` |
- **Within-SAST-Repo Matched Control (SAST vs. Non-SAST PRs inside identical repos):** All `OR_MH = 2.2769` (`p = 0.0727`, `28` repos); Cold-File `OR_MH = 4.4269` (`p = 0.0265`, `18` repos).

---

## 3. Module 3 — Multivariable SZZ Regressions & Line-Level `git blame` SZZ Precision Audit
- **Regression Sample:** `N = 5,916` uncensored-30d PRs (reference arm: `Agent+HumanOnly`).

| Model | `Agent+SilentOrSelfMerge` Ratio `[95% CI]` ($p$) | `Agent+ProseBot+Human` Ratio `[95% CI]` ($p$) | `Human_Baseline` Ratio `[95% CI]` ($p$) |
| :--- | :---: | :---: | :---: |
| Logistic `szz_bugfix_30d` (All) | **`0.991`** `[0.8144, 1.2059]` (`p=9.28e-01`) | `1.018` `[0.7875, 1.3158]` (`p=0.892`) | `0.9427` `[0.787, 1.1293]` (`p=0.522`) |
| Logistic `szz_bugfix_30d` (Cold Files) | **`0.9088`** `[0.7104, 1.1626]` (`p=4.47e-01`) | `0.9146` `[0.6625, 1.2626]` (`p=0.588`) | `0.8265` `[0.6543, 1.0441]` (`p=0.110`) |
| Cox PH `days_to_first_szz_fix` (All) | **`1.0269`** `[0.9076, 1.162]` (`p=6.74e-01`) | `0.9964` `[0.8444, 1.1758]` (`p=0.966`) | `0.9611` `[0.8562, 1.0789]` (`p=0.501`) |
- **Within-Repo Mantel–Haenszel (`SilentOrSelfMerge` vs. `HumanOnly`):** All **`OR_MH = 0.7037`** (`[0.5375, 0.9212]`, $p = 1.07e-02`, `140` shared repos); Cold-File **`OR_MH = 0.6809`** (`[0.47, 0.9863]`, $p = 4.49e-02`, `106` repos).

### Deterministic Line-Level `git blame` SZZ Audit (`N = 233` Verifiable Stratified File-SZZ Hits)
- **Pooled File-to-Line Precision:** Strict `git blame` = **`21.89%`** | Strict + Proximity (`±5` lines) = **`48.5%`**.

| Arm | Verifiable `N` | Strict `git blame` (%) | Strict + Prox `±5L` (%) | File-Level 30d SZZ (%) | Implied Line-Level 30d SZZ (Strict / Strict+Prox) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Agent+SilentOrSelfMerge` | `58` | `13` (**22.41%**) | `31` (**53.45%**) | `47.84%` | **`10.72%` / `25.57%`** |
| `Agent+HumanOnly` | `59` | `15` (**25.42%**) | `29` (**49.15%**) | `38.39%` | **`9.76%` / `18.87%`** |
| `Agent+ProseBot+Human` | `58` | `14` (**24.14%**) | `25` (**43.1%**) | `41.2%` | **`9.94%` / `17.76%`** |
| `Human_Baseline` | `58` | `9` (**15.52%**) | `28` (**48.28%**) | `43.29%` | **`6.72%` / `20.9%`** |
- **Precision Parity (`Silent` vs. `HumanOnly`):** `p = 0.6421` (confirms no differential false-positive inflation inflating the Silent penalty).

---

## 4. Module 4 — `TypeSafe Jev` Sub-Regime Decomposition (`SM-05`) & Refreshed `2026-11-24` SZZ

| Jev UX Sub-Regime | Author Origin | Clean Merge (`k/n`, `%`) | Flagged Merge (`k/n`, `%`) | Shift (`pp`) | Fisher $p$ |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `jev_decision_model_linter` | `Coding_Agent` | `10/18` (55.56%) | `23/40` (57.5%) | **+1.94 pp** | `1.0000` |
| `jev_decision_model_linter` | `Human_Engineer` | `26/31` (83.87%) | `46/76` (60.53%) | **-23.34 pp** | `0.0233` |
| `jev_pr_risk_histogram` | `Coding_Agent` | `129/132` (97.73%) | `129/131` (98.47%) | **+0.75 pp** | `1.0000` |
| `jev_review_router` | `Human_Engineer` | `10/10` (100.0%) | `31/41` (75.61%) | **-24.39 pp** | `0.1782` |

### Refreshed `2026-11-24` Bare-Git Jev SZZ (`148` Repos, `410` Linked Jev PRs; Excluding `Overdrafter`)
| Horizon & Filter | `Jev_Flagged` (`k/n`, `%`) | `Jev_Clean` (`k/n`, `%`) | `No_Jev_Control` (`k/n`, `%`) | MH `Flagged vs Clean` (`OR`, $p$) | MH `Jev vs NoJev` (`OR`, $p$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `active_repo_horizon_14d_all` | `68/111` (61.26%) | `60/92` (65.22%) | `1132/2016` (56.15%) | `2.4734` (`p=0.109`, `5`r) | `1.3104` (`p=0.245`, `5`r) |
| `active_repo_horizon_14d_cold` | `14/45` (31.11%) | `46/68` (67.65%) | `269/874` (30.78%) | `1.1429` (`p=0.859`, `4`r) | `1.8347` (`p=0.048`, `5`r) |
| `active_repo_horizon_30d_all` | `0/1` (0.0%) | `1/1` (100.0%) | `1012/1493` (67.78%) | `None` (`p=0.317`, `1`r) | `0.3333` (`p=0.470`, `1`r) |
| `active_repo_horizon_30d_cold` | `0/0` (0.0%) | `0/0` (0.0%) | `301/678` (44.4%) | `None` (`p=1.000`, `0`r) | `None` (`p=1.000`, `0`r) |
| `snapshot_horizon_30d_all` | `7/104` (6.73%) | `45/77` (58.44%) | `1084/1642` (66.02%) | `1.1924` (`p=0.822`, `4`r) | `1.727` (`p=0.174`, `3`r) |
| `snapshot_horizon_30d_cold` | `4/98` (4.08%) | `43/75` (57.33%) | `314/754` (41.64%) | `1.4216` (`p=0.684`, `3`r) | `1.6514` (`p=0.252`, `2`r) |
