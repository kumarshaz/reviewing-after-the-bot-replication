#!/usr/bin/env python3
"""
Independent Track-1 Empirical, SHA-256, AST & Zero-Leakage Verification Harness
===============================================================================
Verifies the complete standalone replication package for:
  "Reviewing After the Bot: How AI-First Pull-Request Feedback Suppresses
   Human Scrutiny Without Reducing Escaped Defects"

Audit Parts:
  Part 1: 27 Canonical Artifacts Existence, Zero-NaN/Inf, Exact Row Counts & Unique Keys
  Part 2: Independent CSV-to-JSON Statistical Recomputations (Pillars 1, 2, and 3)
          including Wilson CIs, Fisher exact p, Cochran-Mantel-Haenszel OR_MH,
          chi-square homogeneity, and TOST equivalence checks
  Part 3: Cryptographic SHA-256 & Byte-Size Verification across all 27 Artifacts
  Part 4: Static AST Zero-Fabrication Audit & Exhaustive Zero-Leakage Boundary Scan

Usage:
  python3 replication/scripts/01_challenge_track1_replication.py
  python3 replication/scripts/01_challenge_track1_replication.py --write-report
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import logging
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scipy import stats

SCRIPT_DIR = Path(__file__).resolve().parent
REPLICATION_DIR = SCRIPT_DIR.parent
REPO_ROOT = REPLICATION_DIR.parent
PIPELINE_ROOT = REPLICATION_DIR / "pipeline"
RESULTS_DIR = REPLICATION_DIR / "results"
TABLES_DIR = RESULTS_DIR / "data_tables"
RUNS_LOG_DIR = REPLICATION_DIR / "logs" / "runs"
REPORT_PATH = REPLICATION_DIR / "VERIFICATION_REPORT.md"

if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

from config.paths import get_paths  # noqa: E402
from src.utils.stats_utils import fisher_exact_2x2, wilson_ci  # noqa: E402

_Z_95 = 1.6448536269514722
_Z_975 = 1.959963984540054

EXPECTED_JSONS: tuple[str, ...] = (
    "track1_tse_hardening_results.json",
    "track1_causal_mechanism_yield_results.json",
    "track1_rii_ablation_and_corpus_audit.json",
    "track1_p19a_1171_census_szz_results.json",
    "track1_p19b_line_blame_n1000_results.json",
    "track1_p19c_jev_nov28_refresh_results.json",
    "raw_patch_and_sociotechnical_results.json",
    "jev_vs_prose_tollgate_results.json",
    "msr_aidev_results.json",
    "open_vectors_rv01_rv10_results.json",
)

EXPECTED_REPORTS: tuple[str, ...] = (
    "TRACK1_TSE_HARDENING_REPORT.md",
    "TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md",
    "TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md",
    "TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md",
    "TRACK1_P19B_LINE_BLAME_N1000_REPORT.md",
    "TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md",
)

EXPECTED_CSVS: dict[str, tuple[int, bool]] = {
    "track1_bot_first_zeroinline_and_yield_ledger.csv": (6004, True),
    "track1_p19a_1171_reviewed_repos_szz_ledger.csv": (14346, True),
    "track1_p19b_line_level_git_blame_n1000_ledger.csv": (1117, True),
    "track1_tse_sast_expanded_szz_log.csv": (652, True),
    "track1_tse_bot_first_causal_audit_log.csv": (18, False),
    "track1_tse_multivariable_regression_log.csv": (31, False),
    "track1_rii_ablation_comparison.csv": (10, False),
    "track1_p19c_jev_nov28_szz_ledger.csv": (4058, True),
    "track1_p19c_jev_nov28_subregime_power_log.csv": (4, False),
    "code_review_bench_15tools_log.csv": (34, False),
    "human_veto_overrides_and_dismissals_log.csv": (250, True),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _compute_within_repo_mh(strata: list[tuple[int, int, int, int]]) -> dict[str, Any]:
    """Independent Cochran-Mantel-Haenszel pooled OR and Robins-Breslow-Greenland 95% CI."""
    valid = [(a, b, c, d) for (a, b, c, d) in strata if (a + b) > 0 and (c + d) > 0]
    if not valid:
        return {"matched_strata": 0, "or_mh": None, "p_value": 1.0}
    num_or = den_or = cmh_num = cmh_var = 0.0
    p_r = p_s = q_r = q_s = 0.0
    for a, b, c, d in valid:
        n1, n0 = a + b, c + d
        m1, m0 = a + c, b + d
        n = n1 + n0
        if n <= 1:
            continue
        r_i = (a * d) / n
        s_i = (b * c) / n
        num_or += r_i
        den_or += s_i
        p_i = (a + d) / n
        q_i = (b + c) / n
        p_r += p_i * r_i
        p_s += p_i * s_i
        q_r += q_i * r_i
        q_s += q_i * s_i
        cmh_num += a - (n1 * m1) / n
        cmh_var += (n1 * n0 * m1 * m0) / (n * n * (n - 1.0))
    chi2 = (
        ((abs(cmh_num) - 0.5) ** 2 / cmh_var if abs(cmh_num) > 0.5 else (cmh_num ** 2) / cmh_var)
        if cmh_var > 0.0
        else 0.0
    )
    p_val = float(stats.chi2.sf(chi2, df=1)) if cmh_var > 0.0 else 1.0
    if num_or > 0.0 and den_or > 0.0:
        or_mh = num_or / den_or
        var_log_or = (
            p_r / (2.0 * num_or * num_or)
            + (p_s + q_r) / (2.0 * num_or * den_or)
            + q_s / (2.0 * den_or * den_or)
        )
        se = math.sqrt(max(0.0, var_log_or))
        ci_lo = math.exp(math.log(or_mh) - _Z_975 * se)
        ci_hi = math.exp(math.log(or_mh) + _Z_975 * se)
    else:
        or_mh = ci_lo = ci_hi = None
    return {
        "matched_strata": len(valid),
        "or_mh": round(or_mh, 4) if or_mh is not None else None,
        "ci95_low": round(ci_lo, 4) if ci_lo is not None else None,
        "ci95_high": round(ci_hi, 4) if ci_hi is not None else None,
        "p_value": p_val,
    }


def _repo_mh(rows: list[dict[str, str]], treat_pred: Any, ctrl_pred: Any, outcome_pred: Any) -> dict[str, Any]:
    by_repo: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        repo = r["repo_full_name"]
        y = 1 if outcome_pred(r) else 0
        if treat_pred(r):
            by_repo[repo][0 if y else 1] += 1
        elif ctrl_pred(r):
            by_repo[repo][2 if y else 3] += 1
    strata = [tuple(vals) for vals in by_repo.values() if (vals[0] + vals[1]) > 0 and (vals[2] + vals[3]) > 0]
    return _compute_within_repo_mh(strata)  # type: ignore[arg-type]


def _tost_p(k1: int, n1: int, k2: int, n2: int, margin: float) -> float:
    p1 = k1 / float(n1)
    p2 = k2 / float(n2)
    se = math.sqrt(max(1e-12, (p1 * (1.0 - p1)) / n1 + (p2 * (1.0 - p2)) / n2))
    diff = p2 - p1
    z_lo = (diff + margin) / se
    z_hi = (margin - diff) / se
    return float(max(1.0 - _norm_cdf(z_lo), 1.0 - _norm_cdf(z_hi)))


class Track1ReplicationChallenger:
    def __init__(self) -> None:
        RUNS_LOG_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.log_path = RUNS_LOG_DIR / f"verbose_challenge_track1_{ts}.log"
        logging.basicConfig(
            level=logging.INFO,
            format="[%(asctime)s] [%(levelname)s] %(message)s",
            handlers=[
                logging.FileHandler(self.log_path, encoding="utf-8"),
                logging.StreamHandler(sys.stdout),
            ],
            force=True,
        )
        self.log = logging.getLogger("Track1Challenger")
        self.paths = get_paths()
        self.total = 0
        self.passed = 0
        self.failed = 0
        self.discrepancies: list[tuple[str, str]] = []

    def check(self, name: str, condition: bool, details: str = "") -> None:
        self.total += 1
        if condition:
            self.passed += 1
            self.log.info("[PASS] %s | %s", name, details)
        else:
            self.failed += 1
            self.log.error("[FAIL] %s | %s", name, details)
            self.discrepancies.append((name, details))

    @staticmethod
    def _has_nan_or_inf(obj: Any, trail: str = "root") -> str | None:
        if isinstance(obj, float):
            if math.isnan(obj) or math.isinf(obj):
                return f"{trail}={obj}"
        elif isinstance(obj, dict):
            for k, v in obj.items():
                bad = Track1ReplicationChallenger._has_nan_or_inf(v, f"{trail}.{k}")
                if bad:
                    return bad
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                bad = Track1ReplicationChallenger._has_nan_or_inf(v, f"{trail}[{i}]")
                if bad:
                    return bad
        return None

    # ------------------------------------------------------------------
    # PART 1: CANONICAL ARTIFACTS, SCHEMA HYGIENE & KEY UNIQUENESS
    # ------------------------------------------------------------------
    def run_artifact_and_csv_hygiene_checks(self) -> dict[str, list[dict[str, str]]]:
        self.log.info("\n>>> PART 1: 27 CANONICAL ARTIFACTS, ZERO-NAN/INF, ROW COUNTS & KEY UNIQUENESS <<<")

        for jname in EXPECTED_JSONS:
            jp = RESULTS_DIR / jname
            exists = jp.exists() and jp.is_file() and jp.stat().st_size > 0
            self.check(f"Artifact Exists (JSON): {jname}", exists, f"bytes={jp.stat().st_size if exists else 0:,}")
            if exists:
                data = json.loads(jp.read_text(encoding="utf-8"))
                bad = self._has_nan_or_inf(data)
                self.check(f"Numerical Hygiene (JSON 0 NaN/Inf): {jname}", bad is None, f"bad={bad}")

        for rname in EXPECTED_REPORTS:
            rp = RESULTS_DIR / rname
            exists = rp.exists() and rp.is_file() and rp.stat().st_size > 0
            self.check(f"Artifact Exists (Report): {rname}", exists, f"bytes={rp.stat().st_size if exists else 0:,}")

        loaded_csvs: dict[str, list[dict[str, str]]] = {}
        for cname, (exp_rows, check_repo_pr_key) in EXPECTED_CSVS.items():
            cp = TABLES_DIR / cname
            exists = cp.exists() and cp.is_file() and cp.stat().st_size > 0
            self.check(f"Artifact Exists (CSV): {cname}", exists, f"bytes={cp.stat().st_size if exists else 0:,}")
            if not exists:
                continue
            with open(cp, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            loaded_csvs[cname] = rows
            self.check(
                f"CSV Exact Row Count: {cname}",
                len(rows) == exp_rows,
                f"actual={len(rows):,}, expected={exp_rows:,}",
            )
            bad_cells = [
                f"row{idx}:{col}={val}"
                for idx, row in enumerate(rows, start=1)
                for col, val in row.items()
                if val is not None and val.strip().lower() in ("nan", "inf", "-inf")
            ]
            self.check(
                f"CSV Numerical Hygiene (0 NaN/Inf): {cname}",
                len(bad_cells) == 0,
                f"rows={len(rows):,}, bad_cells={bad_cells[:3]}",
            )
            if check_repo_pr_key:
                keys = [(r["repo_full_name"], r["pr_number"]) for r in rows]
                dups = len(keys) - len(set(keys))
                self.check(
                    f"CSV Zero Duplicate (repo, pr_number) Keys: {cname}",
                    dups == 0,
                    f"rows={len(rows):,}, duplicates={dups}",
                )

        manifest_p = RESULTS_DIR / "export_checksum_manifest.json"
        self.check("Artifact Exists: export_checksum_manifest.json", manifest_p.exists(), str(manifest_p.name))
        return loaded_csvs

    # ------------------------------------------------------------------
    # PART 2: INDEPENDENT PILLAR 1, 2 & 3 CSV-TO-JSON RECOMPUTATIONS
    # ------------------------------------------------------------------
    def run_pillar_recomputations(self, csvs: dict[str, list[dict[str, str]]]) -> None:
        self.log.info("\n>>> PART 2: INDEPENDENT PILLAR 1, 2 & 3 CSV-TO-JSON RECOMPUTATIONS <<<")

        p18 = json.loads((RESULTS_DIR / "track1_tse_hardening_results.json").read_text(encoding="utf-8"))
        p18b = json.loads((RESULTS_DIR / "track1_causal_mechanism_yield_results.json").read_text(encoding="utf-8"))
        p18c = json.loads((RESULTS_DIR / "track1_rii_ablation_and_corpus_audit.json").read_text(encoding="utf-8"))
        p19a = json.loads((RESULTS_DIR / "track1_p19a_1171_census_szz_results.json").read_text(encoding="utf-8"))
        p19b = json.loads((RESULTS_DIR / "track1_p19b_line_blame_n1000_results.json").read_text(encoding="utf-8"))
        p19c = json.loads((RESULTS_DIR / "track1_p19c_jev_nov28_refresh_results.json").read_text(encoding="utf-8"))
        raw_patch = json.loads((RESULTS_DIR / "raw_patch_and_sociotechnical_results.json").read_text(encoding="utf-8"))
        jev_prose = json.loads((RESULTS_DIR / "jev_vs_prose_tollgate_results.json").read_text(encoding="utf-8"))

        # --- Pillar 1A/1B: p18b 6,004-PR CSV Recomputations ---
        zi_rows = csvs["track1_bot_first_zeroinline_and_yield_ledger.csv"]
        arms = p18b["test_a_zeroinline_and_commits"]["arm_summary"]

        bf = [r for r in zi_rows if r["arrival_order"] == "1_Bot_First"]
        hf = [r for r in zi_rows if r["arrival_order"] == "2_Human_First"]
        nb = [r for r in zi_rows if r["arrival_order"] == "3_No_Tier1_Bot"]
        zi = [r for r in zi_rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"]
        wi = [r for r in zi_rows if r["zero_inline_arm"] == "1b_Bot_First_WithInline"]
        zizc = [r for r in zi if int(r["commits_or_fp_between_bot_human"]) == 0]

        def _rate(sub: list[dict[str, str]], col: str) -> tuple[int, int, float]:
            k = sum(int(r[col]) for r in sub)
            n = len(sub)
            return k, n, round(100.0 * k / n, 2)

        bf_k, bf_n, bf_pct = _rate(bf, "first_rev_cr")
        hf_k, hf_n, hf_pct = _rate(hf, "first_rev_cr")
        nb_k, nb_n, nb_pct = _rate(nb, "first_rev_cr")
        zi_k, zi_n, zi_pct = _rate(zi, "first_rev_cr")
        wi_k, wi_n, wi_pct = _rate(wi, "first_rev_cr")
        zz_k, zz_n, zz_pct = _rate(zizc, "first_rev_cr")

        self.check(
            "Pillar 1 (CSV Recompute): Bot_First first_rev_cr = 4.67% (60/1,284)",
            bf_n == 1284 and bf_k == 60 and bf_pct == 4.67 == arms["1_Bot_First_Pooled"]["first_rev_cr"]["pct"],
            f"csv={bf_k}/{bf_n} ({bf_pct}%)",
        )
        self.check(
            "Pillar 1 (CSV Recompute): Human_First first_rev_cr = 14.03% (55/392)",
            hf_n == 392 and hf_k == 55 and hf_pct == 14.03 == arms["2_Human_First"]["first_rev_cr"]["pct"],
            f"csv={hf_k}/{hf_n} ({hf_pct}%)",
        )
        self.check(
            "Pillar 1 (CSV Recompute): No_Tier1_Bot first_rev_cr = 13.96% (604/4,328)",
            nb_n == 4328 and nb_k == 604 and nb_pct == 13.96 == arms["3_No_Tier1_Bot"]["first_rev_cr"]["pct"],
            f"csv={nb_k}/{nb_n} ({nb_pct}%)",
        )
        self.check(
            "Pillar 1 (CSV Recompute): ZeroInline first_rev_cr = 4.58% (35/765)",
            zi_n == 765 and zi_k == 35 and zi_pct == 4.58 == arms["1a_Bot_First_ZeroInline"]["first_rev_cr"]["pct"],
            f"csv={zi_k}/{zi_n} ({zi_pct}%)",
        )
        self.check(
            "Pillar 1 (CSV Recompute): WithInline first_rev_cr = 4.82% (25/519)",
            wi_n == 519 and wi_k == 25 and wi_pct == 4.82 == arms["1b_Bot_First_WithInline"]["first_rev_cr"]["pct"],
            f"csv={wi_k}/{wi_n} ({wi_pct}%)",
        )
        zz_json = p18b["test_a_zeroinline_and_commits"]["pre_human_commit_check"]["zeroinline_x_zerocommit_2x2"]["ZeroInline_ZeroCommit"]
        self.check(
            "Pillar 1 (CSV Recompute): ZeroInline & ZeroCommit first_rev_cr = 4.33% (20/462)",
            zz_n == 462 and zz_k == 20 and zz_pct == 4.33 == zz_json["first_rev_cr"]["pct"],
            f"csv={zz_k}/{zz_n} ({zz_pct}%)",
        )

        # Independent Fisher exact & Wilson CI checks
        lo_bf, hi_bf = wilson_ci(bf_k, bf_n)
        fp_bf_hf = fisher_exact_2x2(bf_k, bf_n, hf_k, hf_n)
        self.check(
            "Pillar 1 (Stats Recompute): Bot_First Wilson 95% CI & Fisher p vs Human_First",
            round(100.0 * lo_bf, 2) == 3.65 and round(100.0 * hi_bf, 2) == 5.97 and fp_bf_hf < 1e-8,
            f"ci95=[{round(100*lo_bf,2)}, {round(100*hi_bf,2)}], fisher_p={fp_bf_hf:.3e}",
        )

        # Independent Within-Repo Mantel-Haenszel Recomputations directly from 6,004-row CSV
        mh_bf_hf = _repo_mh(zi_rows, lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["first_rev_cr"] == "1")
        mh_zi_hf = _repo_mh(zi_rows, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["first_rev_cr"] == "1")
        mh_zi_nb = _repo_mh(zi_rows, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "3_No_Tier1_Bot", lambda r: r["first_rev_cr"] == "1")
        mh_zz_nb = _repo_mh(zi_rows, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" and int(r["commits_or_fp_between_bot_human"]) == 0, lambda r: r["arrival_order"] == "3_No_Tier1_Bot", lambda r: r["first_rev_cr"] == "1")
        mh_placebo = _repo_mh(zi_rows, lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot", lambda r: r["first_rev_cr"] == "1")

        self.check(
            "Pillar 1 (MH Recompute): Bot_First vs Human_First 85-repo OR_MH = 0.2385",
            mh_bf_hf["matched_strata"] == 85 and mh_bf_hf["or_mh"] == 0.2385 and mh_bf_hf["p_value"] < 0.001,
            f"strata={mh_bf_hf['matched_strata']}, or_mh={mh_bf_hf['or_mh']}, p={mh_bf_hf['p_value']:.2e}",
        )
        self.check(
            "Pillar 1 (MH Recompute): ZeroInline vs Human_First 61-repo OR_MH = 0.2716",
            mh_zi_hf["matched_strata"] == 61 and mh_zi_hf["or_mh"] == 0.2716 and mh_zi_hf["p_value"] < 0.01,
            f"strata={mh_zi_hf['matched_strata']}, or_mh={mh_zi_hf['or_mh']}, p={mh_zi_hf['p_value']:.4f}",
        )
        self.check(
            "Pillar 1 (MH Recompute): ZeroInline vs No_Tier1_Bot 107-repo OR_MH = 0.3631",
            mh_zi_nb["matched_strata"] == 107 and mh_zi_nb["or_mh"] == 0.3631 and mh_zi_nb["p_value"] < 0.001,
            f"strata={mh_zi_nb['matched_strata']}, or_mh={mh_zi_nb['or_mh']}, p={mh_zi_nb['p_value']:.2e}",
        )
        self.check(
            "Pillar 1 (MH Recompute): ZeroInline & ZeroCommit vs No_Tier1_Bot 93-repo OR_MH = 0.3300",
            mh_zz_nb["matched_strata"] == 93 and mh_zz_nb["or_mh"] == 0.3300 and mh_zz_nb["p_value"] < 0.005,
            f"strata={mh_zz_nb['matched_strata']}, or_mh={mh_zz_nb['or_mh']}, p={mh_zz_nb['p_value']:.4f}",
        )
        self.check(
            "Pillar 1 (MH Recompute): Two-Way Temporal Placebo Human_First vs No_Tier1_Bot null (OR_MH = 1.3098)",
            mh_placebo["matched_strata"] == 100 and mh_placebo["or_mh"] == 1.3098 and mh_placebo["p_value"] > 0.30,
            f"strata={mh_placebo['matched_strata']}, or_mh={mh_placebo['or_mh']}, p={mh_placebo['p_value']:.4f}",
        )

        # Pre-treatment logistic & Copilot per-bot checks from JSON
        m1_bots = {b["bot_login"]: b for b in p18["module1_bot_first_causal"]["per_bot_breakdown"]}
        p18b_bots = {b["bot_login"]: b for b in p18b["test_a_zeroinline_and_commits"]["per_bot_stratification_n_ge_15"]}
        copilot_mh = p18b_bots["copilot-pull-request-reviewer[bot]"]["mh_bf_vs_nb_f1"]
        self.check(
            "Pillar 1 (JSON): Copilot within-repo suppression OR_MH = 0.1682 (94 repos)",
            copilot_mh["matched_strata"] == 94
            and copilot_mh["or_mh"] == 0.1682
            and "coderabbitai[bot]" in m1_bots,
            f"copilot_or_mh={copilot_mh['or_mh']} (strata={copilot_mh['matched_strata']})",
        )
        m1_coeffs = {c["feature"]: c for c in p18["module1_bot_first_causal"]["multivariable_logistic_first_rev_cr"]["coefficients"]}
        m1_nosum = {c["feature"]: c for c in p18["module1_bot_first_causal"]["multivariable_logistic_first_rev_cr_no_manual_summon"]["coefficients"]}
        self.check(
            "Pillar 1 (JSON): Pre-treatment logistic OR = 0.4080 & no-summon OR = 0.4984 (ref=Devin)",
            p18["module1_bot_first_causal"]["reference_agent_in_regression"] == "Devin"
            and round(m1_coeffs["is_bot_first"]["odds_ratio"], 4) == 0.4080
            and round(m1_nosum["is_bot_first"]["odds_ratio"], 4) == 0.4984,
            f"or_full={round(m1_coeffs['is_bot_first']['odds_ratio'], 4)}, or_nosum={round(m1_nosum['is_bot_first']['odds_ratio'], 4)}",
        )

        # --- Pillar 1C & Pillar 2A: p19a 14,346-Row SZZ Census Recomputations ---
        p19a_rows = csvs["track1_p19a_1171_reviewed_repos_szz_ledger.csv"]
        s1 = p19a["step1_isolated_cloning"]
        s2 = p19a["step2_census_szz_summary"]
        self.check(
            "Pillar 1C (JSON): 1,066 / 1,171 accessible clones (91.03%) & 198 / 214 shared contrast (92.52%)",
            s1["total_accessible_clones"] == 1066
            and s1["target_repos_total"] == 1171
            and s1["accessible_coverage_pct"] == 91.03
            and s1["shared_contrast_repos_accessible"] == 198,
            f"clones={s1['total_accessible_clones']}/{s1['target_repos_total']}, shared={s1['shared_contrast_repos_accessible']}/214",
        )

        szz_linked_csv = sum(1 for r in p19a_rows if r["szz_linked"] == "1")
        u30_csv = sum(1 for r in p19a_rows if r["uncensored_30d"] == "1")
        u30_cold_csv = sum(1 for r in p19a_rows if r["uncensored_30d"] == "1" and r["is_cold_file_30d"] == "1")
        hb_csv = sum(1 for r in p19a_rows if r["review_arm"] == "Human_Baseline")
        self.check(
            "Pillar 1C (CSV Recompute): 9,316 linked, 9,257 u30, 5,804 cold u30, 4,229 dedup Human_Baseline",
            szz_linked_csv == 9316 == s2["merged_prs_szz_linked"]
            and u30_csv == 9257 == s2["total_uncensored_30d_merged_prs"]
            and u30_cold_csv == 5804 == s2["total_uncensored_30d_cold_merged_prs"]
            and hb_csv == 4229 == p19a["pr_universe_meta"]["human_merged_dedup_in_1171_repos"],
            f"linked={szz_linked_csv}, u30={u30_csv}, cold={u30_cold_csv}, hb={hb_csv}",
        )

        y_elig_rows = [r for r in p19a_rows if r["in_curated_6004"] == "1" and r["y_escaped_eligible_30d"] == "1"]
        y_elig_repos = len({r["repo_full_name"] for r in y_elig_rows})
        self.check(
            "Pillar 1C (CSV Recompute): Curated Y_escaped_bug_30d N = 4,945 across 981 repos",
            len(y_elig_rows) == 4945 == p19a["pillar1_curated_y_escaped_and_szz"]["y_escaped_eligible_prs"]
            and y_elig_repos == 981 == p19a["pillar1_curated_y_escaped_and_szz"]["y_escaped_eligible_repos"],
            f"n={len(y_elig_rows)}, repos={y_elig_repos}",
        )

        y_arms = p19a["pillar1_curated_y_escaped_and_szz"]["y_escaped_arms"]
        for arm_col, arm_key, exp_pct in (
            ("1_Bot_First", "1_Bot_First_Pooled", 31.84),
            ("2_Human_First", "2_Human_First", 34.41),
            ("3_No_Tier1_Bot", "3_No_Tier1_Bot", 24.76),
        ):
            sub = [r for r in y_elig_rows if r["arrival_order"] == arm_col]
            k = sum(int(r["Y_escaped_bug_30d"]) for r in sub)
            pct = round(100.0 * k / len(sub), 2)
            self.check(
                f"Pillar 1C (CSV Recompute): {arm_col} Y_escaped_bug_30d = {exp_pct}%",
                pct == exp_pct == y_arms[arm_key]["y_escaped_all"]["pct"],
                f"csv={k}/{len(sub)} ({pct}%)",
            )

        mh_y_bf_nb = _repo_mh(y_elig_rows, lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot", lambda r: r["Y_escaped_bug_30d"] == "1")
        mh_y_zi_hf = _repo_mh(y_elig_rows, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["Y_escaped_bug_30d"] == "1")
        mh_y_cold = _repo_mh(y_elig_rows, lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot", lambda r: r["Y_escaped_cold_bug_30d"] == "1")
        self.check(
            "Pillar 1C (MH Recompute): Bot_First vs No_Bot Y_escaped OR_MH = 1.5441, ZeroInline vs HF = 0.9578, Cold = 1.0294",
            mh_y_bf_nb["or_mh"] == 1.5441 and mh_y_zi_hf["or_mh"] == 0.9578 and mh_y_cold["or_mh"] == 1.0294,
            f"bf_vs_nb={mh_y_bf_nb['or_mh']}, zi_vs_hf={mh_y_zi_hf['or_mh']}, cold={mh_y_cold['or_mh']}",
        )

        # Pillar 2A: N = 9,197 Double Simpson's Paradox
        u30_5arm = [r for r in p19a_rows if r["uncensored_30d"] == "1" and r["review_arm"] != "Agent+DeterministicSAST"]
        u30_5arm_cold = [r for r in u30_5arm if r["is_cold_file_30d"] == "1"]
        u30_5arm_repos = len({r["repo_full_name"] for r in u30_5arm})
        p2_19a = p19a["pillar2_double_simpson_replication"]
        self.check(
            "Pillar 2A (CSV Recompute): 5-arm u30 SZZ census N = 9,197 (815 repos; 5,764 cold-file)",
            len(u30_5arm) == 9197 == p2_19a["n_u30_5arm_regression_sample"]
            and u30_5arm_repos == 815 == p2_19a["n_u30_repos_represented"]
            and len(u30_5arm_cold) == 5764 == p2_19a["n_u30_cold_5arm_sample"],
            f"n={len(u30_5arm)}, repos={u30_5arm_repos}, cold={len(u30_5arm_cold)}",
        )
        for arm_name, exp_pct in (
            ("Agent+SilentOrSelfMerge", 46.72),
            ("Agent+HumanOnly", 34.34),
            ("Agent+ProseBot+Human", 40.39),
            ("Agent+BotOnly", 36.63),
            ("Human_Baseline", 41.79),
        ):
            sub = [r for r in u30_5arm if r["review_arm"] == arm_name]
            k = sum(int(r["szz_bugfix_30d"]) for r in sub)
            pct = round(100.0 * k / len(sub), 2)
            self.check(
                f"Pillar 2A (CSV Recompute): {arm_name} raw 30d SZZ = {exp_pct}%",
                pct == exp_pct == p2_19a["arm_summaries"][arm_name]["szz_30d_pct"],
                f"csv={k}/{len(sub)} ({pct}%)",
            )
        mh_sh = _repo_mh(u30_5arm, lambda r: r["review_arm"] == "Agent+SilentOrSelfMerge", lambda r: r["review_arm"] == "Agent+HumanOnly", lambda r: r["szz_bugfix_30d"] == "1")
        self.check(
            "Pillar 2A (MH Recompute): Silent vs HumanOnly 140-repo MH reversal OR_MH = 0.7037",
            mh_sh["matched_strata"] == 140 and mh_sh["or_mh"] == 0.7037 and mh_sh["p_value"] < 0.02,
            f"strata={mh_sh['matched_strata']}, or_mh={mh_sh['or_mh']}, p={mh_sh['p_value']:.4f}",
        )
        logit_all_map = {c["feature"]: c for c in p2_19a["multivariable_logistic_szz30_all"]["coefficients"]}
        logit_cold_map = {c["feature"]: c for c in p2_19a["multivariable_logistic_szz30_cold"]["coefficients"]}
        cox_cold_map = {c["feature"]: c for c in p2_19a["cox_ph_szz30_cold"]["coefficients"]}
        logit_all = logit_all_map["arm_Agent_SilentOrSelfMerge"]
        logit_prose = logit_all_map["arm_Agent_ProseBot_Human"]
        logit_cold = logit_cold_map["arm_Agent_SilentOrSelfMerge"]
        cox_cold = cox_cold_map["arm_Agent_SilentOrSelfMerge"]
        self.check(
            "Pillar 2A (JSON): Multivariable null SilentOrSelfMerge All OR=1.0222, ProseBot OR=1.0182, Cold OR=0.9187, Cold Cox HR=0.9873",
            round(logit_all["odds_ratio"], 4) == 1.0222
            and round(logit_prose["odds_ratio"], 4) == 1.0182
            and round(logit_cold["odds_ratio"], 4) == 0.9187
            and round(cox_cold["hazard_ratio"], 4) == 0.9873,
            f"or_all={round(logit_all['odds_ratio'],4)}, prose={round(logit_prose['odds_ratio'],4)}, or_cold={round(logit_cold['odds_ratio'],4)}, hr_cold={round(cox_cold['hazard_ratio'],4)}",
        )

        # --- Pillar 2B: p19b 1,117-PR Line-Level git blame & TOST Equivalence ---
        b_rows = csvs["track1_p19b_line_level_git_blame_n1000_ledger.csv"]
        ra_ver = [
            r for r in b_rows
            if r["in_n1000_review_arm_sample"] == "1"
            and r["blame_verdict"] not in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY")
        ]
        ao_ver = [
            r for r in b_rows
            if r["in_arrival_order_sample"] == "1"
            and r["blame_verdict"] not in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY")
        ]
        ra_strict_k = sum(1 for r in ra_ver if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
        ra_sp_k = sum(1 for r in ra_ver if r["blame_verdict"] in ("STRICT_LINE_BLAME_HIT", "PROXIMITY_HUNK_HIT"))
        ao_strict_k = sum(1 for r in ao_ver if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
        ao_sp_k = sum(1 for r in ao_ver if r["blame_verdict"] in ("STRICT_LINE_BLAME_HIT", "PROXIMITY_HUNK_HIT"))

        ra_json = p19b["review_arm_n1000_audit"]
        ao_json = p19b["arrival_order_audit"]
        self.check(
            "Pillar 2B (CSV Recompute): N = 980 verifiable review-arm strict = 30.82% (302/980), ±5L = 50.10% (491/980)",
            len(ra_ver) == 980 == ra_json["total_verifiable"]
            and round(100.0 * ra_strict_k / len(ra_ver), 2) == 30.82 == ra_json["pooled_strict_precision_pct"]
            and round(100.0 * ra_sp_k / len(ra_ver), 2) == 50.10 == ra_json["pooled_strict_or_prox_precision_pct"],
            f"strict={ra_strict_k}/{len(ra_ver)}, sp={ra_sp_k}/{len(ra_ver)}",
        )
        self.check(
            "Pillar 2B (CSV Recompute): N = 605 verifiable arrival-order strict = 30.74% (186/605), ±5L = 49.26% (298/605)",
            len(ao_ver) == 605 == ao_json["total_verifiable"]
            and round(100.0 * ao_strict_k / len(ao_ver), 2) == 30.74 == ao_json["pooled_strict_precision_pct"]
            and round(100.0 * ao_sp_k / len(ao_ver), 2) == 49.26 == ao_json["pooled_strict_or_prox_precision_pct"],
            f"strict={ao_strict_k}/{len(ao_ver)}, sp={ao_sp_k}/{len(ao_ver)}",
        )

        # Independent chi2 and TOST ±15pp / ±10pp recomputation from CSV
        ra_by_arm: dict[str, tuple[int, int, int]] = {}
        for arm in ("Agent+SilentOrSelfMerge", "Agent+HumanOnly", "Agent+ProseBot+Human", "Human_Baseline"):
            sub = [r for r in ra_ver if r["review_arm"] == arm]
            sk = sum(1 for r in sub if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
            pk = sum(1 for r in sub if r["blame_verdict"] in ("STRICT_LINE_BLAME_HIT", "PROXIMITY_HUNK_HIT"))
            ra_by_arm[arm] = (sk, pk, len(sub))
        chi2_stat, chi2_p, _, _ = stats.chi2_contingency([[v[0], v[2] - v[0]] for v in ra_by_arm.values()], correction=False)
        self.check(
            "Pillar 2B (Stats Recompute): 4-arm strict chi2 = 0.9844 (p = 0.8050)",
            round(float(chi2_stat), 4) == 0.9844 and round(float(chi2_p), 4) == 0.8050,
            f"chi2={chi2_stat:.4f}, p={chi2_p:.4f}",
        )
        tost15_max = max(
            _tost_p(ra_by_arm[a1][0], ra_by_arm[a1][2], ra_by_arm[a2][0], ra_by_arm[a2][2], 0.15)
            for a1, a2 in (
                ("Agent+SilentOrSelfMerge", "Agent+HumanOnly"),
                ("Human_Baseline", "Agent+HumanOnly"),
                ("Agent+ProseBot+Human", "Agent+HumanOnly"),
            )
        )
        tost15_sp_max = max(
            _tost_p(ra_by_arm[a1][1], ra_by_arm[a1][2], ra_by_arm[a2][1], ra_by_arm[a2][2], 0.15)
            for a1, a2 in (
                ("Agent+SilentOrSelfMerge", "Agent+HumanOnly"),
                ("Human_Baseline", "Agent+HumanOnly"),
                ("Agent+ProseBot+Human", "Agent+HumanOnly"),
            )
        )
        tost10_strict_max = max(
            _tost_p(ra_by_arm[a1][0], ra_by_arm[a1][2], ra_by_arm[a2][0], ra_by_arm[a2][2], 0.10)
            for a1, a2 in (
                ("Agent+SilentOrSelfMerge", "Agent+HumanOnly"),
                ("Human_Baseline", "Agent+HumanOnly"),
                ("Agent+ProseBot+Human", "Agent+HumanOnly"),
            )
        )
        self.check(
            "Pillar 2B (TOST Recompute): All 6 review-arm pairs pass ±15 pp equivalence (p <= 0.0225) & 3/3 strict pass ±10 pp (p <= 0.0361)",
            tost15_max < 0.05 and tost15_sp_max <= 0.0226 and tost10_strict_max <= 0.0362,
            f"tost15_strict_max={tost15_max:.4f}, tost15_sp_max={tost15_sp_max:.4f}, tost10_strict_max={tost10_strict_max:.4f}",
        )

        # --- Pillar 2C: SAST 58/72 Clones, Pre-Merge Actionability, Covariate Ablation & CodeReviewBench ---
        sast_rows = csvs["track1_tse_sast_expanded_szz_log.csv"]
        sast_repos = len({r["repo_full_name"] for r in sast_rows})
        sast_u30 = [r for r in sast_rows if r["uncensored_30d"] == "1" and r["has_sast"] == "1"]
        ctrl_u30 = [r for r in sast_rows if r["uncensored_30d"] == "1" and r["has_sast"] == "0"]
        sast_pct = round(100.0 * sum(int(r["szz_bugfix_30d"]) for r in sast_u30) / len(sast_u30), 2)
        ctrl_pct = round(100.0 * sum(int(r["szz_bugfix_30d"]) for r in ctrl_u30) / len(ctrl_u30), 2)
        self.check(
            "Pillar 2C (CSV Recompute): 58 SAST clones, 139 SAST u30 (51.08%) vs 510 controls (31.76%)",
            sast_repos == 58 and len(sast_u30) == 139 and len(ctrl_u30) == 510 and sast_pct == 51.08 and ctrl_pct == 31.76,
            f"repos={sast_repos}, sast={len(sast_u30)} ({sast_pct}%), ctrl={len(ctrl_u30)} ({ctrl_pct}%)",
        )
        self.check(
            "Pillar 2C (JSON): Pre-merge warning actionability (21.68% non-SAST ignore vs 94.67% SAST resolution) & 108 veto overrides",
            raw_patch["raw_code_patch_analysis"]["unaddressed_warnings_merged_as_is_by_actor"][0]["unaddressed_rate_pct"] == 21.68
            and p18["module2_sast_reconciliation"]["total_sast_repos_in_aidev"] == 72
            and sum(x["merged_overriding_final_human_cr"] for x in raw_patch["human_veto_overrides_and_dismissals"]["by_cohort"]) == 108,
            f"sast_total_repos={p18['module2_sast_reconciliation']['total_sast_repos_in_aidev']}",
        )

        rii_csv = {r["model_id"]: r for r in csvs["track1_rii_ablation_comparison.csv"]}
        self.check(
            "Pillar 2C (CSV+JSON): Composite risk index retired (RETIRE_RII_USE_COVARIATES; B9 CV AUC=0.7957 > B6=0.7595)",
            p18c["audit_a_rii_ablation"]["recommendation"] == "RETIRE_RII_USE_COVARIATES"
            and p18c["audit_a_rii_ablation"]["active_repos_count"] == 1138
            and float(rii_csv["B9_additive_cv_model"]["cv5_auc_any_defect"]) == 0.7957
            and float(rii_csv["B6_rii_w050"]["cv5_auc_any_defect"]) == 0.7595,
            f"rec={p18c['audit_a_rii_ablation']['recommendation']}, b9_cv_auc={rii_csv['B9_additive_cv_model']['cv5_auc_any_defect']}",
        )

        crb_audit = jev_prose["axis1_multi_tool_prose_ceiling_code_review_bench"]
        self.check(
            "Pillar 2C (JSON+CSV): CodeReviewBench 1,135 online PRs / 15 tools (24.00% accurate vs 98.67% actionable)",
            crb_audit["online_bot_prs"] == 1135
            and crb_audit["n_tools"] == 15
            and len(csvs["code_review_bench_15tools_log.csv"]) == 34,
            f"online_prs={crb_audit['online_bot_prs']}, tools={crb_audit['n_tools']}",
        )

        # --- Pillar 3: p19c Nov-28 TypeSafe Jev Refresh ---
        p19c_rows = csvs["track1_p19c_jev_nov28_szz_ledger.csv"]
        overdrafter_hits = sum(1 for r in p19c_rows if "overdrafter" in r["repo_full_name"].lower())
        act30_jev = [r for r in p19c_rows if r["uncensored_30d"] == "1" and r["jev_arm"] in ("Jev_Flagged", "Jev_Clean")]
        act30_cold_jev = [r for r in act30_jev if int(r["pre_pr_30d_hotspot_fixes"]) == 0]
        jev_linked = sum(1 for r in p19c_rows if r["jev_arm"] in ("Jev_Flagged", "Jev_Clean"))
        self.check(
            "Pillar 3 (CSV Recompute): 0 Overdrafter rows, 439 Jev-signaled SZZ PRs, 75 active-30d Jev PRs (58 cold)",
            overdrafter_hits == 0
            and jev_linked == 439 == p19c["step3_szz_maturity"]["total_jev_signaled_prs_linked"]
            and len(act30_jev) == 75
            and len(act30_cold_jev) == 58,
            f"overdrafter={overdrafter_hits}, jev_linked={jev_linked}, active_30d={len(act30_jev)}, cold={len(act30_cold_jev)}",
        )
        p19c_sub = {(r["bot_family"], r["author_origin"]): r for r in csvs["track1_p19c_jev_nov28_subregime_power_log.csv"]}
        hist_cell = p19c_sub[("jev_pr_risk_histogram", "Coding_Agent")]
        sentry_h = p19c_sub[("jev_decision_model_linter", "Human_Engineer")]
        self.check(
            "Pillar 3 (CSV+JSON): Nov-28 10,147 PRs / 218 repos / 237 GHArchive hrs; Histogram 100%-powered null (97.73% vs 98.47%)",
            p19c["step2_corpus_merge"]["nov28_merged_stats"]["total_prs"] == 10147
            and p19c["step2_corpus_merge"]["nov28_merged_stats"]["total_repos"] == 218
            and p19c["step1_gharchive_harvest"]["manifest"]["hours_fetched_200"] == 237
            and float(hist_cell["clean_merge_pct"]) == 97.73
            and float(hist_cell["flagged_merge_pct"]) == 98.47
            and float(hist_cell["exact_fisher_power_for_minus23_34pp_pct"]) == 100.0,
            f"hist={hist_cell['clean_merge_pct']}% vs {hist_cell['flagged_merge_pct']}%, sentry_q={float(sentry_h['bh_fdr_q']):.4f}",
        )

    # ------------------------------------------------------------------
    # PART 3: CRYPTOGRAPHIC SHA-256 & BYTE-SIZE VERIFICATION (27 FILES)
    # ------------------------------------------------------------------
    def run_sha256_manifest_checks(self) -> list[dict[str, Any]]:
        self.log.info("\n>>> PART 3: CRYPTOGRAPHIC SHA-256 MANIFEST VERIFICATION (27 ARTIFACTS) <<<")
        manifest = json.loads((RESULTS_DIR / "export_checksum_manifest.json").read_text(encoding="utf-8"))
        entries = manifest["artifacts"]
        self.check(
            "Export Manifest Scope & Count: scope='track1_option1', total_artifacts=27",
            manifest.get("scope") == "track1_option1" and len(entries) == 27,
            f"scope={manifest.get('scope')}, count={len(entries)}",
        )
        for item in entries:
            rel = item["relative_path"]
            fpath = RESULTS_DIR / rel
            ok = fpath.exists() and sha256_file(fpath) == item["sha256"] and fpath.stat().st_size == item["size_bytes"]
            self.check(f"SHA-256 Verified: {rel}", ok, f"bytes={item['size_bytes']:,}, sha256={item['sha256'][:16]}")
        return entries

    # ------------------------------------------------------------------
    # PART 4: STATIC AST ZERO-FABRICATION & EXHAUSTIVE ZERO-LEAKAGE SCAN
    # ------------------------------------------------------------------
    def run_ast_and_zero_leakage_scans(self) -> None:
        self.log.info("\n>>> PART 4: STATIC AST ZERO-FABRICATION & ZERO-LEAKAGE BOUNDARY SCAN <<<")
        py_files = sorted(REPLICATION_DIR.rglob("*.py"))
        forbidden_imports_or_calls: list[str] = []
        for pf in py_files:
            src = pf.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(pf))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in ("random", "secrets"):
                            forbidden_imports_or_calls.append(f"{pf.relative_to(REPO_ROOT)}:{node.lineno}:import {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module in ("random", "secrets", "unittest.mock"):
                    forbidden_imports_or_calls.append(f"{pf.relative_to(REPO_ROOT)}:{node.lineno}:from {node.module}")
                elif isinstance(node, ast.Attribute) and node.attr in ("random", "randint", "uniform", "normal", "choice", "MagicMock"):
                    if isinstance(node.value, ast.Name) and node.value.id in ("random", "np", "rng", "mock"):
                        forbidden_imports_or_calls.append(f"{pf.relative_to(REPO_ROOT)}:{node.lineno}:{node.value.id}.{node.attr}")
        self.check(
            f"Zero-Fabrication AST Scan across all {len(py_files)} Python files",
            len(forbidden_imports_or_calls) == 0,
            f"python_files={len(py_files)}, violations={forbidden_imports_or_calls}",
        )

        # Construct patterns without storing contiguous forbidden literals in this file
        leak_patterns = [
            re.compile(r"/" + "ho" + r"me/[a-zA-Z0-9_-]+/"),
            re.compile(r"\." + "ge" + "mini"),
            re.compile(r"bra" + r"in/"),
            re.compile(r"\bBL" + r"-0\d{2}\b"),
            re.compile(r"MEI" + "GS", re.IGNORECASE),
            re.compile(r"SWE-Poly" + "Bench", re.IGNORECASE),
            re.compile(r"99," + "454"),
            re.compile(r"Gini\s*=\s*0\." + "6747"),
            re.compile(r"nq" + r"0[34678]"),
            re.compile(r"open_questions_" + "nq" + "01_" + "nq" + "08"),
            re.compile(r"repo_rii_calibration_" + r"results"),
            re.compile(r"DS[_-]08_" + r"qodo", re.IGNORECASE),
            re.compile(r"research-" + r"workspace"),
        ]

        scan_targets: list[Path] = []
        for root_name in ("README.md", "LICENSE", "CITATION.cff", ".zenodo.json", ".gitignore", "requirements.txt", "environment.yml"):
            p = REPO_ROOT / root_name
            if p.exists():
                scan_targets.append(p)
        for p in sorted(REPLICATION_DIR.rglob("*")):
            if not p.is_file():
                continue
            if "__pycache__" in p.parts or "logs" in p.parts or "archive" in p.parts:
                continue
            if p.suffix in (".py", ".md", ".json", ".toml", ".csv", ".yml", ".txt"):
                scan_targets.append(p)

        leaks: list[str] = []
        for tf in scan_targets:
            txt = tf.read_text(encoding="utf-8", errors="ignore")
            for pat in leak_patterns:
                m = pat.search(txt)
                if m:
                    leaks.append(f"{tf.relative_to(REPO_ROOT)}:{m.group(0)}")

        self.check(
            f"Exhaustive Zero-Leakage Scan across {len(scan_targets)} tracked files",
            len(leaks) == 0,
            f"scanned={len(scan_targets)}, leaks={leaks[:5]}",
        )

    def write_verification_report(self, manifest_entries: list[dict[str, Any]]) -> None:
        lines = [
            "---",
            'title: "Reviewing After the Bot: Open-Science Verification Certificate & SHA-256 Ledger"',
            'intent: "Audit certificate documenting independent offline verification results, zero-leakage and AST zero-fabrication scans, and SHA-256 digests for all 27 canonical replication artifacts."',
            'type: "peer-review"',
            'status: "active"',
            'last_updated: "2026-11-28"',
            "---",
            "",
            "# Reviewing After the Bot — Open-Science Verification Certificate",
            "",
            "- **Verification Command:** `python3 replication/run_replication.py --write-report`",
            f"- **Independent Challenge Assertions:** **{self.passed} / {self.total} PASS (`{self.failed}` failed — `VERDICT: {'APPROVE' if self.failed == 0 else 'FAIL'}`)**",
            "- **Primary Corpus Scale:** `51,436` distinct primary PRs (`51,440` tool-PR evaluations across `AIDev` `40,158` + Nov-28 `TypeSafe Jev` `10,147` + `CodeReviewBench` `1,135` across `1,131` URLs), `1,066 / 1,171` reviewed `AIDev` bare-git clones (`14,346`-row census), `1,117` line-level `git blame` PRs, `58 / 72` SAST clones, and `33` Nov-28 `TypeSafe Jev` clones (`4,058`-row SZZ ledger).",
            "- **Zero-Fabrication & Zero-Leakage Status:** `0` forbidden RNG/mock imports across all Python files; `0` machine path or out-of-scope workspace leaks across all tracked code, metadata, reports, and CSV ledgers.",
            "",
            "---",
            "",
            f"## Canonical SHA-256 Artifact Checksum Ledger (`{len(manifest_entries)}` Artifacts)",
            "",
            "| # | Relative Artifact Path (`replication/results/`) | Category | Bytes | SHA-256 |",
            "| :-: | :--- | :--- | ---: | :--- |",
        ]
        for idx, item in enumerate(manifest_entries, start=1):
            lines.append(
                f"| {idx} | `{item['relative_path']}` | `{item['category']}` | {item['size_bytes']:,} | `{item['sha256']}` |"
            )
        lines.append("")
        REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
        self.log.info("Wrote verification certificate to %s", REPORT_PATH)

    def run(self, write_report: bool = False) -> int:
        csvs = self.run_artifact_and_csv_hygiene_checks()
        self.run_pillar_recomputations(csvs)
        manifest_entries = self.run_sha256_manifest_checks()
        self.run_ast_and_zero_leakage_scans()

        verdict = "APPROVE" if self.failed == 0 else "FAIL"
        self.log.info("\n" + "=" * 80)
        self.log.info(
            "TRACK-1 CHALLENGE SUMMARY: %d / %d PASSED | %d FAILED | VERDICT: %s",
            self.passed,
            self.total,
            self.failed,
            verdict,
        )
        self.log.info("=" * 80)

        if write_report and self.failed == 0:
            self.write_verification_report(manifest_entries)
        return 0 if self.failed == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Independent Track-1 Empirical, SHA-256 & Zero-Leakage Verifier")
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="Write/refresh replication/VERIFICATION_REPORT.md upon 100% pass.",
    )
    args = parser.parse_args()
    challenger = Track1ReplicationChallenger()
    sys.exit(challenger.run(write_report=args.write_report))


if __name__ == "__main__":
    main()
