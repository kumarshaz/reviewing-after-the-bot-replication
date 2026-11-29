---
title: "Reviewing After the Bot: Publication & Open-Science Replication Package"
intent: "Top-level overview, executive key empirical results, high-citation Zenodo dataset dictionary, 1-command verification guide, AI-assistance disclosure, and companion study cross-citation."
type: "index"
status: "active"
last_updated: "2026-11-28"
---

# Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects

**Author:** Shashi Nath Kumar · **ORCID:** [`0009-0001-2864-4241`](https://orcid.org/0009-0001-2864-4241) · **SSRN Draft / Abstract ID:** [`7766039`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039) · **Zenodo Dataset DOI:** [`10.5281/zenodo.24641064`](https://doi.org/10.5281/zenodo.24641064) (v1.0.0) · **Licenses:** Code [Apache-2.0](LICENSE) · Derived Datasets & Manuscript [CC-BY-4.0](LICENSE)

This repository contains the complete open-science replication package and companion enrichment dataset backing ***"Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects"*** (`paper/`). Every finding is computed strictly from genuine public GitHub repository telemetry—with zero synthetic data, zero mocked fixtures, and zero random sampling (`51,436` distinct primary pull requests; `51,440` tool-PR evaluations across `AIDev` [`40,158`], Nov-28 `TypeSafe Jev` [`10,147`], and `CodeReviewBench` [`1,135` evaluations across `1,131` distinct URLs]; anchored on `1,066 / 1,171` reviewed `AIDev` bare-git clones, `1,117` bounded line-level `git blame` PRs, `58 / 72` SAST clones, and `33` Nov-28 `TypeSafe Jev` bare-git clones).

---

## 1. Executive Key Results (Evidence-First Summary)

| Empirical Pillar & Finding | Sample Scale (`N`) | Verified Headline Effect & `[95% CI]` / Significance | Primary Canonical Artifacts |
| :--- | :--- | :--- | :--- |
| **Pillar 1A — Non-Commutative AI-First Review Ordering** | `N = 6,004` curated `AIDev` PRs (`1,284` Bot-First, `392` Human-First, `4,328` Bot-Free) | Unconfounded first-human `CHANGES_REQUESTED` drops **`3.00x`**: **`4.67%`** `[3.65, 5.97]` vs. **`14.03%`** `[10.94, 17.82]` (`q = 4.98e-08`, Power `99.99%`). Within `85` shared repos: `OR_MH = 0.2385` `[0.1111, 0.5119]` (`p = 2.88e-04`, `q = 1.34e-03`); `153` shared repos vs. Bot-Free: `OR_MH = 0.3297` (`p = 3.07e-06`). Pre-treatment logistic `OR = 0.4080` (`p = 9.80e-05`); no-summon `OR = 0.4984` (`p = 0.0091`). **Two-way temporal placebo (`Human_First` vs. `Bot-Free`, `100` repos):** `OR_MH = 1.3098` `[0.7905, 2.1703]` (`p = 0.337, q = 0.360`). *(Suppression vs. Bot-Free concentrates in Copilot `OR_MH = 0.1682, p = 1.59e-07`, `94` repos; CodeRabbit repos operate at low `3.46%` baseline vetoes.)* | [`track1_tse_hardening_results.json`](replication/results/track1_tse_hardening_results.json) · [`track1_causal_mechanism_yield_results.json`](replication/results/track1_causal_mechanism_yield_results.json) · [`track1_bot_first_zeroinline_and_yield_ledger.csv`](replication/results/data_tables/track1_bot_first_zeroinline_and_yield_ledger.csv) |
| **Pillar 1B — `ZeroInline` & `ZeroCommit` Refutation of Benign Absorption** | `765` `Bot_First_ZeroInline`; `519` `WithInline`; `462` `ZeroInline & ZeroCommit` | Bot-First PRs posting **only a top-level summary with zero inline comments** show **`4.58%`** `[3.31, 6.30]` first-human vetoes (`OR_MH = 0.2716` vs. Human-First, `p = 6.26e-03`; `0.3631` vs. Bot-Free, `p = 7.84e-04`). The purest **zero-inline & zero-interim-commit core (`N = 462`)** drops to **`4.33%`** `[2.82, 6.59]` (`OR_MH = 0.3203` vs. Human-First; `0.3300` vs. Bot-Free, `p = 1.58e-03`). | [`track1_causal_mechanism_yield_results.json`](replication/results/track1_causal_mechanism_yield_results.json) · [`TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md`](replication/results/TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md) |
| **Pillar 1C — Full-Census 30d Escaped-Defect Parity (`1,066 / 1,171` Clones)** | `N = 4,945` calendar-eligible curated PRs across `981` repos (`14,346`-row census; `9,257` u30) | Zero compensating defect reduction: `Bot_First` `31.84%` vs. `Human_First` `34.41%` and `Bot-Free` `24.76%` (`Y_escaped_bug_30d`). Within-repo `ZeroInline` vs. `Human_First` (`52` repos) is exact parity (**`OR_MH = 0.9578`**, `p = 0.9363`); `Cold-Files` `Bot_First` vs. `Bot-Free` (`135` repos) is exact parity (**`OR_MH = 1.0294`**, `p = 0.9260`). All-files lift vs. Bot-Free (`Bot_First OR_MH = 1.5441`, `Human_First OR_MH = 1.5042`) tracks shared hot-file/bot-readiness selection, never protection (`OR < 1` never occurs). | [`track1_p19a_1171_census_szz_results.json`](replication/results/track1_p19a_1171_census_szz_results.json) · [`track1_p19a_1171_reviewed_repos_szz_ledger.csv`](replication/results/data_tables/track1_p19a_1171_reviewed_repos_szz_ledger.csv) |
| **Pillar 2A — Full-Census Double Simpson's Paradox in SZZ** | `N = 9,197` u30 PRs across `815` repos (`5,764` cold-file) | Naive raw `+12.38 pp` self-merge gap (`46.72%` vs. `34.34%`) collapses completely after multivariable adjustment: `Agent+SilentOrSelfMerge` Logit **`OR = 1.0222`** `[0.8767, 1.1919]` (`p = 0.7793`), Cold **`OR = 0.9187`** (`p = 0.3891`), Cold Cox **`HR = 0.9873`** (`p = 0.871`); within-repo MH reverses (**`OR_MH = 0.7037`**, `p = 0.0107`, `140` repos). Prose bots also yield null adjusted SZZ (`OR = 1.0182`, `p = 0.8375`). True predictors: repo baseline, prior 30d file churn, diff size, and cold-file CI/host edits. | [`track1_p19a_1171_census_szz_results.json`](replication/results/track1_p19a_1171_census_szz_results.json) · [`track1_tse_hardening_results.json`](replication/results/track1_tse_hardening_results.json) · [`track1_tse_multivariable_regression_log.csv`](replication/results/data_tables/track1_tse_multivariable_regression_log.csv) |
| **Pillar 2B — `N = 1,000` Line-Level `git blame` & Formal TOST Equivalence** | `1,117` unique PRs (`980` verifiable review-arm + `605` arrival-order PRs) | Pooled line-level `git blame` precision is **`30.82%`** `[28.01, 33.78]` strict (`302/980`) and **`50.10%`** `[46.98, 53.23]` `±5L` proximity (`491/980`), homogeneous across all 4 review arms ($\chi^2 = 0.9844, p = 0.8050$). **TOST equivalence confirmed at `±15 pp` (`p <= 0.0225`, `90.6%–95.3%` power) across all 6 review-arm and all arrival-order pairs, plus `±10 pp` (`p <= 0.0361`) on 3/3 strict review-arm contrasts.** | [`track1_p19b_line_blame_n1000_results.json`](replication/results/track1_p19b_line_blame_n1000_results.json) · [`track1_p19b_line_level_git_blame_n1000_ledger.csv`](replication/results/data_tables/track1_p19b_line_level_git_blame_n1000_ledger.csv) |
| **Pillar 2C — Deterministic SAST Selection vs. Actionability & Composite Index Retirement** | `58 / 72` SAST clones (`139` SAST vs. `510` controls); `20,586` inline comments; `N = 1,138` active repos | Developers resolve **`94.67%`** (`213/225`) of `github-advanced-security[bot]` warnings vs. `77.39%` (`22.61%` ignored; `21.68%` pooled bot ignore rate) for conversational bots (`p = 5.49e-12`), yet SAST triggers on **`2.06x` larger** and **`1.85x` hotter** diffs (`51.08%` vs. `31.76%` raw SZZ). Separately, 5-fold CV covariate ablation retires composite repository risk indexing (**`RETIRE_RII_USE_COVARIATES`**: additive `AUC = 0.7957` vs. `0.7595` CV, DeLong `p = 0.0011`). | [`track1_tse_hardening_results.json`](replication/results/track1_tse_hardening_results.json) · [`raw_patch_and_sociotechnical_results.json`](replication/results/raw_patch_and_sociotechnical_results.json) · [`track1_rii_ablation_and_corpus_audit.json`](replication/results/track1_rii_ablation_and_corpus_audit.json) |
| **Pillar 3 — Wild `TypeSafe Jev` Nov-28 Deployment (`237/237` GHArchive Hours)** | `N = 10,147` mined PRs (`218` repos, `538` Jev PRs, `33` clones, `4,058` linked merged PRs) | Typed decision signals compress review text **`4.20x–10.09x`** (`779.0` and `323.9` vs. `3,268.5` chars at **`$0.0262/PR`**). Non-blocking risk histograms exhibit **`100.0%`-powered non-deterrence** on agent merges (**`98.47%`** vs. **`97.73%`**, `N = 263`, `p = 1.00`). Syncing `769` newly merged mainline PRs attenuates Sentry human-linter merge drop from `-23.34 pp` to exploratory **`-18.89 pp`** (`p = 0.0437`, BH-FDR `q = 0.1747` NS); `75` active-30d SZZ PRs (`0` BH-FDR survivors across all 8 horizons). | [`track1_p19c_jev_nov28_refresh_results.json`](replication/results/track1_p19c_jev_nov28_refresh_results.json) · [`track1_p19c_jev_nov28_szz_ledger.csv`](replication/results/data_tables/track1_p19c_jev_nov28_szz_ledger.csv) · [`jev_vs_prose_tollgate_results.json`](replication/results/jev_vs_prose_tollgate_results.json) |

---

## 2. High-Citation Zenodo Companion Dataset Dictionary (`replication/results/`)

To maximize reproducibility and scholarly reuse without redistributing raw upstream Parquet files (`AIDev`, `CodeReviewBench`, `GHArchive`) or bare-git repository clones, every derived enrichment ledger is keyed directly by `(repo_full_name, pr_number, merge_commit_sha, fixing_commit_shas)` and SHA-256 verified in [`export_checksum_manifest.json`](replication/results/export_checksum_manifest.json).

### 2.1 Flagship Derived Enrichment CSV Ledgers (`replication/results/data_tables/`)

| CSV Ledger | Rows | Primary Join Key | Schema & Research Reuse Value |
| :--- | ---: | :--- | :--- |
| `track1_bot_first_zeroinline_and_yield_ledger.csv` | `6,004` | `(repo_full_name, pr_number, pr_id)` | Complete causal review-order ledger across all `6,004` curated human-reviewed `AIDev` PRs: `arrival_order`, `zero_inline_arm`, `first_bot_login`, `first_rev_cr`, `any_cr`, `rubber_stamp_only`, `has_manual_summon`, `has_linked_issue`, `open_to_bot_m`, `open_to_human_m`, `total_bot_inline_comments`, `pre_human_bot_inline_comments`, `commits_or_fp_between_bot_human`, `in_shared_*`, `calendar_eligible_30d`, `y_escaped_eligible_30d`, `y_escaped_bug_30d`, `y_escaped_cold_bug_30d`. |
| `track1_p19a_1171_reviewed_repos_szz_ledger.csv` | `14,346` | `(repo_full_name, pr_number, merge_commit_sha)` | **Canonical `AIDev` Bare-Git SZZ + Review-Order Companion Benchmark:** All coding-agent and deduplicated human-baseline PRs across the `1,171` reviewed `AIDev` repositories (`1,066` cloned repos, `9,316` linked merged PRs, `9,257` uncensored-30d PRs), with `author_type`, `review_arm`, `in_curated_6004`, `arrival_order`, `zero_inline_arm`, `calendar_eligible_30d`, `uncensored_14d/30d`, `szz_bugfix_14d/30d`, `reverted_14d/30d`, `pre_pr_14d/30d_hotspot_fixes`, `is_cold_file_30d`, `src_files_count`, `has_test_files`, `iac_boundary_touched`, `Y_escaped_bug_30d`, `Y_escaped_cold_bug_30d`, `merge_commit_sha`, and `fixing_commit_shas`. |
| `track1_p19b_line_level_git_blame_n1000_ledger.csv` | `1,117` | `(repo_full_name, pr_number, merge_commit_sha)` | Deterministic SHA-256-seeded ground-truth `git blame` precision ledger (`980` verifiable review-arm + `605` arrival-order PRs), recording `sha256_sample_rank_key`, `fixing_shas_checked`, `shared_src_files_checked`, `blame_lines_checked`, `blame_verdict` (`STRICT_LINE_BLAME_HIT`, `PROXIMITY_HUNK_HIT`, `FILE_ONLY_FALSE_POSITIVE`, `PR_DELETION_OR_NONSRC_ONLY`, `UNVERIFIABLE_GIT_ERROR`), `matched_file`, `matched_fix_sha`, and `matched_blamed_sha`. |
| `track1_p19c_jev_nov28_szz_ledger.csv` | `4,058` | `(repo_full_name, pr_number, merge_commit_sha)` | Nov-28, 2026 refreshed bare-git SZZ ledger across `29` linked `TypeSafe Jev` adopter clones (`439` Jev-signaled + `3,619` `No_Jev_Control` merged PRs), with `author_origin`, `bot_family`, `jev_arm`, `pre_pr_14d/30d_hotspot_fixes`, `uncensored_14d/30d`, `uncensored_*_snapshot`, `szz_bugfix_14d/30d`, `file_survival_30d_pct`, `days_to_first_szz_fix`, and `fixing_commit_shas`. |
| `track1_p19c_jev_nov28_subregime_power_log.csv` | `4` | `(bot_family, author_origin)` | Nov-28 sub-regime merge contrasts (`jev_decision_model_linter`, `jev_pr_risk_histogram`, `jev_review_router`), reporting `clean_k_n`, `flagged_k_n`, Fisher `p`, BH-FDR `q`, exact Fisher power, and exact `80%` MDE bounds. |
| `track1_tse_sast_expanded_szz_log.csv` | `652` | `(repo_full_name, pr_number, merge_commit_sha)` | `58 / 72` cloned SAST-repo bare-git SZZ log (`139` u30 `github-advanced-security[bot]` PRs vs. `510` same-repo non-SAST controls), with `has_sast`, `has_rag`, `sast_sub_arm`, `src_files_count`, `pre_pr_30d_hotspot_fixes`, and `szz_bugfix_30d`. |
| `track1_tse_bot_first_causal_audit_log.csv` | `18` | `(stratum, outcome)` | Stratified Bot-First vs. Human-First audit across `any_cr`, `first_rev_cr`, and `rubber_stamp_only` (merged, unmerged, late-bot `>10m`, no-summon, and within-repo MH). |
| `track1_tse_multivariable_regression_log.csv` | `31` | `(model, feature)` | Multivariable logistic and Cox proportional-hazards coefficient tables (`Logistic_SZZ_30d_All`, `Logistic_SZZ_30d_Cold`, `Cox_PH_SZZ_30d_All`, plus pre-treatment review-order models). |
| `track1_rii_ablation_comparison.csv` | `10` | `model_id` | Full `N = 1,138`-repo ablation comparing `B1..B10` predictors via Spearman $\rho$, Meng-Rosenthal-Rubin $z$-tests, ROC-AUC, and 5-fold SHA-256 CV `R^2`/Log-Loss/AUC. |
| `code_review_bench_15tools_log.csv` | `34` | `(table_type, stratum)` | Precision, recall, F1, F0.5, and mean diff lines across `15` automated code review bots (`1,135` evaluations) and `4` PR diff-size decay strata. |
| `human_veto_overrides_and_dismissals_log.csv` | `250` | `(repo_full_name, pr_number)` | PR-level traceability log of `108` merged PRs overriding active human `CHANGES_REQUESTED` vetoes and `144` PRs with formal `review_dismissed` events. |

### 2.2 Canonical JSON & Sanitized Report Summaries (`replication/results/`)

- **10 Canonical JSON Files:** `track1_tse_hardening_results.json`, `track1_causal_mechanism_yield_results.json`, `track1_rii_ablation_and_corpus_audit.json`, `track1_p19a_1171_census_szz_results.json`, `track1_p19b_line_blame_n1000_results.json`, `track1_p19c_jev_nov28_refresh_results.json`, `raw_patch_and_sociotechnical_results.json`, `jev_vs_prose_tollgate_results.json`, `msr_aidev_results.json`, `open_vectors_rv01_rv10_results.json`.
- **6 Sanitized Audit Reports:** `TRACK1_TSE_HARDENING_REPORT.md`, `TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md`, `TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md`, `TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md`, `TRACK1_P19B_LINE_BLAME_N1000_REPORT.md`, `TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md`.

---

## 3. Quickstart: 1-Command Offline Verification (`< 10` Seconds)

```bash
# 1. Create virtual environment & install pinned dependencies (Python 3.11+)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Run the 1-command offline verification suite (audits all 27 canonical files,
#    recomputes Pillar 1/2/3 metrics from CSV ledgers, checks 27/27 SHA-256 hashes,
#    runs AST zero-fabrication & zero-leakage scans)
python3 replication/run_replication.py --write-report

# 3. (Optional) Re-hydrate raw public corpora & bare-git clones (zero API keys)
python3 replication/scripts/00_fetch_datasets.py --verify-only
python3 replication/scripts/00_fetch_datasets.py --all --clone-tier 1
```

See [`replication/VERIFICATION_REPORT.md`](replication/VERIFICATION_REPORT.md) for the checked-in verification certificate and [`replication/DATASETS.md`](replication/DATASETS.md) for upstream Zenodo/Hugging Face/GHArchive provenance DOIs.

---

## 4. AI-Assistance Disclosure

This open-science package and the accompanying working paper were authored and verified by Shashi Nath Kumar (`ORCID: 0009-0001-2864-4241`). AI coding and editorial assistants were used solely for pipeline modularization, statistical audit cross-checking, manuscript formatting, and copy-editing under strict human architectural control. Zero AI-generated or synthetic telemetry rows exist anywhere in this package: every reported count, confidence interval, odds ratio, `git blame` classification, and statistical test is deterministically computed from verifiable public GitHub repositories and public research archives.

---

## 5. Related Companion Work & Scope Boundary

This empirical study builds upon and strictly separates its scope from the companion practitioner study:

- **Shashi Nath Kumar**, *"Five Viral Myths of AI Code Review Fatigue—Tested Against 130,000+ Production Pull Requests,"* Companion Replication Dataset DOI [`10.5281/zenodo.24452362`](https://doi.org/10.5281/zenodo.24452362) (SSRN Working Paper Abstract ID `7742641`, under SSRN screening, Nov. 2026).

While that companion practitioner report evaluates longitudinal OSS reviewer fatigue myths, PR description length correlations, and senior reviewer workload distribution, the present package owns the **within-PR causal review-order identification** (`ZeroInline`, `ZeroCommit`, two-way temporal placebo, and full-census `Y_escaped_bug_30d`), **PR-level Double Simpson's Paradox resolution and `N = 1,000` bounded `git blame` TOST equivalence**, **`58/72`-repo SAST endogenous selection reconciliation**, **composite risk index retirement**, and the **Nov-28 `TypeSafe Jev` wild deployment evaluation**.
