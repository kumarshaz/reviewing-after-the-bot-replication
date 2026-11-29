---
title: "SSRN Working Paper & Zenodo v1.0.0 Release and Submission Runbook"
intent: "Exact step-by-step release checklist for publishing Zenodo v1.0.0 (DOI 10.5281/zenodo.24641064), submitting the Working Paper PDF to SSRN with pre-verified metadata and Elsevier AI disclosure, and cross-linking both records."
type: "reference"
status: "active"
last_updated: "2026-11-28"
---

# SSRN Working Paper & Zenodo `v1.0.0` Submission Guide

Zenodo `v1.0.0` DOI **`10.5281/zenodo.24641064`** ([`https://zenodo.org/records/24641064`](https://zenodo.org/records/24641064)) and SSRN Working Paper Draft / Abstract ID **`7766039`** ([`https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039)) are bound across `CITATION.cff`, `.zenodo.json`, `README.md`, `paper/README.md`, and `replication/REPLICATION_EVIDENCE_v1.0.0.md`.

---

## Step 1: Publish Zenodo `v1.0.0` (`10.5281/zenodo.24641064`)

1. Open your Zenodo deposit reserved for DOI **`10.5281/zenodo.24641064`** (ORCID `0009-0001-2864-4241`).
2. Upload **`dist/reviewing-after-the-bot-replication-v1.0.0.zip`** (and optionally `paper/Reviewing_After_the_Bot_SSRN_Working_Paper.pdf` as an accompanying PDF preview).
3. Confirm Title, Creator (`Kumar, Shashi Nath`, ORCID `0009-0001-2864-4241`), Version `1.0.0`, Publication Date `2026-11-28`, and Related Identifiers match `.zenodo.json`.
4. Click **Publish** to activate `https://doi.org/10.5281/zenodo.24641064`, and push the tagged `v1.0.0` commit to GitHub (`git push origin main --tags`).

---

## Step 2: Upload Working Paper PDF to SSRN

1. Sign in to [SSRN](https://hq.ssrn.com) and create a new working-paper submission.
2. Upload **`paper/Reviewing_After_the_Bot_SSRN_Working_Paper.pdf`**.
3. Enter the exact pre-verified SSRN submission metadata below (matching Page 1 of the PDF verbatim):

- **Title:**
  `Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects`
- **Author & Affiliation:**
  `Shashi Nath Kumar` · `Independent Researcher` · ORCID: `0009-0001-2864-4241`
- **Date Written:** `November 28, 2026`
- **SSRN Abstract (250 words + Elsevier AI disclosure line):**
  > Software engineering teams increasingly deploy automated AI code-review bots on pull requests before human maintainers inspect the diff, assuming an automated first pass catches defects early without degrading human oversight. I test this assumption across 51,436 deduplicated primary pull requests (`AIDev`, a November 28, 2026 refresh of `TypeSafe Jev`, and `CodeReviewBench`), 1,066 bare-git repository clones (`91.03%` of all 1,171 human-reviewed `AIDev` repositories), 980 bounded line-level `git blame` audits, and 58 static-security-analysis repository clones. Conditioning on 6,004 human-reviewed `AIDev` pull requests, AI-first bot arrival reduces first-human `CHANGES_REQUESTED` vetoes 3.00x (`4.67%` vs. `14.03%`; within-repo OR_MH = 0.24, *q* = 1.34e-3; logistic OR = 0.41, *q* = 6.86e-4), while a two-way temporal placebo (`Human-First` vs. `Bot-Free` across 100 shared repositories) confirms zero suppression (OR_MH = 1.31, *p* = 0.337). Benign defect absorption fails two independent tests: summary-only bot reviews with zero inline comments and zero interim fix commits (`N` = 462) still show `4.33%` human vetoes (OR_MH = 0.33, *q* = 4.22e-3), and across 4,945 calendar-eligible pull requests (981 repositories), PR-level 30-day escaped-bug rates show zero protective reduction (cold-file OR_MH = 1.03, *p* = 0.926). Further, across 9,197 pull requests (815 repositories), a Double Simpson's paradox collapses raw `+12.38` pp self-merge SZZ gaps to null (OR = 1.02, *p* = 0.779), formal TOST equivalence confirms uniform line-level `git blame` precision (`30.82%` strict, `±15` pp *p* <= 0.0225), five-fold CV retires heuristic composite risk indices (AUC = 0.7957 vs. 0.7595, *p* = 0.0011), and wild `TypeSafe Jev` deployment (`N` = 10,147 PRs) shows `4.20x-10.09x` compression at USD 0.0262/PR alongside 100%-powered non-deterrence of non-blocking advisory risk banners (`98.47%` vs. `97.73%`, `N` = 263).
  >
  > Replication Dataset DOI: https://doi.org/10.5281/zenodo.24641064. Generative AI Disclosure: During the preparation of this work, the author used AI coding and research-assistant tooling under direct human supervision for pipeline orchestration, statistical audit cross-checking, figure formatting, and copy-editing; the author verified every deterministic output against raw repository telemetry and takes full responsibility for the content of the publication.
- **Keywords:**
  `AI code review; automation bias; review-order anchoring; pull request governance; SZZ defect attribution; Simpson's paradox; static security analysis; typed decision models; empirical software engineering`
- **JEL Classifications:** `C81`, `L86`, `O33` (Software & Information Technology; Empirical Methodology)
- **SSRN eJournals / Subject Networks:** Software Engineering, Computer Science, Information Systems & Management, Technology & Innovation Management.

---

## Step 3: Cross-Link SSRN Abstract ID `7766039` Back to Zenodo

Once SSRN clears screening for **`https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039`**:

1. Open the published Zenodo deposit `10.5281/zenodo.24641064` ([`https://zenodo.org/records/24641064`](https://zenodo.org/records/24641064)) → click **Edit**.
2. Under **Related identifiers**, add `https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039` with relation **`isCitedBy`** (Resource type: *Working paper*).
3. Publish the Zenodo metadata update (updating metadata does not alter the dataset archive checksum or mint a new file version).

---

## Optional: Rebuilding PDF & Archive Locally

```bash
python3 replication/scripts/02_generate_figures_and_pdf.py
python3 replication/run_replication.py --write-report
git archive --format=zip --prefix=reviewing-after-the-bot-replication-v1.0.0/ -o dist/reviewing-after-the-bot-replication-v1.0.0.zip HEAD
```
