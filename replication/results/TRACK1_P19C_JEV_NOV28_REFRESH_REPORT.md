---
title: "Track 1 Pillar-3 Wild TypeSafe Jev Nov-28 GHArchive Refresh, Sub-Regime Power, & SZZ Maturity Report"
intent: "Reports the zero-API public GHArchive delta harvest (2026-11-19 to 2026-11-28), deduplicated Nov-28 TypeSafe Jev sub-regime merge deterrence and exact Fisher power/80%-MDE audit, and isolated Nov-28 bare-git 14d/30d SZZ maturity comparison against Nov-24 (p18 M4)."
type: "study-protocol"
status: "active"
skills_applied:
  - "empirical-methodologist"
  - "skeptic-architect"
last_updated: "2026-11-29"
---

# Track 1 — Wild `TypeSafe Jev` `2026-11-28` Refresh, Sub-Regime Power, & Bare-Git SZZ Maturity

**Generated UTC:** `2026-11-29T00:23:38.356568+00:00`  
**Script:** `src/pipelines/p19c_track1_jev_nov28_refresh.py` (Zero Data Fabrication · Zero GitHub/LLM API Keys · Isolated `scratch/jev_pr_reviews_track1_nov28/`)  

---

## 1. Step 1 — Zero-API Public GHArchive Delta Harvest (`2026-11-19-00` .. `2026-11-28-20` UTC)
- **Hourly Slices Streamed in Memory:** `237 / 237` (`HTTP 200`, skipped 404: `0`, failed: `0`).
- **Global GHArchive Firehose Volume:** `2,294,370` total GitHub events (`~9,680.9` events/hr — substantially lower than historical 164k/hr baselines, explaining why bare-git mainline sync caught additional Sentry merges missed by the stream).
- **Matched Events Persisted:** `5,505` (`4,118` delta PRs, `2,832` comments, `1,280` reviews).
- **Newly Discovered Global `TypeSafe Jev` Adopter Repos (`3`):**
  - `Levidavidspublic/tempo-rhythm`: `7` Jev PRs (`7` events, patterns=`jev_judge_eval::nov28_jev_judge_typesafe`)
  - `generic-automation-and-it/smooth-ai-report-review`: `1` Jev PRs (`1` events, patterns=`jev_decision_model_linter::nov28_openrouter_typesafe_jev_dml`)
  - `rymanacevedo/SCC`: `1` Jev PRs (`1` events, patterns=`jev_review_router::nov28_sbxc_jev_router`)

---

## 2. Step 2 — Nov-19 vs. Nov-28 Jev Corpus Growth & Sub-Regime Exact Fisher Power
| Metric | Nov-19 Baseline (`p00`) | Nov-28 GHArchive + BareGit Reconciled (`p19c`) | Delta |
| :--- | :---: | :---: | :---: |
| Total Tracked Repos | `215` | `218` | `+3` |
| Total PRs | `6,055` | `10,147` | `+4,092` |
| Total Merged PRs | `4,854` | `5,987` (`5,218` GHArchive-only) | `+1,133` |
| Jev-Signaled PRs (excl. `Overdrafter`) | `523` | `538` | `+15` |
| Jev-Signaled Adopter Repos (excl. `Overdrafter`) | `14` | `18` | `+4` |

- **Mainline Reconciliation & Author-Origin Hygiene:** Bare-git mainline sync reconciled `769` merges across the cloned mirrors; `author_origin` is held strictly pre-merge (`author_login`, `author_type`, `head_ref`), preserving `1556` merged-only mainline `Co-Authored-By:` trailer matches purely as a diagnostic without mutating `author_origin` (preventing 100%-merged survivorship bias).

### Updated Sub-Regime Merge Deterrence & Exact Fisher Power + 80%-MDE (Reconciled Nov-28, Excl. `Overdrafter`)
| Sub-Regime | Author Origin | Clean (`k/n`, `%`) | Flagged (`k/n`, `%`) | Shift (`pp`) | Fisher $p$ (BH-FDR $q$) | Exact Fisher Power | Power for `-23.34 pp` | Exact 80%-MDE (Down / Up) | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `jev_decision_model_linter` | `Coding_Agent` | `12/18` (66.67%) | `27/40` (67.5%) | **+0.83** | `1.0000` (`q=1.0000`) | **3.62%** | **34.7%** | `-39.81 / 29.42 pp` | `UNDERPOWERED_EXPLORATORY` |
| `jev_decision_model_linter` | `Human_Engineer` | `28/31` (90.32%) | `55/77` (71.43%) | **-18.89** | `0.0437` (`q=0.1747`) | **53.56%** | **71.96%** | `-25.71 / None pp` | `UNDERPOWERED_EXPLORATORY` |
| `jev_pr_risk_histogram` | `Coding_Agent` | `129/132` (97.73%) | `129/131` (98.47%) | **+0.75** | `1.0000` (`q=1.0000`) | **1.72%** | **100.0%** | `-8.31 / None pp` | `POWERED_NULL_AGAINST_DETERRENCE_BENCHMARK` |
| `jev_review_router` | `Human_Engineer` | `10/11` (90.91%) | `32/42` (76.19%) | **-14.72** | `0.4228` (`q=0.8455`) | **6.45%** | **24.57%** | `-44.43 / None pp` | `UNDERPOWERED_EXPLORATORY` |

---

## 3. Step 3 — Isolated Nov-28 Bare-Git 14d & 30d SZZ Maturity (`git_clones_jev/`)
- **Snapshot UTC:** `2026-11-29T00:23:33.603651+00:00` | **Cloned Active Jev Adopter Repos Linked:** `29` (`4,058` merged PRs, `439` Jev-signaled).

| Horizon & Filter | `Jev_Flagged` (`k/n`, `%`) | `Jev_Clean` (`k/n`, `%`) | `No_Jev_Control` (`k/n`, `%`) | Within-Repo MH `Flagged vs Clean` (`OR`, $p$, BH-$q$) | Exact Power | Exact 80%-MDE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `active_repo_horizon_14d_all` | `73/119` (61.34%) | `66/105` (62.86%) | `1260/2287` (55.09%) | `2.6981` (`p=0.046`, `q=0.192`, `5`r) | `4.65%` | `-18.99 / 17.22 pp` |
| `active_repo_horizon_14d_cold` | `14/46` (30.43%) | `46/73` (63.01%) | `297/978` (30.37%) | `1.566` (`p=0.769`, `q=0.967`, `4`r) | `92.9%` | `-27.02 / 23.46 pp` |
| `active_repo_horizon_30d_all` | `12/14` (85.71%) | `45/61` (73.77%) | `1069/1584` (67.49%) | `1.8329` (`p=0.895`, `q=0.967`, `2`r) | `7.32%` | `-42.18 / None pp` |
| `active_repo_horizon_30d_cold` | `3/4` (75.0%) | `41/54` (75.93%) | `304/702` (43.3%) | `0.9512` (`p=0.967`, `q=0.967`, `1`r) | `2.52%` | `-66.58 / None pp` |
| `snapshot_horizon_14d_all` | `75/205` (36.59%) | `70/153` (45.75%) | `1268/2319` (54.68%) | `2.5029` (`p=0.048`, `q=0.192`, `7`r) | `39.51%` | `-14.67 / 15.32 pp` |
| `snapshot_horizon_14d_cold` | `15/124` (12.1%) | `50/120` (41.67%) | `299/991` (30.17%) | `1.6505` (`p=0.611`, `q=0.967`, `5`r) | `99.96%` | `-17.03 / 18.53 pp` |
| `snapshot_horizon_30d_all` | `22/127` (17.32%) | `52/111` (46.85%) | `1079/1638` (65.87%) | `2.2336` (`p=0.463`, `q=0.967`, `4`r) | `99.86%` | `-17.91 / 18.38 pp` |
| `snapshot_horizon_30d_cold` | `7/106` (6.6%) | `46/99` (46.46%) | `306/744` (41.13%) | `1.2756` (`p=0.776`, `q=0.967`, `3`r) | `100.0%` | `-19.25 / 19.89 pp` |

### Explicit Nov-24 (`p18` M4) vs. Nov-28 (`p19c`) SZZ Uncensored Jev Sample Maturity
| Horizon | Nov-24 `Flagged + Clean` (`Total`) | Nov-28 `Flagged + Clean` (`Total`) | Delta (`Jev` PRs) | Nov-28 Within-Repo `OR_MH` ($p$) | Exact Power |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `active_repo_horizon_14d_all` | `111 + 92` (**203**) | `119 + 105` (**224**) | **+21** | `2.6981` (`p=0.046`) | `4.65%` |
| `active_repo_horizon_14d_cold` | `45 + 68` (**113**) | `46 + 73` (**119**) | **+6** | `1.566` (`p=0.769`) | `92.9%` |
| `active_repo_horizon_30d_all` | `1 + 1` (**2**) | `14 + 61` (**75**) | **+73** | `1.8329` (`p=0.895`) | `7.32%` |
| `active_repo_horizon_30d_cold` | `0 + 0` (**0**) | `4 + 54` (**58**) | **+58** | `0.9512` (`p=0.967`) | `2.52%` |
| `snapshot_horizon_30d_all` | `104 + 77` (**181**) | `127 + 111` (**238**) | **+57** | `2.2336` (`p=0.463`) | `99.86%` |
| `snapshot_horizon_30d_cold` | `98 + 75` (**173**) | `106 + 99` (**205**) | **+32** | `1.2756` (`p=0.776`) | `100.0%` |

### Per-Repository Nov-28 SZZ Window Maturity Breakdown
| Repository | `max_commit_utc` | Merged Jev | Active 14d | Active 30d | Active 30d Cold | Snapshot 14d | Snapshot 30d |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Levidavidspublic/tempo-rhythm` | `2026-11-28T17:28:47+00:00` | `7` | `0` | `0` | `0` | `0` | `0` |
| `Shahrukh-cyber/jev-pr-reviewer` | `2026-09-24T07:20:36+00:00` | `1` | `0` | `0` | `0` | `1` | `1` |
| `Tgenz1213/ArchGuard` | `2026-11-25T14:00:30+00:00` | `23` | `17` | `0` | `0` | `22` | `9` |
| `craftmilldev/loopway` | `2026-11-25T14:52:39+00:00` | `88` | `88` | `67` | `58` | `88` | `76` |
| `craftmilldev/sesh` | `2026-11-02T04:00:04+00:00` | `52` | `0` | `0` | `0` | `52` | `46` |
| `craftmilldev/sfml` | `2026-11-02T03:59:26+00:00` | `2` | `0` | `0` | `0` | `2` | `1` |
| `fabiankaegy/pr-risk` | `2026-10-08T21:15:11+00:00` | `2` | `0` | `0` | `0` | `2` | `2` |
| `getsentry/sentry` | `2026-11-27T23:26:09+00:00` | `120` | `73` | `8` | `0` | `73` | `9` |
| `getsentry/sentry-php` | `2026-11-28T17:21:01+00:00` | `1` | `0` | `0` | `0` | `0` | `0` |
| `jaubut/claude-companion` | `2026-11-29T00:07:02+00:00` | `41` | `24` | `0` | `0` | `24` | `0` |
| `marcusbandit/Anibeam` | `2026-11-28T22:14:47+00:00` | `2` | `0` | `0` | `0` | `0` | `0` |
| `marufeuille/xteink-read-later` | `2026-10-06T03:22:27+00:00` | `94` | `22` | `0` | `0` | `94` | `94` |
| `mirrorstack-ai/mirrorstack-cli` | `2026-11-28T10:27:03+00:00` | `4` | `0` | `0` | `0` | `0` | `0` |
| `rymanacevedo/SCC` | `2026-11-27T19:54:36+00:00` | `1` | `0` | `0` | `0` | `0` | `0` |
| `verJSON/.github` | `2026-11-28T22:44:58+00:00` | `1` | `0` | `0` | `0` | `0` | `0` |
