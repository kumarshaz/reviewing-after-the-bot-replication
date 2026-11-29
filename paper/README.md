---
title: "Manuscript Registry & Publication Assets: Reviewing After the Bot"
intent: "Index of the SSRN Working Paper PDF, clean Markdown manuscript source, four publication figures, open-science release runbook, and replication verification certificate."
type: "reference"
status: "active"
last_updated: "2026-11-28"
---

# Reviewing After the Bot: Working Paper & Publication Assets

- **[`Reviewing_After_the_Bot_SSRN_Working_Paper.pdf`](Reviewing_After_the_Bot_SSRN_Working_Paper.pdf)** *(SSRN Working Paper Draft/Abstract ID [`7766039`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7766039) — Classic Academic US Letter PDF · 4 multi-panel 300-DPI figures, 9 numbered empirical tables, clickable ORCID & Zenodo Dataset DOI [`10.5281/zenodo.24641064`](https://doi.org/10.5281/zenodo.24641064))*
- **[`reviewing_after_the_bot_ssrn_working_paper.md`](reviewing_after_the_bot_ssrn_working_paper.md)** *(Primary Markdown Source — Working Paper)*:  
  *Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses Human Scrutiny Without Reducing Escaped Defects.*
- **[`ssrn_and_zenodo_submission_guide.md`](ssrn_and_zenodo_submission_guide.md)** *(Release Runbook)*:  
  Step-by-step workflow for publishing Zenodo `v1.0.0`, submitting to SSRN, and cross-linking identifiers.

## Publication Figures (`figures/`)

- [`figures/fig1_anchoring_mechanism.png`](figures/fig1_anchoring_mechanism.png) — *Figure 1: Non-Commutative AI-First Review Anchoring and Mechanism Proof*
- [`figures/fig2_census_szz_and_simpson.png`](figures/fig2_census_szz_and_simpson.png) — *Figure 2: Full-Census Escaped-Defect Parity and Double Simpson's Paradox*
- [`figures/fig3_blame_tost_and_sast.png`](figures/fig3_blame_tost_and_sast.png) — *Figure 3: Bounded Line-Level `git blame` Equivalence and SAST Alert Selection*
- [`figures/fig4_covariate_ablation_and_jev.png`](figures/fig4_covariate_ablation_and_jev.png) — *Figure 4: Composite Index Retirement and Wild Typed Decision-Model Outcomes*

## Replication & Companion Cross-Reference

All derived enrichment CSV ledgers, sanitized JSON statistical summaries, bare-git SZZ and `git blame` audit trails, and cryptographic SHA-256 checksums are archived at Zenodo DOI [`10.5281/zenodo.24641064`](https://doi.org/10.5281/zenodo.24641064) and independently verified offline in one command via `python3 replication/run_replication.py --write-report` (see [`../replication/VERIFICATION_REPORT.md`](../replication/VERIFICATION_REPORT.md)).

Companion practitioner study (separate fatigue-myth scope): S. N. Kumar, *"Five Viral Myths of AI Code Review Fatigue—Tested Against 130,000+ Production Pull Requests,"* Zenodo Dataset DOI [`10.5281/zenodo.24452362`](https://doi.org/10.5281/zenodo.24452362) (SSRN Abstract ID `7742641`, under SSRN screening).
