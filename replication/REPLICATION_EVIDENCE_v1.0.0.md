---
title: "Post-Publication Clean-Room Replication Evidence (Zenodo v1.0.0 — DOI 10.5281/zenodo.24641064)"
intent: "Provides a verifiable post-publication clean-room execution record of the live Zenodo v1.0.0 release archive (DOI 10.5281/zenodo.24641064), documenting bit-for-bit archive integrity, 135/135 offline verification pass, and 4/4 publication figure regeneration."
type: "peer-review"
status: "active"
last_updated: "2026-11-28"
---

# Post-Publication Clean-Room Replication Evidence (`v1.0.0`)

This branch (`verify/v1.0.0-replication-evidence`) preserves an end-to-end clean-room replication run executed directly against the **live published Zenodo release archive** while keeping `main` (`860be8f`, tag `v1.0.0`) completely immutable.

---

## 1. Published Release & Archive Integrity Check

| Artifact / Record | Verified Value |
| :--- | :--- |
| **Paper Title** | *Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects* |
| **Zenodo Record URL** | https://zenodo.org/records/24641064 |
| **Zenodo DOI** | `10.5281/zenodo.24641064` |
| **SSRN Working Paper (Draft / Abstract ID)** | [`7766039`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039) |
| **GitHub Release Tag / Commit** | `v1.0.0` (`860be8f` on `main`) |
| **Downloaded Archive Filename** | `reviewing-after-the-bot-replication-v1.0.0.zip` |
| **Verified Byte Size** | `5,832,687` bytes (exact match to Zenodo API record `24641064`) |
| **Verified MD5 Checksum** | `0c203d4e9764459f2c2920a7f7607e8c` (exact match to Zenodo `md5:` digest) |
| **Verified SHA-256 Checksum** | `42b09578ac75786abd8cd188c667688af6d3f6c2c61b8978c2d4e2db27c02652` |
| **Execution Environment** | Python `3.12.3` (`Linux x86_64`) · `numpy 2.5.4` · `scipy 1.18.1` · `pandas 3.1.0` · `duckdb 2.0.0` · `matplotlib 3.11.2` |
| **Verification Outcome** | **135 / 135 PASS (`0` failed, `VERDICT: APPROVE`)** · `1.95s` · `0` AST RNG/mock violations · `0` leakage hits |
| **Figure Regeneration (`--figures-only`)** | **4 / 4 300-DPI PNG figures regenerated cleanly** from checked-in verified JSON artifacts |

---

## 2. Clean-Room Commands Executed

```bash
# 1. Download live archive directly from Zenodo record 24641064
curl -sSL --fail -o reviewing-after-the-bot-replication-v1.0.0.zip \
  "https://zenodo.org/records/24641064/files/reviewing-after-the-bot-replication-v1.0.0.zip?download=1"
md5sum reviewing-after-the-bot-replication-v1.0.0.zip
sha256sum reviewing-after-the-bot-replication-v1.0.0.zip

# 2. Unpack and run the 1-command offline verification suite
unzip -q reviewing-after-the-bot-replication-v1.0.0.zip
cd reviewing-after-the-bot-replication-v1.0.0
python3 replication/run_replication.py --write-report

# 3. Verify 4/4 publication figures regenerate cleanly from canonical JSON outputs
python3 replication/scripts/02_generate_figures_and_pdf.py --figures-only
```

---

## 3. Verbatim Verification Output (`135 / 135 PASS`)

```text
[2026-11-28 22:27:19,133] [INFO] 
>>> PART 1: 27 CANONICAL ARTIFACTS, ZERO-NAN/INF, ROW COUNTS & KEY UNIQUENESS <<<
[2026-11-28 22:27:19,133] [INFO] [PASS] Artifact Exists (JSON): track1_tse_hardening_results.json | bytes=71,015
[2026-11-28 22:27:19,134] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_tse_hardening_results.json | bad=None
[2026-11-28 22:27:19,134] [INFO] [PASS] Artifact Exists (JSON): track1_causal_mechanism_yield_results.json | bytes=326,403
[2026-11-28 22:27:19,139] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_causal_mechanism_yield_results.json | bad=None
[2026-11-28 22:27:19,140] [INFO] [PASS] Artifact Exists (JSON): track1_rii_ablation_and_corpus_audit.json | bytes=85,788
[2026-11-28 22:27:19,141] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_rii_ablation_and_corpus_audit.json | bad=None
[2026-11-28 22:27:19,141] [INFO] [PASS] Artifact Exists (JSON): track1_p19a_1171_census_szz_results.json | bytes=149,756
[2026-11-28 22:27:19,142] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_p19a_1171_census_szz_results.json | bad=None
[2026-11-28 22:27:19,142] [INFO] [PASS] Artifact Exists (JSON): track1_p19b_line_blame_n1000_results.json | bytes=26,311
[2026-11-28 22:27:19,143] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_p19b_line_blame_n1000_results.json | bad=None
[2026-11-28 22:27:19,143] [INFO] [PASS] Artifact Exists (JSON): track1_p19c_jev_nov28_refresh_results.json | bytes=66,193
[2026-11-28 22:27:19,144] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): track1_p19c_jev_nov28_refresh_results.json | bad=None
[2026-11-28 22:27:19,144] [INFO] [PASS] Artifact Exists (JSON): raw_patch_and_sociotechnical_results.json | bytes=26,246
[2026-11-28 22:27:19,144] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): raw_patch_and_sociotechnical_results.json | bad=None
[2026-11-28 22:27:19,144] [INFO] [PASS] Artifact Exists (JSON): jev_vs_prose_tollgate_results.json | bytes=24,343
[2026-11-28 22:27:19,144] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): jev_vs_prose_tollgate_results.json | bad=None
[2026-11-28 22:27:19,144] [INFO] [PASS] Artifact Exists (JSON): msr_aidev_results.json | bytes=20,170
[2026-11-28 22:27:19,145] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): msr_aidev_results.json | bad=None
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (JSON): open_vectors_rv01_rv10_results.json | bytes=49,334
[2026-11-28 22:27:19,145] [INFO] [PASS] Numerical Hygiene (JSON 0 NaN/Inf): open_vectors_rv01_rv10_results.json | bad=None
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_TSE_HARDENING_REPORT.md | bytes=10,250
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md | bytes=20,824
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md | bytes=14,423
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md | bytes=11,139
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_P19B_LINE_BLAME_N1000_REPORT.md | bytes=7,444
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (Report): TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md | bytes=8,455
[2026-11-28 22:27:19,145] [INFO] [PASS] Artifact Exists (CSV): track1_bot_first_zeroinline_and_yield_ledger.csv | bytes=1,011,997
[2026-11-28 22:27:19,168] [INFO] [PASS] CSV Exact Row Count: track1_bot_first_zeroinline_and_yield_ledger.csv | actual=6,004, expected=6,004
[2026-11-28 22:27:19,184] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_bot_first_zeroinline_and_yield_ledger.csv | rows=6,004, bad_cells=[]
[2026-11-28 22:27:19,187] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: track1_bot_first_zeroinline_and_yield_ledger.csv | rows=6,004, duplicates=0
[2026-11-28 22:27:19,187] [INFO] [PASS] Artifact Exists (CSV): track1_p19a_1171_reviewed_repos_szz_ledger.csv | bytes=5,009,850
[2026-11-28 22:27:19,270] [INFO] [PASS] CSV Exact Row Count: track1_p19a_1171_reviewed_repos_szz_ledger.csv | actual=14,346, expected=14,346
[2026-11-28 22:27:19,311] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_p19a_1171_reviewed_repos_szz_ledger.csv | rows=14,346, bad_cells=[]
[2026-11-28 22:27:19,317] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: track1_p19a_1171_reviewed_repos_szz_ledger.csv | rows=14,346, duplicates=0
[2026-11-28 22:27:19,317] [INFO] [PASS] Artifact Exists (CSV): track1_p19b_line_level_git_blame_n1000_ledger.csv | bytes=472,294
[2026-11-28 22:27:19,322] [INFO] [PASS] CSV Exact Row Count: track1_p19b_line_level_git_blame_n1000_ledger.csv | actual=1,117, expected=1,117
[2026-11-28 22:27:19,324] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_p19b_line_level_git_blame_n1000_ledger.csv | rows=1,117, bad_cells=[]
[2026-11-28 22:27:19,325] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: track1_p19b_line_level_git_blame_n1000_ledger.csv | rows=1,117, duplicates=0
[2026-11-28 22:27:19,325] [INFO] [PASS] Artifact Exists (CSV): track1_tse_sast_expanded_szz_log.csv | bytes=124,270
[2026-11-28 22:27:19,327] [INFO] [PASS] CSV Exact Row Count: track1_tse_sast_expanded_szz_log.csv | actual=652, expected=652
[2026-11-28 22:27:19,328] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_tse_sast_expanded_szz_log.csv | rows=652, bad_cells=[]
[2026-11-28 22:27:19,328] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: track1_tse_sast_expanded_szz_log.csv | rows=652, duplicates=0
[2026-11-28 22:27:19,328] [INFO] [PASS] Artifact Exists (CSV): track1_tse_bot_first_causal_audit_log.csv | bytes=3,226
[2026-11-28 22:27:19,328] [INFO] [PASS] CSV Exact Row Count: track1_tse_bot_first_causal_audit_log.csv | actual=18, expected=18
[2026-11-28 22:27:19,328] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_tse_bot_first_causal_audit_log.csv | rows=18, bad_cells=[]
[2026-11-28 22:27:19,328] [INFO] [PASS] Artifact Exists (CSV): track1_tse_multivariable_regression_log.csv | bytes=3,607
[2026-11-28 22:27:19,329] [INFO] [PASS] CSV Exact Row Count: track1_tse_multivariable_regression_log.csv | actual=31, expected=31
[2026-11-28 22:27:19,329] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_tse_multivariable_regression_log.csv | rows=31, bad_cells=[]
[2026-11-28 22:27:19,329] [INFO] [PASS] Artifact Exists (CSV): track1_rii_ablation_comparison.csv | bytes=5,397
[2026-11-28 22:27:19,329] [INFO] [PASS] CSV Exact Row Count: track1_rii_ablation_comparison.csv | actual=10, expected=10
[2026-11-28 22:27:19,329] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_rii_ablation_comparison.csv | rows=10, bad_cells=[]
[2026-11-28 22:27:19,329] [INFO] [PASS] Artifact Exists (CSV): track1_p19c_jev_nov28_szz_ledger.csv | bytes=1,152,553
[2026-11-28 22:27:19,345] [INFO] [PASS] CSV Exact Row Count: track1_p19c_jev_nov28_szz_ledger.csv | actual=4,058, expected=4,058
[2026-11-28 22:27:19,352] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_p19c_jev_nov28_szz_ledger.csv | rows=4,058, bad_cells=[]
[2026-11-28 22:27:19,353] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: track1_p19c_jev_nov28_szz_ledger.csv | rows=4,058, duplicates=0
[2026-11-28 22:27:19,353] [INFO] [PASS] Artifact Exists (CSV): track1_p19c_jev_nov28_subregime_power_log.csv | bytes=1,458
[2026-11-28 22:27:19,353] [INFO] [PASS] CSV Exact Row Count: track1_p19c_jev_nov28_subregime_power_log.csv | actual=4, expected=4
[2026-11-28 22:27:19,353] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): track1_p19c_jev_nov28_subregime_power_log.csv | rows=4, bad_cells=[]
[2026-11-28 22:27:19,353] [INFO] [PASS] Artifact Exists (CSV): code_review_bench_15tools_log.csv | bytes=1,924
[2026-11-28 22:27:19,353] [INFO] [PASS] CSV Exact Row Count: code_review_bench_15tools_log.csv | actual=34, expected=34
[2026-11-28 22:27:19,353] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): code_review_bench_15tools_log.csv | rows=34, bad_cells=[]
[2026-11-28 22:27:19,353] [INFO] [PASS] Artifact Exists (CSV): human_veto_overrides_and_dismissals_log.csv | bytes=48,386
[2026-11-28 22:27:19,354] [INFO] [PASS] CSV Exact Row Count: human_veto_overrides_and_dismissals_log.csv | actual=250, expected=250
[2026-11-28 22:27:19,355] [INFO] [PASS] CSV Numerical Hygiene (0 NaN/Inf): human_veto_overrides_and_dismissals_log.csv | rows=250, bad_cells=[]
[2026-11-28 22:27:19,355] [INFO] [PASS] CSV Zero Duplicate (repo, pr_number) Keys: human_veto_overrides_and_dismissals_log.csv | rows=250, duplicates=0
[2026-11-28 22:27:19,355] [INFO] [PASS] Artifact Exists: export_checksum_manifest.json | export_checksum_manifest.json
[2026-11-28 22:27:19,355] [INFO] 
>>> PART 2: INDEPENDENT PILLAR 1, 2 & 3 CSV-TO-JSON RECOMPUTATIONS <<<
[2026-11-28 22:27:19,363] [INFO] [PASS] Pillar 1 (CSV Recompute): Bot_First first_rev_cr = 4.67% (60/1,284) | csv=60/1284 (4.67%)
[2026-11-28 22:27:19,364] [INFO] [PASS] Pillar 1 (CSV Recompute): Human_First first_rev_cr = 14.03% (55/392) | csv=55/392 (14.03%)
[2026-11-28 22:27:19,364] [INFO] [PASS] Pillar 1 (CSV Recompute): No_Tier1_Bot first_rev_cr = 13.96% (604/4,328) | csv=604/4328 (13.96%)
[2026-11-28 22:27:19,364] [INFO] [PASS] Pillar 1 (CSV Recompute): ZeroInline first_rev_cr = 4.58% (35/765) | csv=35/765 (4.58%)
[2026-11-28 22:27:19,364] [INFO] [PASS] Pillar 1 (CSV Recompute): WithInline first_rev_cr = 4.82% (25/519) | csv=25/519 (4.82%)
[2026-11-28 22:27:19,364] [INFO] [PASS] Pillar 1 (CSV Recompute): ZeroInline & ZeroCommit first_rev_cr = 4.33% (20/462) | csv=20/462 (4.33%)
[2026-11-28 22:27:19,372] [INFO] [PASS] Pillar 1 (Stats Recompute): Bot_First Wilson 95% CI & Fisher p vs Human_First | ci95=[3.65, 5.97], fisher_p=3.560e-09
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (MH Recompute): Bot_First vs Human_First 85-repo OR_MH = 0.2385 | strata=85, or_mh=0.2385, p=2.88e-04
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (MH Recompute): ZeroInline vs Human_First 61-repo OR_MH = 0.2716 | strata=61, or_mh=0.2716, p=0.0063
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (MH Recompute): ZeroInline vs No_Tier1_Bot 107-repo OR_MH = 0.3631 | strata=107, or_mh=0.3631, p=7.84e-04
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (MH Recompute): ZeroInline & ZeroCommit vs No_Tier1_Bot 93-repo OR_MH = 0.3300 | strata=93, or_mh=0.33, p=0.0016
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (MH Recompute): Two-Way Temporal Placebo Human_First vs No_Tier1_Bot null (OR_MH = 1.3098) | strata=100, or_mh=1.3098, p=0.3373
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (JSON): Copilot within-repo suppression OR_MH = 0.1682 (94 repos) | copilot_or_mh=0.1682 (strata=94)
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1 (JSON): Pre-treatment logistic OR = 0.4080 & no-summon OR = 0.4984 (ref=Devin) | or_full=0.408, or_nosum=0.4984
[2026-11-28 22:27:19,381] [INFO] [PASS] Pillar 1C (JSON): 1,066 / 1,171 accessible clones (91.03%) & 198 / 214 shared contrast (92.52%) | clones=1066/1171, shared=198/214
[2026-11-28 22:27:19,387] [INFO] [PASS] Pillar 1C (CSV Recompute): 9,316 linked, 9,257 u30, 5,804 cold u30, 4,229 dedup Human_Baseline | linked=9316, u30=9257, cold=5804, hb=4229
[2026-11-28 22:27:19,389] [INFO] [PASS] Pillar 1C (CSV Recompute): Curated Y_escaped_bug_30d N = 4,945 across 981 repos | n=4945, repos=981
[2026-11-28 22:27:19,390] [INFO] [PASS] Pillar 1C (CSV Recompute): 1_Bot_First Y_escaped_bug_30d = 31.84% | csv=341/1071 (31.84%)
[2026-11-28 22:27:19,390] [INFO] [PASS] Pillar 1C (CSV Recompute): 2_Human_First Y_escaped_bug_30d = 34.41% | csv=117/340 (34.41%)
[2026-11-28 22:27:19,391] [INFO] [PASS] Pillar 1C (CSV Recompute): 3_No_Tier1_Bot Y_escaped_bug_30d = 24.76% | csv=875/3534 (24.76%)
[2026-11-28 22:27:19,397] [INFO] [PASS] Pillar 1C (MH Recompute): Bot_First vs No_Bot Y_escaped OR_MH = 1.5441, ZeroInline vs HF = 0.9578, Cold = 1.0294 | bf_vs_nb=1.5441, zi_vs_hf=0.9578, cold=1.0294
[2026-11-28 22:27:19,401] [INFO] [PASS] Pillar 2A (CSV Recompute): 5-arm u30 SZZ census N = 9,197 (815 repos; 5,764 cold-file) | n=9197, repos=815, cold=5764
[2026-11-28 22:27:19,402] [INFO] [PASS] Pillar 2A (CSV Recompute): Agent+SilentOrSelfMerge raw 30d SZZ = 46.72% | csv=805/1723 (46.72%)
[2026-11-28 22:27:19,403] [INFO] [PASS] Pillar 2A (CSV Recompute): Agent+HumanOnly raw 30d SZZ = 34.34% | csv=875/2548 (34.34%)
[2026-11-28 22:27:19,404] [INFO] [PASS] Pillar 2A (CSV Recompute): Agent+ProseBot+Human raw 30d SZZ = 40.39% | csv=435/1077 (40.39%)
[2026-11-28 22:27:19,405] [INFO] [PASS] Pillar 2A (CSV Recompute): Agent+BotOnly raw 30d SZZ = 36.63% | csv=252/688 (36.63%)
[2026-11-28 22:27:19,406] [INFO] [PASS] Pillar 2A (CSV Recompute): Human_Baseline raw 30d SZZ = 41.79% | csv=1321/3161 (41.79%)
[2026-11-28 22:27:19,409] [INFO] [PASS] Pillar 2A (MH Recompute): Silent vs HumanOnly 140-repo MH reversal OR_MH = 0.7037 | strata=140, or_mh=0.7037, p=0.0107
[2026-11-28 22:27:19,409] [INFO] [PASS] Pillar 2A (JSON): Multivariable null SilentOrSelfMerge All OR=1.0222, ProseBot OR=1.0182, Cold OR=0.9187, Cold Cox HR=0.9873 | or_all=1.0222, prose=1.0182, or_cold=0.9187, hr_cold=0.9873
[2026-11-28 22:27:19,409] [INFO] [PASS] Pillar 2B (CSV Recompute): N = 980 verifiable review-arm strict = 30.82% (302/980), ±5L = 50.10% (491/980) | strict=302/980, sp=491/980
[2026-11-28 22:27:19,409] [INFO] [PASS] Pillar 2B (CSV Recompute): N = 605 verifiable arrival-order strict = 30.74% (186/605), ±5L = 49.26% (298/605) | strict=186/605, sp=298/605
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2B (Stats Recompute): 4-arm strict chi2 = 0.9844 (p = 0.8050) | chi2=0.9844, p=0.8050
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2B (TOST Recompute): All 6 review-arm pairs pass ±15 pp equivalence (p <= 0.0225) & 3/3 strict pass ±10 pp (p <= 0.0361) | tost15_strict_max=0.0014, tost15_sp_max=0.0225, tost10_strict_max=0.0361
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2C (CSV Recompute): 58 SAST clones, 139 SAST u30 (51.08%) vs 510 controls (31.76%) | repos=58, sast=139 (51.08%), ctrl=510 (31.76%)
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2C (JSON): Pre-merge warning actionability (21.68% non-SAST ignore vs 94.67% SAST resolution) & 108 veto overrides | sast_total_repos=72
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2C (CSV+JSON): Composite risk index retired (RETIRE_RII_USE_COVARIATES; B9 CV AUC=0.7957 > B6=0.7595) | rec=RETIRE_RII_USE_COVARIATES, b9_cv_auc=0.7957
[2026-11-28 22:27:19,411] [INFO] [PASS] Pillar 2C (JSON+CSV): CodeReviewBench 1,135 online PRs / 15 tools (24.00% accurate vs 98.67% actionable) | online_prs=1135, tools=15
[2026-11-28 22:27:19,412] [INFO] [PASS] Pillar 3 (CSV Recompute): 0 Overdrafter rows, 439 Jev-signaled SZZ PRs, 75 active-30d Jev PRs (58 cold) | overdrafter=0, jev_linked=439, active_30d=75, cold=58
[2026-11-28 22:27:19,412] [INFO] [PASS] Pillar 3 (CSV+JSON): Nov-28 10,147 PRs / 218 repos / 237 GHArchive hrs; Histogram 100%-powered null (97.73% vs 98.47%) | hist=97.73% vs 98.47%, sentry_q=0.1747
[2026-11-28 22:27:19,413] [INFO] 
>>> PART 3: CRYPTOGRAPHIC SHA-256 MANIFEST VERIFICATION (27 ARTIFACTS) <<<
[2026-11-28 22:27:19,413] [INFO] [PASS] Export Manifest Scope & Count: scope='track1_option1', total_artifacts=27 | scope=track1_option1, count=27
[2026-11-28 22:27:19,414] [INFO] [PASS] SHA-256 Verified: jev_vs_prose_tollgate_results.json | bytes=24,343, sha256=84abe0d03d17cb82
[2026-11-28 22:27:19,414] [INFO] [PASS] SHA-256 Verified: msr_aidev_results.json | bytes=20,170, sha256=a5a6ef0874d3d19a
[2026-11-28 22:27:19,414] [INFO] [PASS] SHA-256 Verified: open_vectors_rv01_rv10_results.json | bytes=49,334, sha256=014dcb5e146b27dd
[2026-11-28 22:27:19,414] [INFO] [PASS] SHA-256 Verified: raw_patch_and_sociotechnical_results.json | bytes=26,246, sha256=f7eb1cd297f34119
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_causal_mechanism_yield_results.json | bytes=326,403, sha256=9a63db024278a85a
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_p19a_1171_census_szz_results.json | bytes=149,756, sha256=307fb86d467e18c1
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_p19b_line_blame_n1000_results.json | bytes=26,311, sha256=097c45a50c934fe9
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_p19c_jev_nov28_refresh_results.json | bytes=66,193, sha256=b7013cc2903d9347
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_rii_ablation_and_corpus_audit.json | bytes=85,788, sha256=4a4ca69928274079
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: track1_tse_hardening_results.json | bytes=71,015, sha256=229cd8256b87b9c8
[2026-11-28 22:27:19,415] [INFO] [PASS] SHA-256 Verified: TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md | bytes=20,824, sha256=0a9452fd464319ee
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md | bytes=11,139, sha256=293e202bd88a6c0d
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: TRACK1_P19B_LINE_BLAME_N1000_REPORT.md | bytes=7,444, sha256=924af4eb1bde2980
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md | bytes=8,455, sha256=9b59afa0a7aa92be
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md | bytes=14,423, sha256=9828259c514a8639
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: TRACK1_TSE_HARDENING_REPORT.md | bytes=10,250, sha256=dfe600119d4acd32
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: data_tables/code_review_bench_15tools_log.csv | bytes=1,924, sha256=78cccfb40e35bc03
[2026-11-28 22:27:19,416] [INFO] [PASS] SHA-256 Verified: data_tables/human_veto_overrides_and_dismissals_log.csv | bytes=48,386, sha256=fcfbfd02dc5fb947
[2026-11-28 22:27:19,417] [INFO] [PASS] SHA-256 Verified: data_tables/track1_bot_first_zeroinline_and_yield_ledger.csv | bytes=1,011,997, sha256=183d797a2f55d6a4
[2026-11-28 22:27:19,423] [INFO] [PASS] SHA-256 Verified: data_tables/track1_p19a_1171_reviewed_repos_szz_ledger.csv | bytes=5,009,850, sha256=23aa997b6adf6797
[2026-11-28 22:27:19,423] [INFO] [PASS] SHA-256 Verified: data_tables/track1_p19b_line_level_git_blame_n1000_ledger.csv | bytes=472,294, sha256=7f113348b0c8ffaf
[2026-11-28 22:27:19,423] [INFO] [PASS] SHA-256 Verified: data_tables/track1_p19c_jev_nov28_subregime_power_log.csv | bytes=1,458, sha256=57c8af46a8f88c8a
[2026-11-28 22:27:19,425] [INFO] [PASS] SHA-256 Verified: data_tables/track1_p19c_jev_nov28_szz_ledger.csv | bytes=1,152,553, sha256=1a3a4e5a2bec6a34
[2026-11-28 22:27:19,425] [INFO] [PASS] SHA-256 Verified: data_tables/track1_rii_ablation_comparison.csv | bytes=5,397, sha256=2b703a772687fbde
[2026-11-28 22:27:19,425] [INFO] [PASS] SHA-256 Verified: data_tables/track1_tse_bot_first_causal_audit_log.csv | bytes=3,226, sha256=29cbf5ac105dce00
[2026-11-28 22:27:19,425] [INFO] [PASS] SHA-256 Verified: data_tables/track1_tse_multivariable_regression_log.csv | bytes=3,607, sha256=de363027f25e36d0
[2026-11-28 22:27:19,425] [INFO] [PASS] SHA-256 Verified: data_tables/track1_tse_sast_expanded_szz_log.csv | bytes=124,270, sha256=1c55d31ec1b26c52
[2026-11-28 22:27:19,425] [INFO] 
>>> PART 4: STATIC AST ZERO-FABRICATION & ZERO-LEAKAGE BOUNDARY SCAN <<<
[2026-11-28 22:27:19,633] [INFO] [PASS] Zero-Fabrication AST Scan across all 21 Python files | python_files=21, violations=[]
[2026-11-28 22:27:19,989] [INFO] [PASS] Exhaustive Zero-Leakage Scan across 61 tracked files | scanned=61, leaks=[]
[2026-11-28 22:27:19,989] [INFO] 
================================================================================
[2026-11-28 22:27:19,989] [INFO] TRACK-1 CHALLENGE SUMMARY: 135 / 135 PASSED | 0 FAILED | VERDICT: APPROVE
[2026-11-28 22:27:19,989] [INFO] ================================================================================
[2026-11-28 22:27:19,989] [INFO] Wrote verification certificate to <cleanroom>/reviewing-after-the-bot-replication-v1.0.0/replication/VERIFICATION_REPORT.md
================================================================================
MASTER VERIFICATION SUITE: REVIEWING-AFTER-THE-BOT (ZENODO v1.0.0)
Zero-Fabrication Rigor: 100% Grounded in Observable Repository Telemetry
================================================================================

==========================================================================================================
REVIEWING-AFTER-THE-BOT CANONICAL ARTIFACTS MANIFEST (27 FILES)
==========================================================================================================
Artifact Path                                                      | Rows / Lines    | Size       | Status  
----------------------------------------------------------------------------------------------------------
replication/results/data_tables/code_review_bench_15tools_log.csv  |      34 rows    |     1.9 KB | VERIFIED
replication/results/data_tables/human_veto_overrides_and_dismissals_log.csv |     250 rows    |    47.3 KB | VERIFIED
replication/results/data_tables/track1_bot_first_zeroinline_and_yield_ledger.csv |   6,004 rows    |   988.3 KB | VERIFIED
replication/results/data_tables/track1_p19a_1171_reviewed_repos_szz_ledger.csv |  14,346 rows    |  4892.4 KB | VERIFIED
replication/results/data_tables/track1_p19b_line_level_git_blame_n1000_ledger.csv |   1,117 rows    |   461.2 KB | VERIFIED
replication/results/data_tables/track1_p19c_jev_nov28_subregime_power_log.csv |       4 rows    |     1.4 KB | VERIFIED
replication/results/data_tables/track1_p19c_jev_nov28_szz_ledger.csv |   4,058 rows    |  1125.5 KB | VERIFIED
replication/results/data_tables/track1_rii_ablation_comparison.csv |      10 rows    |     5.3 KB | VERIFIED
replication/results/data_tables/track1_tse_bot_first_causal_audit_log.csv |      18 rows    |     3.2 KB | VERIFIED
replication/results/data_tables/track1_tse_multivariable_regression_log.csv |      31 rows    |     3.5 KB | VERIFIED
replication/results/data_tables/track1_tse_sast_expanded_szz_log.csv |     652 rows    |   121.4 KB | VERIFIED
replication/results/TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md        |     186 lines   |    20.3 KB | VERIFIED
replication/results/TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md          |     129 lines   |    10.9 KB | VERIFIED
replication/results/TRACK1_P19B_LINE_BLAME_N1000_REPORT.md         |      81 lines   |     7.3 KB | VERIFIED
replication/results/TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md        |      92 lines   |     8.3 KB | VERIFIED
replication/results/TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md |     104 lines   |    14.1 KB | VERIFIED
replication/results/TRACK1_TSE_HARDENING_REPORT.md                 |     104 lines   |    10.0 KB | VERIFIED
replication/results/jev_vs_prose_tollgate_results.json             |     858 lines   |    23.8 KB | VERIFIED
replication/results/msr_aidev_results.json                         |     661 lines   |    19.7 KB | VERIFIED
replication/results/open_vectors_rv01_rv10_results.json            |   1,379 lines   |    48.2 KB | VERIFIED
replication/results/raw_patch_and_sociotechnical_results.json      |     713 lines   |    25.6 KB | VERIFIED
replication/results/track1_causal_mechanism_yield_results.json     |  11,590 lines   |   318.8 KB | VERIFIED
replication/results/track1_p19a_1171_census_szz_results.json       |   5,053 lines   |   146.2 KB | VERIFIED
replication/results/track1_p19b_line_blame_n1000_results.json      |     810 lines   |    25.7 KB | VERIFIED
replication/results/track1_p19c_jev_nov28_refresh_results.json     |   2,095 lines   |    64.6 KB | VERIFIED
replication/results/track1_rii_ablation_and_corpus_audit.json      |   2,392 lines   |    83.8 KB | VERIFIED
replication/results/track1_tse_hardening_results.json              |   2,603 lines   |    69.4 KB | VERIFIED
==========================================================================================================

================================================================================
VERIFICATION COMPLETE: ALL TRACK-1 ASSERTIONS, SHA-256 HASHES & ZERO-LEAKAGE CHECKS PASSED
Total Execution Time: 1.95 seconds
================================================================================
```

---

## 4. Figure Regeneration Output (`4 / 4` 300-DPI PNGs)

```text
Using verified results directory: <cleanroom>/reviewing-after-the-bot-replication-v1.0.0/replication/results
[OK] fig1_anchoring_mechanism.png: 4113x1928 px (300 DPI), 465.2 KB
[OK] fig2_census_szz_and_simpson.png: 4629x1903 px (300 DPI), 453.6 KB
[OK] fig3_blame_tost_and_sast.png: 4756x1957 px (300 DPI), 574.3 KB
[OK] fig4_covariate_ablation_and_jev.png: 3853x1925 px (300 DPI), 593.5 KB
Figures-only mode complete.
```
