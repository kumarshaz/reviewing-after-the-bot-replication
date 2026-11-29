---
title: "Track 1 Pipeline 19A Full-Census Bare-Git SZZ & Causal Escape Verification (1,171 Repos)"
intent: "Reports the isolated bare-git census cloning of all missing reviewed AIDev repositories (1,171 target), full-census revert-safe 14d/30d SZZ extraction, Simpson-proof Y_escaped_bug_30d causal escape tests, and full-census Double Simpson's Paradox replication with BH-FDR."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-28"
---

# Track 1 — Full-Census 1,171-Repo Bare-Git SZZ & Causal Escape Report (`p19a`)

**Generated UTC:** `2026-11-28T23:54:47.053883+00:00`  
**Script:** `src/pipelines/p19a_track1_1171_reviewed_census_szz.py` (Zero Fabrication · Zero API Keys · Strict Read-Only `scratch/git_clones/`)

---

## 1. Step 1 — Isolated Bare-Git Census Cloning (`1,171` Target Reviewed `AIDev` Repos)
- **Target Reviewed Repos:** `1,171` (`214` shared multi-arm contrast repos, of which `129` were uncached).
- **Already Cached (Read-Only `scratch/git_clones/`):** `297` (shared contrast cached: `85`).
- **Newly Cloned (`scratch/git_clones_track1_expansion/`):** `486` (plus `283` already present in expansion dir).
- **Total Accessible Bare Clones:** **`1,066 / 1,171` (91.03%)**; shared contrast repos accessible: **`198 / 214` (92.52%)**.
- **Inaccessible / Deleted / Private Failures:** `105` (`{'git_clone_error': 3, 'private_or_auth_required': 27, 'timeout': 75}`).

---

## 2. Step 2 — Full-Census Bare-Git SZZ Coverage Across `1,171` Repos
- **PR Universe Loaded:** `6,004` curated reviewed PRs + `8,683` total agent merged PRs + `4,229` deduplicated `Human_Baseline` merged PRs (`17` AI/human `(repo, PR)` duplicates excluded from `human_pull_request.parquet`).
- **Bare-Git SZZ Linking:** `9,316 / 11,599` merged PRs in accessible repos linked (`80.32%`); total `uncensored_30d == 1` PRs = **`9,257`** (Cold-Files: **`5,804`**).

---

## 3. Pillar 1 — Full-Census Simpson-Proof `Y_escaped_bug_30d` (`N = 4,945` Eligible PRs Across `981` Repos)

| Arrival / ZeroInline Arm | Eligible `N` | `Y_escaped_all` (`k/n`, `%` `[95% CI]`) | `Y_escaped_cold` (`k/n`, `%` `[95% CI]`) |
| :--- | :---: | :---: | :---: |
| `1a_Bot_First_ZeroInline` | `626` | `191/626` (**30.51%** `[27.03, 34.23]`) | `65/626` (**10.38%** `[8.23, 13.02]`) |
| `1b_Bot_First_WithInline` | `445` | `150/445` (**33.71%** `[29.47, 38.22]`) | `65/445` (**14.61%** `[11.63, 18.19]`) |
| `1_Bot_First_Pooled` | `1,071` | `341/1071` (**31.84%** `[29.12, 34.69]`) | `130/1071` (**12.14%** `[10.32, 14.23]`) |
| `2_Human_First` | `340` | `117/340` (**34.41%** `[29.56, 39.61]`) | `43/340` (**12.65%** `[9.53, 16.6]`) |
| `3_No_Tier1_Bot` | `3,534` | `875/3534` (**24.76%** `[23.36, 26.21]`) | `428/3534` (**12.11%** `[11.08, 13.23]`) |

| Contrast | Outcome | Treat `%` | Ctrl `%` | Within-Repo `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` (Repos, CMH $p$) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `Bot_First_vs_No_Tier1_Bot` | `Y_escaped_bug_30d` | `34.96%` (`215/615`) | `23.42%` (`323/1379`) | `1.5441` `[1.1993, 1.988]` | `+7.92 pp` `[+3.88, +11.96]` (`135`r, `p=9.064e-04`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `Y_escaped_bug_30d` | `36.18%` (`144/398`) | `23.43%` (`264/1127`) | `1.5581` `[1.1615, 2.0902]` | `+8.32 pp` `[+3.51, +13.12]` (`94`r, `p=3.891e-03`) |
| `Bot_First_ZeroInline_vs_Human_First` | `Y_escaped_bug_30d` | `37.06%` (`126/340`) | `38.83%` (`80/206`) | `0.9578` `[0.6171, 1.4866]` | `-0.80 pp` `[-8.11, +6.52]` (`52`r, `p=9.363e-01`) |
| `Bot_First_ZeroInline_vs_Bot_First_WithInline` | `Y_escaped_bug_30d` | `31.59%` (`133/421`) | `34.74%` (`115/331`) | `0.6189` `[0.4254, 0.9004]` | `-9.17 pp` `[-15.21, -3.12]` (`81`r, `p=1.311e-02`) |
| `Human_First_vs_No_Tier1_Bot` | `Y_escaped_bug_30d` | `36.59%` (`101/276`) | `26.1%` (`338/1295`) | `1.5042` `[1.0628, 2.1289]` | `+7.83 pp` `[+2.52, +13.15]` (`88`r, `p=2.456e-02`) |
| `Bot_First_vs_No_Tier1_Bot` | `Y_escaped_cold_bug_30d` | `12.52%` (`77/615`) | `12.04%` (`166/1379`) | `1.0294` `[0.7428, 1.4265]` | `+0.32 pp` `[-2.86, +3.49]` (`135`r, `p=9.260e-01`) |
| `Bot_First_ZeroInline_vs_No_Tier1_Bot` | `Y_escaped_cold_bug_30d` | `11.31%` (`45/398`) | `11.89%` (`134/1127`) | `0.8496` `[0.569, 1.2686]` | `-1.69 pp` `[-5.33, +1.96]` (`94`r, `p=4.771e-01`) |
| `Bot_First_ZeroInline_vs_Human_First` | `Y_escaped_cold_bug_30d` | `11.76%` (`40/340`) | `14.08%` (`29/206`) | `0.9191` `[0.514, 1.6434]` | `-0.89 pp` `[-5.99, +4.21]` (`52`r, `p=8.922e-01`) |
| `Bot_First_ZeroInline_vs_Bot_First_WithInline` | `Y_escaped_cold_bug_30d` | `11.16%` (`47/421`) | `15.71%` (`52/331`) | `0.6058` `[0.3814, 0.9621]` | `-6.28 pp` `[-11.52, -1.04]` (`81`r, `p=3.498e-02`) |
| `Human_First_vs_No_Tier1_Bot` | `Y_escaped_cold_bug_30d` | `13.41%` (`37/276`) | `12.05%` (`156/1295`) | `0.8533` `[0.5409, 1.3462]` | `-1.81 pp` `[-5.76, +2.13]` (`88`r, `p=5.670e-01`) |

- **Pre-Treatment Logit `Y_escaped_bug_30d` (`N = 4,945`):** `Bot_First` (pooled) **`OR = 1.1669`** (`p = 7.161e-02`); `ZeroInline` **`OR = 1.0505`** (`p = 6.331e-01`), `WithInline` **`OR = 1.3741`** (`p = 8.762e-03`), `Human_First` `OR = 1.2341` (`p = 0.107`).
- **Pre-Treatment Logit `Y_escaped_cold_bug_30d` (`N = 4,945`):** `ZeroInline` **`OR = 0.7907`** (`p = 1.051e-01`), `WithInline` `OR = 1.1724` (`p = 3.058e-01`).

### Per-Merged-PR 30d SZZ by Arrival Arm (`N = 3,676` Curated `u30` Merged PRs)

| Arrival Arm | `u30 N` | 30d SZZ (`k/n`, `%` `[95% CI]`) | Cold `u30 N` | Cold 30d SZZ (`k/n`, `%` `[95% CI]`) |
| :--- | :---: | :---: | :---: | :---: |
| `1a_Bot_First_ZeroInline` | `521` | `191/521` (**36.66%** `[32.63, 40.88]`) | `336` | `65/336` (**19.35%** `[15.48, 23.91]`) |
| `1b_Bot_First_WithInline` | `346` | `150/346` (**43.35%** `[38.23, 48.62]`) | `214` | `65/214` (**30.37%** `[24.6, 36.84]`) |
| `1_Bot_First_Pooled` | `867` | `341/867` (**39.33%** `[36.13, 42.62]`) | `550` | `130/550` (**23.64%** `[20.28, 27.36]`) |
| `2_Human_First` | `261` | `117/261` (**44.83%** `[38.91, 50.89]`) | `156` | `43/156` (**27.56%** `[21.16, 35.05]`) |
| `3_No_Tier1_Bot` | `2,548` | `875/2548` (**34.34%** `[32.52, 36.21]`) | `1,788` | `428/1788` (**23.94%** `[22.02, 25.97]`) |

---

## 4. Pillar 2 — Full-Census Double Simpson's Paradox Replication (`N = 9,197` `u30` PRs Across `815` Repos)

| Review Arm | `u30 N` (`Repos`) | 14d SZZ % | 30d SZZ % `[95% CI]` | Cold `u30 N` | Cold 30d SZZ % `[95% CI]` | Mean Files | Mean Pre-30d Hotspots |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Agent+HumanOnly` | `2,548` (`602`) | `26.3%` | **`34.34%`** `[32.52, 36.21]` | `1,788` | **`23.94%`** `[22.02, 25.97]` | `6.72` | `0.805` |
| `Agent+SilentOrSelfMerge` | `1,723` (`173`) | `39.47%` | **`46.72%`** `[44.37, 49.08]` | `1,011` | **`29.57%`** `[26.84, 32.46]` | `4.68` | `2.597` |
| `Agent+ProseBot+Human` | `1,077` (`252`) | `31.57%` | **`40.39%`** `[37.5, 43.35]` | `672` | **`23.96%`** `[20.88, 27.33]` | `7.59` | `1.039` |
| `Agent+BotOnly` | `688` (`90`) | `30.81%` | **`36.63%`** `[33.11, 40.29]` | `457` | **`21.88%`** `[18.33, 25.9]` | `5.91` | `1.368` |
| `Human_Baseline` | `3,161` (`325`) | `32.43%` | **`41.79%`** `[40.08, 43.52]` | `1,836` | **`23.97%`** `[22.07, 25.97]` | `11.83` | `1.403` |

### Multivariable MLE Logistic & Cox PH Regressions (Reference: `Agent+HumanOnly`)

| Model | `N` (`Events`) | `Agent+SilentOrSelfMerge` `[95% CI]` ($p$) | `Agent+ProseBot+Human` `[95% CI]` ($p$) | `Human_Baseline` `[95% CI]` ($p$) |
| :--- | :---: | :---: | :---: | :---: |
| Logistic `szz_bugfix_30d` (All) | `9,197` (`3,688`) | **`1.0222`** `[0.8767, 1.1919]` (`p=7.79e-01`) | `1.0182` `[0.857, 1.2098]` (`p=0.837`) | `0.9814` `[0.8637, 1.1152]` (`p=0.774`) |
| Logistic `szz_bugfix_30d` (Cold) | `5,764` (`1,428`) | **`0.9187`** `[0.7574, 1.1143]` (`p=3.89e-01`) | `0.8672` `[0.6963, 1.08]` (`p=0.203`) | `0.9389` `[0.7983, 1.1042]` (`p=0.446`) |
| Cox PH `days_to_first_szz_fix` (All) | `9,197` (`3,688`) | **`1.0985`** `[0.9935, 1.2146]` (`p=6.68e-02`) | `1.0444` `[0.9307, 1.172]` (`p=0.460`) | `0.9951` `[0.9128, 1.0849]` (`p=0.911`) |
| Cox PH `days_to_first_szz_fix` (Cold) | `5,764` (`1,428`) | **`0.9873`** `[0.8461, 1.152]` (`p=8.71e-01`) | `0.885` `[0.7382, 1.061]` (`p=0.187`) | `0.9381` `[0.821, 1.0719]` (`p=0.348`) |

### Within-Repo Mantel-Haenszel & Size-Stratified Checks (`Agent+SilentOrSelfMerge` vs `Agent+HumanOnly`)

| Stratum | `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` | Shared Repos | CMH $p$ |
| :--- | :---: | :---: | :---: | :---: |
| All Files (Within-Repo) | `0.7037` `[0.5375, 0.9212]` | `-6.58 pp` `[-10.77, -2.39]` | `140` | `1.066e-02` |
| Cold Files (Within-Repo) | `0.6809` `[0.47, 0.9863]` | `-6.50 pp` `[-11.22, -1.79]` | `106` | `4.486e-02` |
| Size 1-2 Files (All) | `0.8198` `[0.5293, 1.2697]` | `-3.34 pp` `[-8.95, +2.27]` | `87` | `4.300e-01` |
| Size 3-5 Files (All) | `0.7563` `[0.3877, 1.4754]` | `-4.99 pp` `[-12.03, +2.06]` | `43` | `4.998e-01` |
| Size 6+ Files (All) | `0.6279` `[0.3506, 1.1243]` | `-9.03 pp` `[-17.08, -0.99]` | `43` | `1.371e-01` |
| Size 1-2 Files (Cold) | `0.7947` `[0.4426, 1.4271]` | `-3.29 pp` `[-9.21, +2.64]` | `68` | `5.237e-01` |
| Size 3-5 Files (Cold) | `1.142` `[0.4236, 3.0786]` | `+2.09 pp` `[-5.07, +9.26]` | `25` | `9.896e-01` |
| Size 6+ Files (Cold) | `0.7591` `[0.3366, 1.712]` | `-6.50 pp` `[-18.77, +5.77]` | `25` | `6.490e-01` |

---

## 5. Benjamini-Hochberg FDR Adjusted Confirmatory Tests

| Hypothesis Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |
| :--- | :---: | :---: | :---: |
| `P1_Y_escaped_All_BF_vs_NoBot_CMH` | `9.064e-04` | `1.813e-02` | `True` |
| `P1_Y_escaped_All_ZI_vs_NoBot_CMH` | `3.891e-03` | `3.891e-02` | `True` |
| `P1_Y_escaped_All_ZI_vs_HF_CMH` | `9.363e-01` | `9.363e-01` | `False` |
| `P1_Y_escaped_All_ZI_vs_WI_CMH` | `1.311e-02` | `6.554e-02` | `False` |
| `P1_Y_escaped_All_HF_vs_NoBot_Placebo_CMH` | `2.456e-02` | `9.823e-02` | `False` |
| `P1_Y_escaped_Cold_BF_vs_NoBot_CMH` | `9.260e-01` | `9.363e-01` | `False` |
| `P1_Y_escaped_Cold_ZI_vs_NoBot_CMH` | `4.771e-01` | `6.664e-01` | `False` |
| `P1_Logit_Y_escaped_All_BF_Pooled` | `7.161e-02` | `1.591e-01` | `False` |
| `P1_Logit_Y_escaped_All_ZI` | `6.331e-01` | `7.448e-01` | `False` |
| `P1_Logit_Y_escaped_Cold_ZI` | `1.051e-01` | `2.102e-01` | `False` |
| `P1_PerPR_SZZ30_All_ZI_vs_NoBot_CMH` | `3.174e-02` | `1.058e-01` | `False` |
| `P1_PerPR_SZZ30_Cold_ZI_vs_NoBot_CMH` | `5.821e-01` | `7.276e-01` | `False` |
| `P2_Logit_SZZ30_All_SilentOrSelfMerge` | `7.793e-01` | `8.659e-01` | `False` |
| `P2_Logit_SZZ30_Cold_SilentOrSelfMerge` | `3.891e-01` | `6.485e-01` | `False` |
| `P2_CoxPH_SZZ30_All_SilentOrSelfMerge` | `6.683e-02` | `1.591e-01` | `False` |
| `P2_WithinRepo_MH_All_Silent_vs_HumanOnly` | `1.066e-02` | `6.554e-02` | `False` |
| `P2_WithinRepo_MH_Cold_Silent_vs_HumanOnly` | `4.486e-02` | `1.282e-01` | `False` |
| `P2_Size_1_2_MH_All_Silent_vs_HumanOnly` | `4.300e-01` | `6.615e-01` | `False` |
| `P2_Size_3_5_MH_All_Silent_vs_HumanOnly` | `4.998e-01` | `6.664e-01` | `False` |
| `P2_Size_6plus_MH_All_Silent_vs_HumanOnly` | `1.371e-01` | `2.493e-01` | `False` |
