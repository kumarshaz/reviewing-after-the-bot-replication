---
title: "Reviewing After the Bot: Open-Science Verification Runbook"
intent: "Provides step-by-step instructions for 1-command offline verification, optional zero-API raw corpus re-hydration, milestone archiving, and SHA-256 verification of all 27 canonical Track-1 artifacts."
type: "reference"
status: "active"
last_updated: "2026-11-28"
---

# `reviewing-after-the-bot-replication`: Verification Runbook (`replication/`)

This directory houses the self-contained verification runner, standalone Python empirical pipelines (`pipeline/`), `27` SHA-256 verified canonical JSON, Markdown, and CSV enrichment artifacts (`results/`), raw dataset hydration helper (`scripts/00_fetch_datasets.py`), and publication figure/PDF generator (`scripts/02_generate_figures_and_pdf.py`).

---

## 1. Fast 1-Command Offline Verification (`< 10` Seconds)

```bash
python3 replication/run_replication.py --write-report
```

The master orchestrator executes [`scripts/01_challenge_track1_replication.py`](scripts/01_challenge_track1_replication.py) read-only against the `27` checked-in canonical results without requiring raw multi-gigabyte Parquet archives or external API keys:

1. **Artifact Presence, Schema Hygiene & Key Uniqueness (`27` files):** Verifies every canonical JSON (`10`), sanitized audit report (`6`), and derived CSV ledger (`11`) is non-empty, contains zero `NaN`/`Inf` values, matches exact expected row counts (`6,004`, `14,346`, `1,117`, `4,058`, `652`, `250`, etc.), and contains zero duplicate `(repo_full_name, pr_number)` keys.
2. **Independent Pillar 1 / 2 / 3 Statistical Recomputations:** Independently recomputes headline proportions, Wilson 95% confidence intervals, two-sided Fisher exact $p$-values, within-repository Cochran–Mantel–Haenszel odds ratios (`OR_MH`), $\chi^2$ homogeneity, and TOST equivalence checks directly from the exported CSV ledgers and verifies bit-accurate parity with the canonical JSON summaries.
3. **Cryptographic SHA-256 Manifest Verification:** Validates all `27 / 27` artifacts against [`results/export_checksum_manifest.json`](results/export_checksum_manifest.json).
4. **AST Zero-Fabrication & Zero-Leakage Scans:** Parses every Python file under `replication/` via `ast.parse` to ensure zero RNG/mock/synthetic data imports and scans all tracked files for private machine paths or out-of-scope workspace strings.

---

## 2. Optional Raw Public Corpus & Bare-Git Clone Hydration

Raw upstream Parquet tables and bare-git repository clones are not redistributed in this repository (see [`DATASETS.md`](DATASETS.md)). To verify local cache status or re-hydrate upstream corpora directly from public Zenodo, Hugging Face, and GHArchive endpoints without API tokens:

```bash
# Check local scratch/ cache status without downloading
python3 replication/scripts/00_fetch_datasets.py --verify-only

# Download missing public datasets & clone bare-git SZZ repositories (--bare --filter=blob:none)
python3 replication/scripts/00_fetch_datasets.py --all --clone-tier 1
```

To snapshot verified canonical outputs before running any experimental recomputation:

```bash
python3 replication/scripts/archive_results.py --label baseline
```

---

## 3. Verification Certificate

See [`VERIFICATION_REPORT.md`](VERIFICATION_REPORT.md) for the checked-in assertion summary and full `27`-artifact SHA-256 digest ledger.
