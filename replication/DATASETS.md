---
title: "Dataset Inventory, Upstream DOIs & Enrichment Schemas"
intent: "Documents upstream persistent identifiers, zero-redistribution legal hygiene, exact primary corpus boundaries (51,436 distinct PRs), and derived enrichment ledger schemas."
type: "reference"
status: "active"
last_updated: "2026-11-28"
---

# Dataset Inventory, Upstream Provenance & Schema Specifications

All empirical results in this repository are grounded strictly in genuine public GitHub repository telemetry across **`51,436` distinct primary pull requests** (**`51,440` tool-PR evaluations**), **`1,066 / 1,171` (`91.03%`)** reviewed `AIDev` bare-git clones, **`1,117`** bounded line-level `git blame` audited PRs, **`58 / 72`** SAST bare-git clones, and **`33`** Nov-28 `TypeSafe Jev` bare-git clones, with zero synthetic data or paid API calls.

---

## 1. Zero Upstream Redistribution & Primary Corpus Accounting

Raw upstream Parquet/JSON.GZ files and `.git` bare clones are **never redistributed** in this package. Instead, [`results/data_tables/`](results/data_tables/) provides derived enrichment CSV ledgers keyed by `(repo_full_name, pr_number, merge_commit_sha, fixing_commit_shas)` alongside [`datasets_manifest.toml`](datasets_manifest.toml) and [`scripts/00_fetch_datasets.py`](scripts/00_fetch_datasets.py).

| Primary Corpus | Upstream Persistent Identifier / Source | Deduplicated Scale | Analytical Role in This Study |
| :--- | :--- | :--- | :--- |
| **`AIDev` Curated Benchmark** | Zenodo [`10.5281/zenodo.16899501`](https://doi.org/10.5281/zenodo.16899501) · HF `hao-li/AIDev` (Li, Zhang, & Hassan, MSR 2026) | `33,596` coding-agent PRs + `6,618` human baseline PRs $-$ `56` `(repo, PR)` overlaps = **`40,158` unique PRs** across `2,807` repos ($\ge 100$ stars) | Curated human-reviewed PRs (`N = 6,004`: `1,284` Bot-First, `392` Human-First, `4,328` Bot-Free); `1,171`-repo reviewed census (`1,066` clones); Double Simpson's Paradox SZZ (`N = 9,197` / `815` repos); `N = 1,138` active-repo covariate ablation; `20,586` inline patch reviews; `58 / 72` SAST clones. |
| **`TypeSafe Jev` Wild Adopter Stream** | `data.gharchive.org` (through `2026-11-28`, `237/237` hourly slices) + `33` public GitHub bare clones | **`10,147` mined PRs** across `218` adopter repos (`0` overlap with `AIDev`; `538` Jev-signaled PRs; `4,058` linked merged PRs across `29` clones) | Compact structured decision-model compression (`4.20x–10.09x`, `$0.0262/PR`), `100.0%`-powered advisory risk-histogram non-deterrence (`N = 263`), Sentry exploratory merge attenuation (`-18.89 pp, q = 0.1747`), and Nov-28 active-30d SZZ (`N = 75` Jev PRs). |
| **`CodeReviewBench` (15 Bots + Audits)** | `arXiv:2611.26942` · HF `code-review-bench/code-review-bench` (Zhang et al., 2026) | **`1,135` online tool-PR evaluations across `1,131` distinct PR URLs** (`0` `AIDev` overlap, `15` bots) + `150` Task-2 expert human audits (`120` URLs) | Multi-tool precision/recall/F1 diff-size decay (`0.7214` small $\to$ `0.4065` XL) and Plausibility Trap factual-accuracy benchmark (`98.67%` actionable, `92.00%` relevant, `24.00%` factually accurate). |
| **Primary Corpus Total** | — | **`51,436` distinct primary PRs** (`51,440` tool-PR evaluations) | Strictly deduplicated primary analytical denominator. |

### Supporting Macro-Context Corpora (Separated From Primary `N`)

- **`AgenticFlict`** (Zenodo `10.5281/zenodo.15783294`): `105,533` evaluated PRs used solely as macro blast-radius scaling check ($\beta = 0.4497 < 1$ falsifying superlinear conflict blowup).
- **`GitHub-Agentic-PR-Dataset`** (HF `mabujadallah/GitHub-Agentic-PR-Dataset`): `334,039` PRs / `49,042` test evaluations used solely as macro file-count context (`40.42` vs. `5.83` files).
- **`CodeReviewer`** (DOI `10.1145/3540250.3549112`): `11,013` pre-LLM human reviews (`116.1` mean comment chars) used solely as historical baseline.
- **`CodeRabbit` YAML Configs** (Zenodo `10.5281/zenodo.21878471`): `345` `.coderabbit.yaml` configuration files used solely for cross-sectional deterministic-tool binding context. *(The longitudinal practitioner PR study on CodeRabbit OSS is separate companion work archived at Zenodo [`10.5281/zenodo.24452362`](https://doi.org/10.5281/zenodo.24452362) / SSRN [`7742641`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7742641).)*
- **`GHArchive` (`2025-07-15-15`)**: `164,140` events (`6,185` PR decisions) used solely as 1-hour global bot-only approval skew check (`97.16%`).
- **`SWE-PRBench` (`350` PRs) & `GitInject` (`19` scenarios)**: Offline sanity checks for historical bot hallucination (`4.0%`) and static invariant regex recall (`10/11`).

---

## 2. Methodological Data Disclosures

1. **Purified 38-Bot Catalog (`pipeline/config/bot_catalog.py`):** Distinguishes `38` verified review/SAST bots from coding-agent author accounts (`Copilot`, `copilot-swe-agent[bot]`), CI/dependency bots, and `graphite-app[bot]` general PR banners. Inline Copilot comments in `AIDev` (`pr_review_comments_v2.parquet` recording `rc.user = 'Copilot'`) are matched via parent `pr_reviews.parquet` (`r.user = 'copilot-pull-request-reviewer[bot]'`) so inline counts are exact.
2. **Non-Jev Merge-Gate Stripping:** `78` non-Jev `optomachina/Overdrafter` merge-gate banners are excluded from all `TypeSafe Jev` tables (`0` `Overdrafter` rows in `track1_p19c_jev_nov28_szz_ledger.csv`).
3. **Revert-Safe & Chronological-30d SZZ:** Bare-git SZZ excludes self-reverts, restricts `Y_escaped_bug_30d` to calendar-eligible PRs (`repo_max_commit_utc >= pr_created_at + 30d`), separates cold files (`pre_pr_30d_hotspot_fixes == 0`), and enforces chronological `0–30d` fixing SHAs (`fshas[:3]`) during bounded `git blame` verification.
