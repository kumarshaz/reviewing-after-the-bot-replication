---
title: "Empirical Study Protocol: Reviewing After the Bot"
intent: "Specifies the research questions (RQ1-RQ4), causal review-order identification, Double Simpson's Paradox multivariable controls, bounded line-level git blame TOST equivalence design, SAST selection vs. actionability audit, covariate ablation, and wild TypeSafe Jev protocol."
type: "study-protocol"
status: "active"
last_updated: "2026-11-28"
---

# Empirical Study Protocol: Reviewing After the Bot

This protocol documents the identification strategy, cohort boundaries, statistical procedures, multiple-testing corrections, and validity controls underlying ***"Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects."***

---

## 1. Research Questions & Identification Architecture

| Research Question | Primary Identification Strategy | Key Controls & Falsification Checks |
| :--- | :--- | :--- |
| **RQ1 (Cognitive Review-Order Anchoring & Escaped-Defect Refutation)** | Within-PR temporal arrival ordering on `N = 6,004` curated `AIDev` PRs (`1,284` `Bot_First`, `392` `Human_First`, `4,328` `No_Tier1_Bot`) evaluating unconfounded `first_rev_cr` and `any_cr`. | (1) Within-repo Cochran–Mantel–Haenszel (`85` shared both-order repos; `153` shared vs. Bot-Free); (2) Strictly pre-treatment multivariable logistic regression (`repo_loo_cr_baseline`, `log1p(open_to_human_mins)`, `log1p(pr_body_chars)`, `has_linked_issue`, `has_manual_summon`, `agent`); (3) **Two-way temporal placebo** (`Human_First` vs. `No_Tier1_Bot`, `100` repos); (4) **`ZeroInline` (`N = 765`) & `ZeroInline & ZeroCommit` (`N = 462`)** mechanism isolation; (5) Full-census `1,066 / 1,171`-repo PR-level `Y_escaped_bug_30d` (`N = 4,945` across `981` repos). |
| **RQ2 (Bot Factual Fidelity, Actionability & Gate Bypass)** | Contrast conversational prose-bot factual accuracy (`CodeReviewBench`, `N = 150` expert audits, `1,135` evaluations) and ignored warnings (`AIDev`, `20,586` inline comments) against deterministic static security analysis (`github-advanced-security[bot]`, `58/72` cloned SAST repos). | Separate `94.67%` (`213/225`) pre-merge SAST warning resolution from `51.08%` vs. `31.76%` raw 30d SZZ via `2.06x` diff-size and `1.85x` hotspot selection. Document structural governance bypass (`82.15%` unreviewed closure, `82.28%` Mode I self-merge, `108` veto overrides, `182` CI/instruction edits). |
| **RQ3 (SZZ Confounding, Line-Level `git blame` TOST & Covariate Ablation)** | Full-census 5-arm SZZ regression (`N = 9,197` u30 PRs across `815` repos; `5,764` cold-file) + `N = 1,000` (`980` verifiable review-arm + `605` arrival-order) deterministic `--first-parent` `git blame` audit + `N = 1,138`-repo risk-index ablation. | Multivariable MLE logistic + Cox proportional hazards + size-stratified within-repo MH; formal **Two One-Sided Tests (TOST)** at `±15 pp` and `±10 pp` margins; Meng–Rosenthal–Rubin correlated $\rho$ tests, DeLong correlated ROC-AUC tests, and 5-fold SHA-256 CV Log-Loss/AUC. |
| **RQ4 (Compact Typed Decision Signals vs. Advisory Non-Enforcement)** | Wild GitHub evaluation across `10,147` mined PRs (`218` repos, `237/237` Nov-28 GHArchive hours, `33` bare clones) stratifying by `bot_family` and `author_origin`. | Exact Fisher post-hoc power and 80%-MDE auditing; right-censoring attenuation tracking (`Nov 19 -> Nov 28`); `active_repo_horizon_30d` (`N = 75`) bare-git SZZ with pre-PR hotspot separation. |

---

## 2. Deterministic Statistical & Zero-Fabrication Guarantees

1. **Zero RNG / Zero Simulation:** All subsamples (including `N = 1,000` review-arm and `N = 617` arrival-order `git blame` draws, and 5-fold CV splits) use deterministic SHA-256 hashing over `(repo_full_name, pr_number)` or `repo_full_name`, ensuring 100% bit-reproducibility across platforms.
2. **Exact Inference & Multiple-Testing Control:** All two-proportion contrasts report Wilson 95% score CIs, two-sided Fisher exact $p$-values, asymptotic and exact Fisher power, and Benjamini–Hochberg False Discovery Rate (`BH-FDR`, $q < 0.05$).
3. **Strict Isolation & Transparency:** Every pipeline script emits timestamped logs (`[%(asctime)s] [%(levelname)s]`) and produces traceable CSV ledgers preserving GitHub repository names, PR numbers, and commit SHAs.
