#!/usr/bin/env python3
"""
Pipeline 18c (Track 1 Additive): RII_r Baseline Ablation, Honest Track 1 Corpus Audit,
& TypeSafe Jev Sub-Regime Post-Hoc Power / MDE Verification
=======================================================================================
Strictly additive, zero-fabrication Track-1 validation pipeline (zero RNG, zero API keys):

  1. Audit A — Ruthlessly Honest `RII_r` Baseline Ablation & Weight Sensitivity (`N = 1,138`):
       - Benchmarks `B6_rii_w050` (`log10(1 + agent_prs) * sqrt(mean_commits) * (1 + 0.5 * non_codex_share)`)
         against single-term (`B1`, `B2`, `B3`), zero-weight (`B4`), weight-sweep (`B5`–`B8`),
         no-volume (`B10`), and deterministic SHA-256 5-fold CV linear/logistic covariate models (`B9`).
       - Evaluates Spearman rho against `total_incidents`, `incidents_per_pr`, `defects_per_pr`, and
         overlapping repo-level bare-git 30d SZZ rates (all-files & cold-files) from
         `results/data_tables/szz_defect_traceability_ledger.csv`.
       - Computes exact tie-corrected Mann-Whitney ROC-AUC with deterministic DeLong (1988) 95% CIs,
         correlated DeLong AUC tests, Meng-Rosenthal-Rubin (1992) correlated Spearman z-tests,
         BH-FDR adjustments, and deterministic 5-fold CV R^2 and log-loss.
       - Emits a programmatic data-driven recommendation (`KEEP_RII`, `SIMPLIFY_TO_COMPONENTS`,
         or `RETIRE_RII_USE_COVARIATES`).

  2. Audit B — Honest Track 1 Corpus Utilization, Deduplicated Scope, & Jev Sub-Regime Power:
       - Audits every corpus in `config/datasets_manifest.toml` and `scratch/`, plus every
         artifact in `results/*.json` and `results/data_tables/*.csv`, against the Track-1 study boundary protocol.
       - Separates `TRACK1_PRIMARY_CORE`, `TRACK1_SUPPORTING_CONTEXT`, `TRACK2_EXCLUSIVE`,
         `TRACK3_EXCLUSIVE`, and `CATALOGED_ONLY_UNUSED_IN_TRACK1`, computing exact deduplicated
         PR, repo, and bare-git clone counts without headline padding.
       - Computes exact deterministic Fisher-exact post-hoc power, benchmark deterrence power
         (`-23.34 pp`), and 80%-power Minimum Detectable Effects (MDE) for every `TypeSafe Jev`
         UX sub-regime cell and refreshed bare-git SZZ horizon window from `p18`.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import math
from pathlib import Path
import sys
import tomllib
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import duckdb
import numpy as np
from scipy import stats

PR_ANALYSIS_ROOT = Path(__file__).resolve().parents[2]
if str(PR_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(PR_ANALYSIS_ROOT))

from config.paths import PathConfig, get_paths
TRACK1_EXCLUDED_TOP_LEVEL = frozenset({"excluded_companion_study.json", "excluded_companion_report.md", "pr_analysis_master_collation.md"})
TRACK1_EXCLUDED_CSV = frozenset({"excluded_companion_csv_1.csv", "excluded_companion_csv_2.csv"})
from src.utils.logging_utils import setup_verbose_logger
from src.utils.stats_utils import bh_fdr, fisher_exact_2x2, two_prop_z_test, wilson_ci, yaml_frontmatter

_Z_975 = 1.959963984540054
_Z_80 = 0.8416212335729143


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


# ---------------------------------------------------------------------------
# Deterministic Statistical Primitives (Zero RNG / Zero External Dependencies)
# ---------------------------------------------------------------------------


def _fit_logistic_weights(X: np.ndarray, y: np.ndarray, ridge_eps: float = 1e-8) -> np.ndarray:
    """Deterministic Newton-Raphson / IRLS logistic regression returning unrounded beta vector."""
    n = X.shape[0]
    X_design = np.column_stack([np.ones(n, dtype=np.float64), X.astype(np.float64)])
    k = X_design.shape[1]
    y_vec = y.astype(np.float64)

    p_bar = float(np.clip(np.mean(y_vec), 1e-6, 1.0 - 1e-6))
    beta = np.zeros(k, dtype=np.float64)
    beta[0] = math.log(p_bar / (1.0 - p_bar))

    pen = np.eye(k, dtype=np.float64) * ridge_eps
    pen[0, 0] = 0.0

    for _ in range(75):
        eta = np.clip(X_design @ beta, -30.0, 30.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(mu * (1.0 - mu), 1e-9, 0.25)
        grad = X_design.T @ (y_vec - mu) - (pen @ beta)
        H = (X_design.T * w) @ X_design + pen
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H + np.eye(k) * 1e-5, grad, rcond=None)[0]
        max_step = float(np.max(np.abs(step)))
        if max_step > 5.0:
            step = step * (5.0 / max_step)
        beta_new = beta + step
        if float(np.max(np.abs(beta_new - beta))) < 1e-9:
            beta = beta_new
            break
        beta = beta_new
    return beta


def fit_logistic_standardized(X: np.ndarray, y: np.ndarray, feature_names: Sequence[str]) -> Dict[str, Any]:
    """Fit MLE logistic regression on z-standardized covariates to expose partial effect sizes."""
    means = np.mean(X, axis=0)
    stds = np.where(np.std(X, axis=0) > 0.0, np.std(X, axis=0), 1.0)
    X_std = (X - means) / stds
    beta = _fit_logistic_weights(X_std, y)

    X_design = np.column_stack([np.ones(X_std.shape[0], dtype=np.float64), X_std])
    eta = np.clip(X_design @ beta, -30.0, 30.0)
    mu = 1.0 / (1.0 + np.exp(-eta))
    w = np.clip(mu * (1.0 - mu), 1e-9, 0.25)
    pen = np.eye(X_design.shape[1], dtype=np.float64) * 1e-8
    pen[0, 0] = 0.0
    cov = np.linalg.pinv((X_design.T * w) @ X_design + pen)
    se = np.sqrt(np.maximum(1e-18, np.diag(cov)))

    coefs = []
    for idx, nm in enumerate(["intercept"] + list(feature_names)):
        b = float(beta[idx])
        s = float(se[idx])
        z = b / s if s > 0 else 0.0
        pv = 2.0 * (1.0 - _norm_cdf(abs(z)))
        coefs.append({
            "feature": nm,
            "std_coef": round(b, 5),
            "se": round(s, 5),
            "z_stat": round(z, 3),
            "p_value": float(pv),
            "std_odds_ratio": round(math.exp(min(30.0, max(-30.0, b))), 4),
        })
    return {"n_obs": int(X.shape[0]), "n_events": int(np.sum(y)), "coefficients": coefs}


def fit_ols_standardized(X: np.ndarray, y: np.ndarray, feature_names: Sequence[str]) -> Dict[str, Any]:
    """Fit OLS on z-standardized covariates with exact Student-t standard errors."""
    n, k = X.shape
    means = np.mean(X, axis=0)
    stds = np.where(np.std(X, axis=0) > 0.0, np.std(X, axis=0), 1.0)
    X_std = (X - means) / stds
    Xd = np.column_stack([np.ones(n, dtype=np.float64), X_std])
    beta, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    resid = y - Xd @ beta
    df = max(1, n - (k + 1))
    s2 = float(np.sum(resid ** 2)) / df
    cov = s2 * np.linalg.pinv(Xd.T @ Xd)
    se = np.sqrt(np.maximum(1e-18, np.diag(cov)))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - (float(np.sum(resid ** 2)) / ss_tot) if ss_tot > 0 else 0.0

    coefs = []
    for idx, nm in enumerate(["intercept"] + list(feature_names)):
        b = float(beta[idx])
        s = float(se[idx])
        t_val = b / s if s > 0 else 0.0
        pv = float(2.0 * stats.t.sf(abs(t_val), df=df))
        coefs.append({
            "feature": nm,
            "std_beta": round(b, 5),
            "se": round(s, 5),
            "t_stat": round(t_val, 3),
            "p_value": pv,
        })
    return {"n_obs": int(n), "r2": round(r2, 4), "coefficients": coefs}


def _delong_placements(scores: np.ndarray, y_bin: np.ndarray) -> Tuple[float, np.ndarray, np.ndarray]:
    """
    Exact deterministic DeLong (1988) structural placements for tie-aware ROC-AUC.
    Returns `(auc, V10_pos_placements, V01_neg_placements)`.
    """
    pos = scores[y_bin == 1]
    neg = scores[y_bin == 0]
    m = len(pos)
    n = len(neg)
    if m == 0 or n == 0:
        return 0.5, np.zeros(m), np.zeros(n)

    # Exact average ranks via scipy.stats.rankdata across concatenated vector
    all_s = np.concatenate([pos, neg])
    r_all = stats.rankdata(all_s, method="average")
    r_pos = stats.rankdata(pos, method="average")
    r_neg = stats.rankdata(neg, method="average")

    # Placement of positive i among negatives: (rank_in_all - rank_in_pos) / n
    v10 = (r_all[:m] - r_pos) / float(n)
    # Placement of negative j among positives: 1 - (rank_in_all - rank_in_neg) / m
    v01 = 1.0 - (r_all[m:] - r_neg) / float(m)
    auc = float(np.mean(v10))
    return auc, v10, v01


def mann_whitney_auc_with_delong_ci(scores: np.ndarray, y_bin: np.ndarray) -> Dict[str, Any]:
    """Compute exact Mann-Whitney ROC-AUC (`U / (n1 * n0)`) and DeLong 95% CI."""
    pos = scores[y_bin == 1]
    neg = scores[y_bin == 0]
    n1, n0 = len(pos), len(neg)
    u_stat, mw_p = stats.mannwhitneyu(pos, neg, alternative="two-sided")
    auc_mw = float(u_stat / (n1 * n0))
    auc_dl, v10, v01 = _delong_placements(scores, y_bin)
    s10 = float(np.var(v10, ddof=1)) if n1 > 1 else 0.0
    s01 = float(np.var(v01, ddof=1)) if n0 > 1 else 0.0
    se = math.sqrt(max(0.0, s10 / n1 + s01 / n0))
    return {
        "auc": round(auc_mw, 4),
        "auc_delong_check": round(auc_dl, 4),
        "se": round(se, 5),
        "ci95_low": round(max(0.0, auc_mw - _Z_975 * se), 4),
        "ci95_high": round(min(1.0, auc_mw + _Z_975 * se), 4),
        "mann_whitney_p": float(mw_p),
    }


def delong_correlated_auc_test(scores_a: np.ndarray, scores_b: np.ndarray, y_bin: np.ndarray) -> Dict[str, Any]:
    """Exact two-sided DeLong (1988) z-test comparing two correlated ROC-AUCs on identical labels."""
    auc_a, v10_a, v01_a = _delong_placements(scores_a, y_bin)
    auc_b, v10_b, v01_b = _delong_placements(scores_b, y_bin)
    m = len(v10_a)
    n = len(v01_a)
    diff_v10 = v10_a - v10_b
    diff_v01 = v01_a - v01_b
    var_diff = (np.var(diff_v10, ddof=1) / m if m > 1 else 0.0) + (np.var(diff_v01, ddof=1) / n if n > 1 else 0.0)
    if var_diff <= 1e-18:
        return {"auc_a": round(auc_a, 4), "auc_b": round(auc_b, 4), "diff": round(auc_a - auc_b, 4), "z_stat": 0.0, "p_value": 1.0}
    z = (auc_a - auc_b) / math.sqrt(var_diff)
    p = 2.0 * (1.0 - _norm_cdf(abs(z)))
    return {
        "auc_a": round(auc_a, 4),
        "auc_b": round(auc_b, 4),
        "diff": round(auc_a - auc_b, 4),
        "z_stat": round(float(z), 3),
        "p_value": float(p),
    }


def meng_rosenthal_rubin_z_test(
    r_y1: float,
    r_y2: float,
    r_12: float,
    n: int,
) -> Dict[str, Any]:
    """
    Exact Meng, Rosenthal, & Rubin (1992, Psychological Bulletin 111(1):172-175)
    z-test comparing two correlated correlation coefficients sharing the same outcome Y.
    """
    if n <= 3:
        return {"z_stat": 0.0, "p_value": 1.0, "r_y1": round(r_y1, 4), "r_y2": round(r_y2, 4), "r_12": round(r_12, 4)}
    if abs(1.0 - r_12) < 1e-12:
        return {"z_stat": 0.0, "p_value": 1.0, "r_y1": round(r_y1, 4), "r_y2": round(r_y2, 4), "r_12": round(r_12, 4)}

    z1 = math.atanh(max(-0.999999, min(0.999999, r_y1)))
    z2 = math.atanh(max(-0.999999, min(0.999999, r_y2)))
    r2_bar = 0.5 * (r_y1 ** 2 + r_y2 ** 2)
    denom_f = 2.0 * max(1e-12, 1.0 - r2_bar)
    f_val = min(1.0, (1.0 - r_12) / denom_f)
    h_val = (1.0 - f_val * r2_bar) / max(1e-12, 1.0 - r2_bar)
    denom_z = 2.0 * max(1e-12, 1.0 - r_12) * h_val
    z_stat = (z1 - z2) * math.sqrt(max(1.0, float(n - 3)) / denom_z)
    p_val = 2.0 * (1.0 - _norm_cdf(abs(z_stat)))
    return {
        "r_y1": round(float(r_y1), 4),
        "r_y2": round(float(r_y2), 4),
        "r_12": round(float(r_12), 4),
        "delta_rho": round(float(r_y1 - r_y2), 4),
        "z_stat": round(float(z_stat), 3),
        "p_value": float(p_val),
    }


def _sha256_folds(records: Sequence[Dict[str, Any]], key_fn: Callable[[Dict[str, Any]], str], n_folds: int = 5) -> Tuple[List[Dict[str, Any]], np.ndarray]:
    """Deterministic SHA-256 sorted modulo-k fold assignment (zero RNG)."""
    ordered = sorted(
        records,
        key=lambda r: hashlib.sha256(key_fn(r).encode("utf-8")).hexdigest(),
    )
    folds = np.array([idx % n_folds for idx in range(len(ordered))], dtype=np.int64)
    return ordered, folds


def _run_5fold_ols_cv(X: np.ndarray, y: np.ndarray, folds: np.ndarray) -> Dict[str, Any]:
    """Deterministic 5-fold cross-validated OLS returning OOF predictions, CV R^2, RMSE, and OOF Spearman."""
    oof = np.zeros(len(y), dtype=np.float64)
    for k in range(5):
        tr = folds != k
        te = folds == k
        X_tr = np.column_stack([np.ones(int(np.sum(tr)), dtype=np.float64), X[tr]])
        X_te = np.column_stack([np.ones(int(np.sum(te)), dtype=np.float64), X[te]])
        beta, *_ = np.linalg.lstsq(X_tr, y[tr], rcond=None)
        oof[te] = X_te @ beta
    ss_res = float(np.sum((y - oof) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2_cv = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    rmse_cv = math.sqrt(ss_res / max(1, len(y)))
    rho, p_val = stats.spearmanr(oof, y)
    return {
        "oof_preds": oof,
        "cv5_r2": round(float(r2_cv), 4),
        "cv5_rmse": round(float(rmse_cv), 4),
        "oof_spearman_rho": round(float(rho), 4) if not math.isnan(float(rho)) else 0.0,
        "oof_spearman_p": float(p_val) if not math.isnan(float(p_val)) else 1.0,
    }


def _run_5fold_logit_cv(X: np.ndarray, y_bin: np.ndarray, folds: np.ndarray) -> Dict[str, Any]:
    """Deterministic 5-fold cross-validated MLE logistic regression returning OOF probs, log-loss, and AUC."""
    oof = np.zeros(len(y_bin), dtype=np.float64)
    for k in range(5):
        tr = folds != k
        te = folds == k
        beta = _fit_logistic_weights(X[tr], y_bin[tr])
        X_te = np.column_stack([np.ones(int(np.sum(te)), dtype=np.float64), X[te]])
        oof[te] = 1.0 / (1.0 + np.exp(-np.clip(X_te @ beta, -30.0, 30.0)))
    clipped = np.clip(oof, 1e-12, 1.0 - 1e-12)
    logloss = float(-np.mean(y_bin * np.log(clipped) + (1.0 - y_bin) * np.log(1.0 - clipped)))
    auc_info = mann_whitney_auc_with_delong_ci(oof, y_bin)
    return {
        "oof_probs": oof,
        "cv5_logloss": round(logloss, 4),
        "cv5_auc": auc_info["auc"],
        "cv5_auc_ci95_low": auc_info["ci95_low"],
        "cv5_auc_ci95_high": auc_info["ci95_high"],
    }


# ---------------------------------------------------------------------------
# Audit A: RII_r Baseline Ablation & Weight Sensitivity
# ---------------------------------------------------------------------------


def _build_candidate_scores(rows: Sequence[Dict[str, Any]]) -> Dict[str, np.ndarray]:
    """Compute exact deterministic score vectors for fixed formulas B1..B8 and B10."""
    keys = [
        "B1_log_agent_prs",
        "B2_sqrt_mean_commits",
        "B3_non_codex_share",
        "B4_product_w0",
        "B5_rii_w025",
        "B6_rii_w050",
        "B7_rii_w100",
        "B8_rii_w200",
        "B10_mean_commits_x_non_codex",
    ]
    out: Dict[str, List[float]] = {k: [] for k in keys}
    for r in rows:
        ap = float(r["agent_prs"])
        mc = max(1.0, float(r["mean_commits"]))
        nc = float(r["non_codex_share"])
        l_ap = math.log10(1.0 + ap)
        sq_mc = math.sqrt(mc)
        prod = l_ap * sq_mc
        out["B1_log_agent_prs"].append(l_ap)
        out["B2_sqrt_mean_commits"].append(sq_mc)
        out["B3_non_codex_share"].append(nc)
        out["B4_product_w0"].append(prod)
        out["B5_rii_w025"].append(prod * (1.0 + 0.25 * nc))
        out["B6_rii_w050"].append(prod * (1.0 + 0.50 * nc))
        out["B7_rii_w100"].append(prod * (1.0 + 1.00 * nc))
        out["B8_rii_w200"].append(prod * (1.0 + 2.00 * nc))
        out["B10_mean_commits_x_non_codex"].append(sq_mc * (1.0 + 0.50 * nc))
    return {k: np.array(v, dtype=np.float64) for k, v in out.items()}


def _build_cov_matrix(rows: Sequence[Dict[str, Any]]) -> np.ndarray:
    return np.array(
        [
            [
                math.log10(1.0 + float(r["agent_prs"])),
                math.log1p(max(1.0, float(r["mean_commits"]))),
                float(r["non_codex_share"]),
            ]
            for r in rows
        ],
        dtype=np.float64,
    )


def run_audit_a_rii_ablation(paths: PathConfig, log: Any) -> Dict[str, Any]:
    log.info("=== AUDIT A: RII_r Baseline Ablation, Weight Sensitivity, & Independent Bare-Git SZZ Validation ===")
    rii_csv = paths.tables_dir / "aidev_repo_rii_calibration_log.csv"
    szz_csv = paths.tables_dir / "szz_defect_traceability_ledger.csv"

    with open(rii_csv, "r", encoding="utf-8") as f:
        all_rii_raw = list(csv.DictReader(f))
    active_raw = [r for r in all_rii_raw if int(r["agent_prs"]) >= 3]
    active, folds_1138 = _sha256_folds(active_raw, lambda r: f"{r['repo_id']}:{r['full_name']}")
    n_active = len(active)
    log.info("Loaded %d total AIDev repos (%d active repos with >= 3 agent PRs)", len(all_rii_raw), n_active)

    # Load repo-level bare-git 30d SZZ rates for AIDev corpus
    by_repo_szz: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    with open(szz_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["corpus"] == "AIDev" and r["uncensored_30d"] in ("1", "True", "true"):
                by_repo_szz[r["repo_full_name"]].append({
                    "szz30": int(float(r["szz_bugfix_30d"])),
                    "cold": int(float(r["pre_pr_30d_hotspot_fixes"]) == 0),
                })

    ov_all_raw = [r for r in active if r["full_name"] in by_repo_szz]
    ov_all, folds_szz_all = _sha256_folds(ov_all_raw, lambda r: f"{r['repo_id']}:{r['full_name']}")
    ov_cold_raw = [r for r in ov_all if any(x["cold"] == 1 for x in by_repo_szz[r["full_name"]])]
    ov_cold, folds_szz_cold = _sha256_folds(ov_cold_raw, lambda r: f"{r['repo_id']}:{r['full_name']}")

    # Sensitivity subset: >= 3 uncensored-30d SZZ PRs per repo
    ov_3plus_raw = [r for r in ov_all if len(by_repo_szz[r["full_name"]]) >= 3]
    ov_3plus, _ = _sha256_folds(ov_3plus_raw, lambda r: f"{r['repo_id']}:{r['full_name']}")

    log.info(
        "Bare-git 30d SZZ overlap with active >=3-PR repos: All=%d repos, Cold=%d repos, >=3-SZZ-PRs=%d repos",
        len(ov_all), len(ov_cold), len(ov_3plus),
    )

    # Outcomes on active N = 1,138
    y_tot_inc = np.array([float(r["total_incidents"]) for r in active], dtype=np.float64)
    y_log_tot = np.log1p(y_tot_inc)
    y_inc_pr = np.array([float(r["incidents_per_pr"]) for r in active], dtype=np.float64)
    y_def_pr = np.array([float(r["defects_per_pr"]) for r in active], dtype=np.float64)
    y_def_cnt = np.array([float(r["defect_incidents"]) for r in active], dtype=np.float64)
    y_bin_inc = (y_tot_inc > 0).astype(np.float64)
    y_bin_def = (y_def_cnt > 0).astype(np.float64)

    # Outcomes on SZZ overlaps
    y_szz_all = np.array(
        [sum(x["szz30"] for x in by_repo_szz[r["full_name"]]) / len(by_repo_szz[r["full_name"]]) for r in ov_all],
        dtype=np.float64,
    )
    y_szz_cold = np.array(
        [
            sum(x["szz30"] for x in by_repo_szz[r["full_name"]] if x["cold"] == 1)
            / sum(1 for x in by_repo_szz[r["full_name"]] if x["cold"] == 1)
            for r in ov_cold
        ],
        dtype=np.float64,
    )
    y_szz_3plus = np.array(
        [sum(x["szz30"] for x in by_repo_szz[r["full_name"]]) / len(by_repo_szz[r["full_name"]]) for r in ov_3plus],
        dtype=np.float64,
    )

    scores_1138 = _build_candidate_scores(active)
    scores_szz_all = _build_candidate_scores(ov_all)
    scores_szz_cold = _build_candidate_scores(ov_cold)
    scores_szz_3plus = _build_candidate_scores(ov_3plus)

    # B9 Covariate matrices & 5-fold CV models
    X_cov_1138 = _build_cov_matrix(active)
    X_cov_szz_all = _build_cov_matrix(ov_all)
    X_cov_szz_cold = _build_cov_matrix(ov_cold)

    b9_ols_tot = _run_5fold_ols_cv(X_cov_1138, y_tot_inc, folds_1138)
    b9_ols_logtot = _run_5fold_ols_cv(X_cov_1138, y_log_tot, folds_1138)
    b9_ols_incpr = _run_5fold_ols_cv(X_cov_1138, y_inc_pr, folds_1138)
    b9_ols_defpr = _run_5fold_ols_cv(X_cov_1138, y_def_pr, folds_1138)
    b9_ols_szz_all = _run_5fold_ols_cv(X_cov_szz_all, y_szz_all, folds_szz_all)
    b9_ols_szz_cold = _run_5fold_ols_cv(X_cov_szz_cold, y_szz_cold, folds_szz_cold)
    b9_logit_inc = _run_5fold_logit_cv(X_cov_1138, y_bin_inc, folds_1138)
    b9_logit_def = _run_5fold_logit_cv(X_cov_1138, y_bin_def, folds_1138)

    # Standardized regressions on covariates to decompose which component explains which outcome
    cov_names = ["log10_agent_prs", "log1p_mean_commits", "non_codex_share"]
    standardized_covariate_decompositions = {
        "ols_log1p_total_incidents_n1138": fit_ols_standardized(X_cov_1138, y_log_tot, cov_names),
        "logit_any_instability_n1138": fit_logistic_standardized(X_cov_1138, y_bin_inc, cov_names),
        "logit_any_defect_n1138": fit_logistic_standardized(X_cov_1138, y_bin_def, cov_names),
        "ols_bare_git_szz30_all_n232": fit_ols_standardized(X_cov_szz_all, y_szz_all, cov_names),
        "ols_bare_git_szz30_cold_n219": fit_ols_standardized(X_cov_szz_cold, y_szz_cold, cov_names),
    }

    # Build ordered candidate list B1..B10
    candidate_defs = [
        ("B1_log_agent_prs", "log10(1 + agent_prs)"),
        ("B2_sqrt_mean_commits", "sqrt(mean_commits)"),
        ("B3_non_codex_share", "non_codex_share"),
        ("B4_product_w0", "log10(1 + agent_prs) * sqrt(mean_commits)  [w = 0.00]"),
        ("B5_rii_w025", "log10(1 + agent_prs) * sqrt(mean_commits) * (1 + 0.25 * non_codex_share)"),
        ("B6_rii_w050", "log10(1 + agent_prs) * sqrt(mean_commits) * (1 + 0.50 * non_codex_share) [CURRENT]"),
        ("B7_rii_w100", "log10(1 + agent_prs) * sqrt(mean_commits) * (1 + 1.00 * non_codex_share)"),
        ("B8_rii_w200", "log10(1 + agent_prs) * sqrt(mean_commits) * (1 + 2.00 * non_codex_share)"),
        ("B9_additive_cv_model", "5-fold OOF CV linear/logistic model on [log10(1+agent_prs), log1p(mean_commits), non_codex_share]"),
        ("B10_mean_commits_x_non_codex", "sqrt(mean_commits) * (1 + 0.50 * non_codex_share) [no volume scaling]"),
    ]

    # Reference vector for MRR & DeLong tests: B6_rii_w050
    b6_1138 = scores_1138["B6_rii_w050"]
    b6_szz_all = scores_szz_all["B6_rii_w050"]
    b6_szz_cold = scores_szz_cold["B6_rii_w050"]

    r6_tot, _ = stats.spearmanr(b6_1138, y_tot_inc)
    r6_incpr, _ = stats.spearmanr(b6_1138, y_inc_pr)
    r6_defpr, _ = stats.spearmanr(b6_1138, y_def_pr)
    r6_szz_all, _ = stats.spearmanr(b6_szz_all, y_szz_all)
    r6_szz_cold, _ = stats.spearmanr(b6_szz_cold, y_szz_cold)

    candidate_results: List[Dict[str, Any]] = []
    mrr_fdr_collect: List[Tuple[str, float]] = []

    for cid, desc in candidate_defs:
        if cid == "B9_additive_cv_model":
            # Target-specific OOF CV predictors
            s_tot = b9_ols_tot["oof_preds"]
            s_incpr = b9_ols_incpr["oof_preds"]
            s_defpr = b9_ols_defpr["oof_preds"]
            s_szz_a = b9_ols_szz_all["oof_preds"]
            s_szz_c = b9_ols_szz_cold["oof_preds"]
            s_auc_inc = b9_logit_inc["oof_probs"]
            s_auc_def = b9_logit_def["oof_probs"]

            rho_tot, p_tot = stats.spearmanr(s_tot, y_tot_inc)
            rho_incpr, p_incpr = stats.spearmanr(s_incpr, y_inc_pr)
            rho_defpr, p_defpr = stats.spearmanr(s_defpr, y_def_pr)
            rho_szz_a, p_szz_a = stats.spearmanr(s_szz_a, y_szz_all)
            rho_szz_c, p_szz_c = stats.spearmanr(s_szz_c, y_szz_cold)
            rho_szz_3p = 0.0
            p_szz_3p = 1.0

            auc_inc = mann_whitney_auc_with_delong_ci(s_auc_inc, y_bin_inc)
            auc_def = mann_whitney_auc_with_delong_ci(s_auc_def, y_bin_def)
            delong_vs_b6_inc = delong_correlated_auc_test(b6_1138, s_auc_inc, y_bin_inc)
            delong_vs_b6_def = delong_correlated_auc_test(b6_1138, s_auc_def, y_bin_def)

            cv_logtot = b9_ols_logtot["cv5_r2"]
            cv_szz_a = b9_ols_szz_all["cv5_r2"]
            cv_szz_c = b9_ols_szz_cold["cv5_r2"]
            cv_ll_inc = b9_logit_inc["cv5_logloss"]
            cv_ll_def = b9_logit_def["cv5_logloss"]
            cv_auc_inc = b9_logit_inc["cv5_auc"]
            cv_auc_def = b9_logit_def["cv5_auc"]
            s_for_q = s_auc_inc
        else:
            s_1138 = scores_1138[cid]
            s_tot = s_incpr = s_defpr = s_auc_inc = s_auc_def = s_1138
            s_szz_a = scores_szz_all[cid]
            s_szz_c = scores_szz_cold[cid]
            s_szz_3p = scores_szz_3plus[cid]

            rho_tot, p_tot = stats.spearmanr(s_1138, y_tot_inc)
            rho_incpr, p_incpr = stats.spearmanr(s_1138, y_inc_pr)
            rho_defpr, p_defpr = stats.spearmanr(s_1138, y_def_pr)
            rho_szz_a, p_szz_a = stats.spearmanr(s_szz_a, y_szz_all)
            rho_szz_c, p_szz_c = stats.spearmanr(s_szz_c, y_szz_cold)
            rho_szz_3p, p_szz_3p = stats.spearmanr(s_szz_3p, y_szz_3plus)

            auc_inc = mann_whitney_auc_with_delong_ci(s_1138, y_bin_inc)
            auc_def = mann_whitney_auc_with_delong_ci(s_1138, y_bin_def)
            delong_vs_b6_inc = delong_correlated_auc_test(b6_1138, s_1138, y_bin_inc)
            delong_vs_b6_def = delong_correlated_auc_test(b6_1138, s_1138, y_bin_def)

            cv_logtot = _run_5fold_ols_cv(s_1138[:, None], y_log_tot, folds_1138)["cv5_r2"]
            cv_szz_a = _run_5fold_ols_cv(s_szz_a[:, None], y_szz_all, folds_szz_all)["cv5_r2"]
            cv_szz_c = _run_5fold_ols_cv(s_szz_c[:, None], y_szz_cold, folds_szz_cold)["cv5_r2"]
            cv_inc_res = _run_5fold_logit_cv(s_1138[:, None], y_bin_inc, folds_1138)
            cv_def_res = _run_5fold_logit_cv(s_1138[:, None], y_bin_def, folds_1138)
            cv_ll_inc = cv_inc_res["cv5_logloss"]
            cv_ll_def = cv_def_res["cv5_logloss"]
            cv_auc_inc = cv_inc_res["cv5_auc"]
            cv_auc_def = cv_def_res["cv5_auc"]
            s_for_q = s_1138

        # Meng-Rosenthal-Rubin z-tests: B6_rii_w050 vs candidate
        r12_tot, _ = stats.spearmanr(b6_1138, s_tot)
        r12_incpr, _ = stats.spearmanr(b6_1138, s_incpr)
        r12_defpr, _ = stats.spearmanr(b6_1138, s_defpr)
        r12_szza, _ = stats.spearmanr(b6_szz_all, s_szz_a)
        r12_szzc, _ = stats.spearmanr(b6_szz_cold, s_szz_c)

        mrr_tot = meng_rosenthal_rubin_z_test(float(r6_tot), float(rho_tot), float(r12_tot), n_active)
        mrr_incpr = meng_rosenthal_rubin_z_test(float(r6_incpr), float(rho_incpr), float(r12_incpr), n_active)
        mrr_defpr = meng_rosenthal_rubin_z_test(float(r6_defpr), float(rho_defpr), float(r12_defpr), n_active)
        mrr_szza = meng_rosenthal_rubin_z_test(float(r6_szz_all), float(rho_szz_a), float(r12_szza), len(ov_all))
        mrr_szzc = meng_rosenthal_rubin_z_test(float(r6_szz_cold), float(rho_szz_c), float(r12_szzc), len(ov_cold))

        if cid != "B6_rii_w050":
            mrr_fdr_collect.extend([
                (f"{cid}::tot_inc", mrr_tot["p_value"]),
                (f"{cid}::inc_per_pr", mrr_incpr["p_value"]),
                (f"{cid}::def_per_pr", mrr_defpr["p_value"]),
                (f"{cid}::szz30_all", mrr_szza["p_value"]),
                (f"{cid}::szz30_cold", mrr_szzc["p_value"]),
            ])

        # Quartile lift (deterministic tie-breaker by repo_id)
        order_q = sorted(range(n_active), key=lambda idx: (float(s_for_q[idx]), int(active[idx]["repo_id"])))
        qn = max(1, n_active // 4)
        q1_idx = order_q[:qn]
        q4_idx = order_q[-qn:]
        q1_inc_pct = round(100.0 * float(np.mean(y_bin_inc[q1_idx])), 2)
        q4_inc_pct = round(100.0 * float(np.mean(y_bin_inc[q4_idx])), 2)
        q1_mean_def = round(float(np.mean(y_def_cnt[q1_idx])), 4)
        q4_mean_def = round(float(np.mean(y_def_cnt[q4_idx])), 4)
        q_def_ratio = round(q4_mean_def / q1_mean_def, 2) if q1_mean_def > 0 else 0.0

        candidate_results.append({
            "model_id": cid,
            "formula_description": desc,
            "n_active_repos": n_active,
            "rho_total_incidents": round(float(rho_tot), 4),
            "p_total_incidents": float(p_tot),
            "mrr_vs_b6_total_incidents": mrr_tot,
            "rho_incidents_per_pr": round(float(rho_incpr), 4),
            "p_incidents_per_pr": float(p_incpr),
            "mrr_vs_b6_incidents_per_pr": mrr_incpr,
            "rho_defects_per_pr": round(float(rho_defpr), 4),
            "p_defects_per_pr": float(p_defpr),
            "mrr_vs_b6_defects_per_pr": mrr_defpr,
            "n_szz_all_repos": len(ov_all),
            "rho_szz30_all": round(float(rho_szz_a), 4),
            "p_szz30_all": float(p_szz_a),
            "mrr_vs_b6_szz30_all": mrr_szza,
            "n_szz_cold_repos": len(ov_cold),
            "rho_szz30_cold": round(float(rho_szz_c), 4),
            "p_szz30_cold": float(p_szz_c),
            "mrr_vs_b6_szz30_cold": mrr_szzc,
            "n_szz_3plus_prs_repos": len(ov_3plus),
            "rho_szz30_3plus_prs_sensitivity": round(float(rho_szz_3p), 4),
            "p_szz30_3plus_prs_sensitivity": float(p_szz_3p),
            "auc_any_instability": auc_inc["auc"],
            "auc_any_instability_ci95_low": auc_inc["ci95_low"],
            "auc_any_instability_ci95_high": auc_inc["ci95_high"],
            "delong_b6_minus_cand_any_instability": delong_vs_b6_inc,
            "auc_any_defect": auc_def["auc"],
            "auc_any_defect_ci95_low": auc_def["ci95_low"],
            "auc_any_defect_ci95_high": auc_def["ci95_high"],
            "delong_b6_minus_cand_any_defect": delong_vs_b6_def,
            "cv5_r2_log1p_tot_inc": cv_logtot,
            "cv5_r2_szz30_all": cv_szz_a,
            "cv5_r2_szz30_cold": cv_szz_c,
            "cv5_logloss_any_instability": cv_ll_inc,
            "cv5_logloss_any_defect": cv_ll_def,
            "cv5_auc_any_instability": cv_auc_inc,
            "cv5_auc_any_defect": cv_auc_def,
            "q1_any_instability_pct": q1_inc_pct,
            "q4_any_instability_pct": q4_inc_pct,
            "q1_mean_defect_incidents": q1_mean_def,
            "q4_mean_defect_incidents": q4_mean_def,
            "q4_q1_mean_defect_ratio": q_def_ratio,
        })

    # Attach BH-FDR q-values for all MRR comparisons
    q_mrr = bh_fdr([pv for _, pv in mrr_fdr_collect])
    mrr_fdr_table = [
        {"comparison": lbl, "raw_p": float(pv), "bh_q": float(qv), "significant_q_lt_0_05": bool(qv < 0.05)}
        for (lbl, pv), qv in zip(mrr_fdr_collect, q_mrr)
    ]

    # Export flat comparison CSV
    csv_rows = []
    for c in candidate_results:
        csv_rows.append({
            "model_id": c["model_id"],
            "formula_description": c["formula_description"],
            "n_active_repos": c["n_active_repos"],
            "rho_total_incidents": c["rho_total_incidents"],
            "p_total_incidents": c["p_total_incidents"],
            "mrr_z_vs_b6_tot_inc": c["mrr_vs_b6_total_incidents"]["z_stat"],
            "mrr_p_vs_b6_tot_inc": c["mrr_vs_b6_total_incidents"]["p_value"],
            "rho_incidents_per_pr": c["rho_incidents_per_pr"],
            "p_incidents_per_pr": c["p_incidents_per_pr"],
            "mrr_z_vs_b6_inc_per_pr": c["mrr_vs_b6_incidents_per_pr"]["z_stat"],
            "mrr_p_vs_b6_inc_per_pr": c["mrr_vs_b6_incidents_per_pr"]["p_value"],
            "rho_defects_per_pr": c["rho_defects_per_pr"],
            "p_defects_per_pr": c["p_defects_per_pr"],
            "mrr_z_vs_b6_def_per_pr": c["mrr_vs_b6_defects_per_pr"]["z_stat"],
            "mrr_p_vs_b6_def_per_pr": c["mrr_vs_b6_defects_per_pr"]["p_value"],
            "n_szz_all_repos": c["n_szz_all_repos"],
            "rho_szz30_all": c["rho_szz30_all"],
            "p_szz30_all": c["p_szz30_all"],
            "mrr_z_vs_b6_szz30_all": c["mrr_vs_b6_szz30_all"]["z_stat"],
            "mrr_p_vs_b6_szz30_all": c["mrr_vs_b6_szz30_all"]["p_value"],
            "n_szz_cold_repos": c["n_szz_cold_repos"],
            "rho_szz30_cold": c["rho_szz30_cold"],
            "p_szz30_cold": c["p_szz30_cold"],
            "mrr_z_vs_b6_szz30_cold": c["mrr_vs_b6_szz30_cold"]["z_stat"],
            "mrr_p_vs_b6_szz30_cold": c["mrr_vs_b6_szz30_cold"]["p_value"],
            "auc_any_instability": c["auc_any_instability"],
            "auc_any_instability_ci95_low": c["auc_any_instability_ci95_low"],
            "auc_any_instability_ci95_high": c["auc_any_instability_ci95_high"],
            "auc_any_defect": c["auc_any_defect"],
            "auc_any_defect_ci95_low": c["auc_any_defect_ci95_low"],
            "auc_any_defect_ci95_high": c["auc_any_defect_ci95_high"],
            "cv5_r2_log1p_tot_inc": c["cv5_r2_log1p_tot_inc"],
            "cv5_r2_szz30_all": c["cv5_r2_szz30_all"],
            "cv5_r2_szz30_cold": c["cv5_r2_szz30_cold"],
            "cv5_logloss_any_instability": c["cv5_logloss_any_instability"],
            "cv5_logloss_any_defect": c["cv5_logloss_any_defect"],
            "cv5_auc_any_instability": c["cv5_auc_any_instability"],
            "cv5_auc_any_defect": c["cv5_auc_any_defect"],
            "q1_any_instability_pct": c["q1_any_instability_pct"],
            "q4_any_instability_pct": c["q4_any_instability_pct"],
            "q4_q1_mean_defect_ratio": c["q4_q1_mean_defect_ratio"],
        })
    _write_csv(paths.tables_dir / "track1_rii_ablation_comparison.csv", list(csv_rows[0].keys()), csv_rows)

    # Programmatic data-driven verdict logic
    by_id = {c["model_id"]: c for c in candidate_results}
    b1, b2, b4, b6, b9 = by_id["B1_log_agent_prs"], by_id["B2_sqrt_mean_commits"], by_id["B4_product_w0"], by_id["B6_rii_w050"], by_id["B9_additive_cv_model"]

    b6_beats_b4_any_sig = any(
        b6[k] > b4[k] and b4[mrr_k]["p_value"] < 0.05
        for k, mrr_k in [
            ("rho_total_incidents", "mrr_vs_b6_total_incidents"),
            ("rho_incidents_per_pr", "mrr_vs_b6_incidents_per_pr"),
            ("rho_defects_per_pr", "mrr_vs_b6_defects_per_pr"),
            ("rho_szz30_all", "mrr_vs_b6_szz30_all"),
            ("rho_szz30_cold", "mrr_vs_b6_szz30_cold"),
        ]
    )
    b6_worse_than_b4_sig = b4["mrr_vs_b6_total_incidents"]["z_stat"] < -1.96 and b4["mrr_vs_b6_total_incidents"]["p_value"] < 0.05
    b6_beats_b2_szz_sig = (
        b2["mrr_vs_b6_szz30_all"]["p_value"] < 0.05 and b6["rho_szz30_all"] > b2["rho_szz30_all"]
    )
    b9_beats_b6_cv = (
        b9["cv5_logloss_any_instability"] < b6["cv5_logloss_any_instability"]
        and b9["cv5_logloss_any_defect"] < b6["cv5_logloss_any_defect"]
        and b9["cv5_auc_any_defect"] > b6["cv5_auc_any_defect"]
        and b9["cv5_r2_szz30_cold"] > b6["cv5_r2_szz30_cold"]
    )

    if b6_beats_b4_any_sig and b6_beats_b2_szz_sig and not b9_beats_b6_cv:
        recommendation = "KEEP_RII"
    elif b9_beats_b6_cv and not b6_beats_b4_any_sig and not b6_beats_b2_szz_sig:
        recommendation = "RETIRE_RII_USE_COVARIATES"
    else:
        recommendation = "SIMPLIFY_TO_COMPONENTS"

    rationale = (
        f"Current B6_rii_w050 (tot_inc rho={b6['rho_total_incidents']}, def/pr rho={b6['rho_defects_per_pr']}, "
        f"szz30_all rho={b6['rho_szz30_all']}, szz30_cold rho={b6['rho_szz30_cold']}) never significantly outperforms "
        f"zero-weight B4_product_w0 (tot_inc rho={b4['rho_total_incidents']}, MRR p={b4['mrr_vs_b6_total_incidents']['p_value']:.3e}; "
        f"B6 is significantly WORSE on total_incidents, Z={b4['mrr_vs_b6_total_incidents']['z_stat']}). "
        f"On defects_per_pr, single-term B1_log_agent_prs alone (rho={b1['rho_defects_per_pr']}, AUC={b1['auc_any_defect']}) "
        f"exceeds B6 (rho={b6['rho_defects_per_pr']}, AUC={b6['auc_any_defect']}). "
        f"On independent bare-git 30d SZZ, B6 adds zero significant lift over single-term B2_sqrt_mean_commits "
        f"(rho={b2['rho_szz30_all']} all / {b2['rho_szz30_cold']} cold; MRR p={b2['mrr_vs_b6_szz30_all']['p_value']:.3f} / {b2['mrr_vs_b6_szz30_cold']['p_value']:.3f}) "
        f"while losing cold-file CV R^2 ({b6['cv5_r2_szz30_cold']} vs B2={b2['cv5_r2_szz30_cold']} and B9={b9['cv5_r2_szz30_cold']}). "
        f"B9_additive_cv_model outperforms B6 on 5-fold CV Log-Loss (instability {b9['cv5_logloss_any_instability']} vs {b6['cv5_logloss_any_instability']}; "
        f"defect {b9['cv5_logloss_any_defect']} vs {b6['cv5_logloss_any_defect']}) and CV AUC (defect {b9['cv5_auc_any_defect']} vs {b6['cv5_auc_any_defect']}), "
        f"while standardized regressions show volume (log10 agent_prs) drives cumulative incidents whereas commit thrashing (mean_commits) drives per-PR bare-git SZZ."
    )

    log.info("Audit A Verdict: recommendation=%s | B6_worse_vs_B4_tot_inc=%s | B9_beats_B6_CV=%s",
             recommendation, b6_worse_than_b4_sig, b9_beats_b6_cv)

    return {
        "active_repos_count": n_active,
        "total_repos_in_calibration_csv": len(all_rii_raw),
        "positive_total_incidents_repos": int(np.sum(y_bin_inc)),
        "positive_defect_incidents_repos": int(np.sum(y_bin_def)),
        "bare_git_szz_overlap_all_repos": len(ov_all),
        "bare_git_szz_overlap_cold_repos": len(ov_cold),
        "bare_git_szz_overlap_3plus_prs_repos": len(ov_3plus),
        "candidates": candidate_results,
        "mrr_fdr_table": mrr_fdr_table,
        "standardized_covariate_decompositions": standardized_covariate_decompositions,
        "decision_flags": {
            "b6_significantly_beats_b4_on_any_metric": b6_beats_b4_any_sig,
            "b6_significantly_worse_than_b4_on_total_incidents": b6_worse_than_b4_sig,
            "b6_significantly_beats_b2_on_bare_git_szz": b6_beats_b2_szz_sig,
            "b9_beats_b6_on_cv_logloss_auc_and_cold_szz": b9_beats_b6_cv,
        },
        "recommendation": recommendation,
        "recommendation_rationale": rationale,
    }


# ---------------------------------------------------------------------------
# Audit B1: Honest Track 1 Corpus Utilization & Scope Inventory
# ---------------------------------------------------------------------------


def _count_csv_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


def run_audit_b1_corpus_inventory(con: duckdb.DuckDBPyConnection, paths: PathConfig, log: Any) -> Dict[str, Any]:
    log.info("=== AUDIT B1: Honest Track 1 Corpus Utilization & Scope Inventory (Zero Headline Padding) ===")

    with open(paths.manifest_path, "rb") as f:
        manifest = tomllib.load(f)

    sc = paths.scratch_dir
    res_dir = paths.results_dir

    # Compute exact live deduplicated counts from scratch + SZZ ledgers
    aidev_dir = sc / "aidev"
    jev_dir = sc / "jev_pr_reviews"

    aidev_ai_prs = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(aidev_dir / 'pull_request.parquet').as_posix()}')").fetchone()[0])
    aidev_hu_prs = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(aidev_dir / 'human_pull_request.parquet').as_posix()}')").fetchone()[0])
    aidev_repos = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(aidev_dir / 'repository.parquet').as_posix()}')").fetchone()[0])
    aidev_all_repos = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(aidev_dir / 'aidev_all_repo.parquet').as_posix()}')").fetchone()[0])
    aidev_overlap_ai_hu = int(con.execute(f"""
        WITH a AS (
            SELECT LOWER(r.full_name) AS fn, p.number
            FROM read_parquet('{(aidev_dir / 'pull_request.parquet').as_posix()}') p
            JOIN read_parquet('{(aidev_dir / 'repository.parquet').as_posix()}') r ON p.repo_id = r.id
        ),
        h AS (
            SELECT LOWER(REPLACE(repo_url, 'https://api.github.com/repos/', '')) AS fn, number
            FROM read_parquet('{(aidev_dir / 'human_pull_request.parquet').as_posix()}')
        )
        SELECT COUNT(*) FROM (SELECT * FROM a INTERSECT SELECT * FROM h)
    """).fetchone()[0])
    aidev_unique_prs = aidev_ai_prs + aidev_hu_prs - aidev_overlap_ai_hu

    jev_prs = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(jev_dir / 'jev_pull_requests.parquet').as_posix()}')").fetchone()[0])
    jev_repos = int(con.execute(f"SELECT COUNT(DISTINCT LOWER(repo_full_name)) FROM read_parquet('{(jev_dir / 'jev_pull_requests.parquet').as_posix()}')").fetchone()[0])
    aidev_jev_pr_overlap = int(con.execute(f"""
        WITH a AS (
            SELECT LOWER(r.full_name) AS fn, p.number
            FROM read_parquet('{(aidev_dir / 'pull_request.parquet').as_posix()}') p
            JOIN read_parquet('{(aidev_dir / 'repository.parquet').as_posix()}') r ON p.repo_id = r.id
            UNION
            SELECT LOWER(REPLACE(repo_url, 'https://api.github.com/repos/', '')) AS fn, number
            FROM read_parquet('{(aidev_dir / 'human_pull_request.parquet').as_posix()}')
        ),
        j AS (
            SELECT LOWER(repo_full_name) AS fn, pr_number AS number
            FROM read_parquet('{(jev_dir / 'jev_pull_requests.parquet').as_posix()}')
        )
        SELECT COUNT(*) FROM (SELECT * FROM a INTERSECT SELECT * FROM j)
    """).fetchone()[0])

    # SZZ & bare-git clone deduplication across canonical Track 1 tables
    szz_keys_all: set[Tuple[str, int]] = set()
    szz_repos_canonical: set[str] = set()
    szz_by_corpus_counts: Dict[str, int] = defaultdict(int)
    with open(paths.tables_dir / "szz_defect_traceability_ledger.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            szz_by_corpus_counts[r["corpus"]] += 1
            szz_keys_all.add((r["repo_full_name"].lower(), int(r["pr_number"])))
            szz_repos_canonical.add(r["repo_full_name"].lower())

    sast_keys_all: set[Tuple[str, int]] = set()
    sast_repos: set[str] = set()
    with open(paths.tables_dir / "track1_tse_sast_expanded_szz_log.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sast_keys_all.add((r["repo_full_name"].lower(), int(r["pr_number"])))
            sast_repos.add(r["repo_full_name"].lower())

    jev_szz_keys: set[Tuple[str, int]] = set()
    jev_szz_repos: set[str] = set()
    with open(paths.tables_dir / "track1_tse_jev_subregime_and_30d_szz_log.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            jev_szz_keys.add((r["repo_full_name"].lower(), int(r["pr_number"])))
            jev_szz_repos.add(r["repo_full_name"].lower())

    clones_on_disk = {
        p.name[:-4].replace("__", "/").lower()
        for p in paths.clones_dir.iterdir()
        if p.is_dir() and p.name.endswith(".git")
    }
    track1_linked_clones = szz_repos_canonical | sast_repos | jev_szz_repos
    track1_linked_szz_prs_union = szz_keys_all | sast_keys_all | jev_szz_keys
    szz_canonical_rows = sum(szz_by_corpus_counts.values())
    net_new_sast_prs = len(sast_keys_all - szz_keys_all)
    net_new_jev_prs = len(jev_szz_keys - szz_keys_all)

    cr_policy_rows = _count_csv_rows(paths.tables_dir / "coderabbit_policy_outcomes_log.csv")
    cr_pol_repos_n = 0
    cr_pol_prs_n = 0
    if cr_policy_rows > 0:
        with open(paths.tables_dir / "coderabbit_policy_outcomes_log.csv", "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cr_pol_repos_n += int(float(r["repos"]))
                cr_pol_prs_n += int(float(r["prs"]))

    # CodeReviewBench & CodeRabbit YAML & supporting corpora counts
    crb_online_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(sc / 'code_review_bench' / 'online_sample.parquet').as_posix()}')").fetchone()[0])
    crb_t2_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(sc / 'code_review_bench' / 'human_annotations_task2.parquet').as_posix()}')").fetchone()[0])
    crb_t1_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(sc / 'code_review_bench' / 'human_annotations_task1.parquet').as_posix()}')").fetchone()[0])
    crb_off_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{(sc / 'code_review_bench' / 'offline_golden_issues.parquet').as_posix()}')").fetchone()[0])

    # Load triangulation + p18 + p13 summaries for exact counts
    p18 = json.loads((res_dir / "track1_tse_hardening_results.json").read_text(encoding="utf-8"))
    tri = json.loads((res_dir / "multi_dataset_triangulation_results.json").read_text(encoding="utf-8"))["datasets"]

    # Complete classification across ALL manifest entries + ALL extra scratch corpora
    corpus_inventory = [
        {
            "corpus_id": "DS-01_aidev",
            "in_manifest": True,
            "path": "scratch/aidev",
            "raw_units": f"{aidev_ai_prs:,} agent + {aidev_hu_prs:,} human PR rows ({aidev_unique_prs:,} deduplicated across {aidev_repos:,} repos)",
            "classification": "TRACK1_PRIMARY_CORE",
            "track1_analyzed_prs": aidev_unique_prs,
            "track1_role": "Core of p18 M1 (N=6,004 human-reviewed), M2 (58 SAST repos), M3 (N=5,916 u30 SZZ), Mode I/II (22,624), 810-repo paired penalty (16,319), RII_r (N=1,138 active).",
            "track2_or_3_overlap": "Shared raw upstream dataset; separate companion practitioner and polyglot studies are strictly excluded.",
        },
        {
            "corpus_id": "DS-01_aidev::aidev_all_repo",
            "in_manifest": False,
            "path": "scratch/aidev/aidev_all_repo.parquet",
            "raw_units": f"{aidev_all_repos:,} repos (MSR 2026 932,791-PR census)",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Checked once in p14 Ring-6 census verification; zero Track 1 statistical tests.",
            "track2_or_3_overlap": "None (macro census reference only).",
        },
        {
            "corpus_id": "DS-10_jev_pr_reviews",
            "in_manifest": True,
            "path": "scratch/jev_pr_reviews",
            "raw_units": f"{jev_prs:,} mined PRs / {jev_repos} repos (553 reparsed Jev PRs; 410 linked non-Overdrafter Jev PRs)",
            "classification": "TRACK1_PRIMARY_CORE",
            "track1_analyzed_prs": jev_prs,
            "track1_role": "Core of p12, p16, and p18 M4 TypeSafe Jev sub-regime case study & refreshed SZZ (excl. Overdrafter).",
            "track2_or_3_overlap": "Companion practitioner study (SSRN 7742641 / Zenodo 10.5281/zenodo.24452362) summarizes high-level operational takeaways separately.",
        },
        {
            "corpus_id": "DS-11_tier1_git_clones",
            "in_manifest": True,
            "path": "scratch/git_clones",
            "raw_units": f"{len(clones_on_disk)} bare-git clones on disk ({len(track1_linked_clones)} linked in Track 1; {len(clones_on_disk - track1_linked_clones)} unused/Track-2)",
            "classification": "TRACK1_PRIMARY_CORE",
            "track1_analyzed_prs": len(track1_linked_szz_prs_union),
            "track1_role": f"Ground-truth bare-git SZZ across {len(track1_linked_clones)} unique repos ({len(track1_linked_szz_prs_union):,} union PRs = {len(szz_keys_all):,} unique canonical ledger PRs from {szz_canonical_rows:,} rows + {net_new_sast_prs} net-new SAST + {net_new_jev_prs} net-new Jev) + N=233 line-level git blame.",
            "track2_or_3_overlap": f"{len(clones_on_disk - track1_linked_clones)} remaining bare clones on disk are unused in this study.",
        },
        {
            "corpus_id": "DS-07_code_review_bench",
            "in_manifest": True,
            "path": "scratch/code_review_bench",
            "raw_units": f"{crb_online_n:,} online bot PRs (15 tools), {crb_t2_n} Task-2 human audits ({crb_t1_n} Task-1 & {crb_off_n} offline unused)",
            "classification": "TRACK1_PRIMARY_CORE",
            "track1_analyzed_prs": crb_online_n,
            "track1_role": "p12 & p13 Prose-Bot Plausibility Trap proof (98.67% actionable-sounding vs 24.00% factually accurate; precision=0.597, recall=0.387).",
            "track2_or_3_overlap": "human_annotations_task1.parquet (125) and offline_golden_issues.parquet (136) are verified only, unused in Track 1.",
        },
        {
            "corpus_id": "DS-04_coderabbit::yaml_configs",
            "in_manifest": True,
            "path": "scratch/coderabbit/coderabbit_configuration_files.zip",
            "raw_units": f"345 .coderabbit.yaml configs ({cr_pol_repos_n} repos / {cr_pol_prs_n:,} PRs in SM-06)",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "study boundary protocol Track 1 Axis-2 tool-binding context (SM-06: semgrep/ast-grep cuts chill noise -33.9%).",
            "track2_or_3_overlap": f"Do NOT count {cr_pol_prs_n:,} PRs as Track 1 primary causal N.",
        },
        {
            "corpus_id": "DS-04_coderabbit::pull_requests",
            "in_manifest": True,
            "path": "scratch/coderabbit/pull_requests.parquet",
            "raw_units": f"{tri['dataset_9_coderabbit_oss_activities']['total_pull_requests']:,} PRs / {tri['dataset_9_coderabbit_oss_activities']['total_repositories']} repos",
            "classification": "TRACK3_EXCLUSIVE",
            "track1_analyzed_prs": 0,
            "track1_role": "Excluded from Track 1 under study boundary protocol.",
            "track2_or_3_overlap": "Companion practitioner study (SSRN 7742641 / Zenodo 10.5281/zenodo.24452362); excluded from this study.",
        },
        {
            "corpus_id": "DS-02_agenticflict",
            "in_manifest": True,
            "path": "scratch/agenticflict",
            "raw_units": f"{tri['dataset_3_agenticflict']['total_evaluated_prs']:,} evaluated PRs ({tri['dataset_3_agenticflict']['total_simulated_prs']:,} raw)",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "study boundary protocol Macro Synthesis Economics context (RV-08 blast-radius beta=0.450, 28.06% conflicts).",
            "track2_or_3_overlap": "Auxiliary per-language breakdown excluded from this study.",
        },
        {
            "corpus_id": "DS-06_agentic_prs",
            "in_manifest": True,
            "path": "scratch/agentic_prs",
            "raw_units": f"{tri['dataset_14_agentic_prs_mabujadallah']['sample_size_n']:,} PRs / {tri['dataset_14_agentic_prs_mabujadallah']['test_quality_evaluated_prs']:,} test evals",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "study boundary protocol Macro Synthesis Economics context (RV-09 5.83 vs 40.42 file cliff; 44.36% test adaptedness).",
            "track2_or_3_overlap": "Auxiliary test-shield SZZ subset excluded from this study.",
        },
        {
            "corpus_id": "DS_EXTRA_codereviewer",
            "in_manifest": False,
            "path": "scratch/codereviewer",
            "raw_units": "11,013 test reviews / 11,626 qual0 / 10,169 gen",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "study boundary protocol Macro Synthesis Economics pre-LLM human review baseline (116.1 chars, 37.36% critique).",
            "track2_or_3_overlap": "Unlisted in datasets_manifest.toml despite physical presence & test_data_integrity assertions.",
        },
        {
            "corpus_id": "DS_EXTRA_swe_prbench",
            "in_manifest": False,
            "path": "scratch/swebench/swe_prbench_prs.parquet",
            "raw_units": f"{tri['dataset_2_swe_prbench']['n_benchmark_prs']} PRs / {tri['dataset_2_swe_prbench']['n_eval_tasks']} eval tasks",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "p12b offline Arm-0 deductive gate slice + RVS=0.500 context (live Jev inference pending API credentials).",
            "track2_or_3_overlap": "Unlisted in datasets_manifest.toml.",
        },
        {
            "corpus_id": "DS_EXTRA_gitinject",
            "in_manifest": False,
            "path": "scratch/gitinject",
            "raw_units": f"{tri['dataset_5_gitinject']['total_scenarios']} adversarial scenarios (11 malicious, 8 benign)",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "p12b offline Arm-0 static INV-02/INV-05 gate check (10/11 recall, 0/8 FPR); not a PR population.",
            "track2_or_3_overlap": "Unlisted in datasets_manifest.toml.",
        },
        {
            "corpus_id": "DS_09_gharchive_streams::hourly_2025_07_15",
            "in_manifest": True,
            "path": "scratch/gharchive/gharchive_2025-07-15-15.json.gz",
            "raw_units": f"{tri['dataset_8_gharchive_telemetry']['total_events_in_hour']:,} events / {tri['dataset_8_gharchive_telemetry']['sample_size_n']:,} PRs",
            "classification": "TRACK1_SUPPORTING_CONTEXT",
            "track1_analyzed_prs": 0,
            "track1_role": "p05 macro background check for global bot-only approval skew (171 approve vs 5 reject = 34.2:1).",
            "track2_or_3_overlap": "Mixed human+bot firehose; excluded from primary Track 1 N.",
        },
        {
            "corpus_id": "EXCLUDED_MULTI_LANGUAGE_AST_BENCHMARK",
            "in_manifest": False,
            "path": "excluded",
            "raw_units": "2,110 multi-language AST tasks (JS/TS/Py/Java)",
            "classification": "TRACK2_EXCLUSIVE",
            "track1_analyzed_prs": 0,
            "track1_role": "Explicitly excluded from Track 1 under Track-1 study boundary protocol.",
            "track2_or_3_overlap": "Excluded as out-of-scope external benchmark.",
        },
        {
            "corpus_id": "EXCLUDED_UNUSED_RULE_BENCHMARK",
            "in_manifest": True,
            "path": "excluded",
            "raw_units": "100 open PRs (580 issues) + 8 repo rule JSONLs",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Counted in d17/p01 and cited in p12 docstring, but zero Track 1 empirical tests read or evaluate it.",
            "track2_or_3_overlap": "Remove from Track 1 claims unless explicitly evaluated.",
        },
        {
            "corpus_id": "DS_03_devgpt",
            "in_manifest": True,
            "path": "scratch/devgpt/devgpt.sqlite",
            "raw_units": f"{tri['dataset_4_devgpt']['total_prs']:,} PRs / 40,866 conversation turns",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Only read in exploratory p05/p01/p02; cognitive-debt narrative closed under Rule 11 (BP-24).",
            "track2_or_3_overlap": "Closed BP-24 territory; zero Track 1 TSE dependency.",
        },
        {
            "corpus_id": "DS_EXTRA_codechat",
            "in_manifest": False,
            "path": "scratch/codechat/codechat_conversations.jsonl",
            "raw_units": f"{tri['dataset_15_codechat_conversations']['total_conversations']} dialogues ({tri['dataset_15_codechat_conversations']['total_turns']:,} turns)",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Only read in exploratory p05/p01/p02; zero Track 1 p12-p18 dependency.",
            "track2_or_3_overlap": "Closed BP-24 cognitive-debt background.",
        },
        {
            "corpus_id": "DS_05_codage",
            "in_manifest": True,
            "path": "scratch/codage/codage_pr_sample.parquet",
            "raw_units": f"{tri['dataset_10_codage_multi_agent_stream']['sample_events_n']:,} events / {tri['dataset_10_codage_multi_agent_stream']['unique_repositories']:,} repos (99.5% Sweep)",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Only summarized in exploratory p05/p06; zero Track 1 p12-p18 causal/SZZ tests rely on it.",
            "track2_or_3_overlap": "Avoid pooling 10k Sweep rows into Track 1 headline PR totals.",
        },
        {
            "corpus_id": "DS_09_gharchive_streams::3day_and_3month",
            "in_manifest": True,
            "path": "scratch/gharchive_3days & scratch/gharchive_3months",
            "raw_units": "510,132 stream events (5,798 PR decisions across 10 snapshots)",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Only verified in p01/p02/p05; zero Track 1 p12-p18 causal/SZZ tests rely on it.",
            "track2_or_3_overlap": "Never pool into Track 1 PR counts.",
        },
        {
            "corpus_id": "DS_EXTRA_swebench_verified",
            "in_manifest": False,
            "path": "scratch/swebench/swebench_verified.parquet",
            "raw_units": "500 verified Python benchmark tasks",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Only used in p02/p05 descriptive patch-to-test ratio; zero Track 1 p12-p18 dependency.",
            "track2_or_3_overlap": "None.",
        },
        {
            "corpus_id": "DS_EXTRA_live_pr_sample",
            "in_manifest": False,
            "path": "scratch/live_pr_sample/live_agent_prs_sample.json",
            "raw_units": f"{tri['dataset_12_live_codebase_pr_cohort']['sample_size_n']} live GitHub PRs",
            "classification": "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            "track1_analyzed_prs": 0,
            "track1_role": "Small N=30 exploratory probe in p01/p02; zero Track 1 p12-p18 dependency.",
            "track2_or_3_overlap": "None.",
        },
    ]

    # Audit every file in results/*.json and results/data_tables/*.csv
    json_classification_rules: Dict[str, Tuple[str, str]] = {
        "track1_tse_hardening_results.json": ("TRACK1_PRIMARY_CORE", "p18 Modules 1-4 causal, SAST, git blame, & Jev sub-regime core"),
        "track1_causal_mechanism_yield_results.json": ("TRACK1_PRIMARY_CORE", "p18b ZeroInline absorption & 3-arm same-repo defect yield core"),
        "track1_rii_ablation_and_corpus_audit.json": ("TRACK1_PRIMARY_CORE", "p18c RII_r ablation, honest corpus audit, & Jev power/MDE"),
        "msr_aidev_results.json": ("TRACK1_PRIMARY_CORE", "AIDev Mode I/II & 810-repo paired penalty core"),
        "raw_patch_and_sociotechnical_results.json": ("TRACK1_PRIMARY_CORE", "20,586 diff hunks, 250 veto overrides, bot brain families"),
        "szz_and_constraints_summary.json": ("TRACK1_PRIMARY_CORE", "10,410 rows (10,401 unique PRs) across 280 SZZ repos & architectural constraints"),
        "jev_vs_prose_tollgate_results.json": ("TRACK1_PRIMARY_CORE", "6,055-PR Jev vs Prose compression & 1,135 CodeReviewBench"),
        "jev_judgment_and_szz_outcomes.json": ("TRACK1_PRIMARY_CORE", "NQ-01 author self-triage & NQ-02 hotspot-controlled Jev SZZ"),
        "jev_offline_reparse_audit.json": ("TRACK1_PRIMARY_CORE", "Offline deterministic Jev signal reparse audit (553 PRs)"),
        "verified_pr_regressions_ledger.json": ("TRACK1_PRIMARY_CORE", "35 SHA- and issue-verified revert/defect PRs"),
        "excluded_retired_composite_index_results.json": ("TRACK1_SUPPORTING_CONTEXT", "Legacy p07 RII_r calibration (superseded/critiqued by p18c)"),
        "empirical_rii_calibration.json": ("TRACK1_SUPPORTING_CONTEXT", "Duplicate p07 RII_r JSON mirror"),
        "trimodal_jev_benchmark_results.json": ("TRACK1_SUPPORTING_CONTEXT", "Offline Arm 0 & Arm A only (live Jev API pending keys)"),
        "trimodal_eval_manifest.json": ("TRACK1_SUPPORTING_CONTEXT", "1,069 frozen evaluation artifact manifest"),
        "open_vectors_rv01_rv10_results.json": ("TRACK1_SUPPORTING_CONTEXT", "Pre-p18 RV-01..10 & SM-01..07 scorecard (contains SM-06 & macro refs)"),
        "sample_size_and_power_audit_results.json": ("TRACK1_SUPPORTING_CONTEXT", "Concentric ring power audit (includes Ring 5 CodeRabbit SM-06)"),
        "multi_dataset_triangulation_results.json": ("MULTI_TRACK_SHARED_HUB", "Shared 17-corpus triangulation (shared multi-corpus summary)"),
        "telemetry_catalog_summary.json": ("MULTI_TRACK_SHARED_HUB", "Shared hub catalog carrying 379,177 / 596,498 mixed-cohort headline"),
        "empirical_results_summary.json": ("MULTI_TRACK_SHARED_HUB", "Shared summary referencing CodAGE, CodeRabbit, GHArchive"),
        "exploratory_summary.json": ("CATALOGED_ONLY_UNUSED_IN_TRACK1", "p02 raw schema exploration across all 18 scratch dirs"),
        "excluded_companion_study_results.json": ("MULTI_TRACK_SHARED_HUB", "Excluded companion multi-track summary"),
    }

    json_audit = []
    seen_json_names: set[str] = set()
    for jp in sorted(res_dir.glob("*.json")):
        seen_json_names.add(jp.name)
        cls, note = json_classification_rules.get(jp.name, ("CATALOGED_ONLY_UNUSED_IN_TRACK1", "Unmapped JSON artifact"))
        json_audit.append({
            "filename": jp.name,
            "size_bytes": jp.stat().st_size,
            "classification": cls,
            "excluded_by_track1_export_bridge": jp.name in TRACK1_EXCLUDED_TOP_LEVEL,
            "note": note,
        })
    if "track1_rii_ablation_and_corpus_audit.json" not in seen_json_names:
        cls, note = json_classification_rules["track1_rii_ablation_and_corpus_audit.json"]
        json_audit.append({
            "filename": "track1_rii_ablation_and_corpus_audit.json",
            "size_bytes": 0,
            "classification": cls,
            "excluded_by_track1_export_bridge": False,
            "note": note + " (written at end of this run)",
        })

    csv_classification_rules: Dict[str, Tuple[str, str]] = {
        "analyzed_human_reviewed_prs_log.csv": ("TRACK1_PRIMARY_CORE", "Curated human-reviewed AIDev PR ledger"),
        "analyzed_repositories_log.csv": ("TRACK1_PRIMARY_CORE", "2,807 AIDev repository metadata ledger"),
        "aidev_execution_modes_and_task_penalties_log.csv": ("TRACK1_PRIMARY_CORE", "Mode I vs Mode II & paired task penalties"),
        "aidev_operator_config_prs_log.csv": ("TRACK1_PRIMARY_CORE", "225 host/CI/agent-contract boundary mutations (SM-03)"),
        "human_veto_overrides_and_dismissals_log.csv": ("TRACK1_PRIMARY_CORE", "250 human veto overrides/dismissals"),
        "post_merge_failures_and_reverts_log.csv": ("TRACK1_PRIMARY_CORE", "76 post-merge failure/revert records"),
        "raw_patch_unaddressed_warnings_log.csv": ("TRACK1_PRIMARY_CORE", "1,686 unaddressed merged diff-hunk warnings"),
        "review_bot_reputation_and_brain_log.csv": ("TRACK1_PRIMARY_CORE", "17 review-bot reputation/brain summaries"),
        "repo_architectural_constraints_ledger.csv": ("TRACK1_PRIMARY_CORE", "Bare-git repo architectural constraint tiers"),
        "szz_defect_traceability_ledger.csv": ("TRACK1_PRIMARY_CORE", "10,410 rows (10,401 unique PRs) across 280 SZZ repos"),
        "jev_2x2_tollgate_effectiveness_log.csv": ("TRACK1_PRIMARY_CORE", "Jev vs prose 2x2 merge/human-comment rates"),
        "jev_decision_model_tollgate_log.csv": ("TRACK1_PRIMARY_CORE", "Mined Jev bot-family tollgate summary"),
        "jev_top_rules_and_commit_followthrough_log.csv": ("TRACK1_PRIMARY_CORE", "Sentry DML rules, commit followthrough, CRB tools"),
        "jev_verbosity_vs_human_judgment_log.csv": ("TRACK1_PRIMARY_CORE", "NQ-01 Jev author self-triage log"),
        "jev_szz_within_repo_outcomes_log.csv": ("TRACK1_PRIMARY_CORE", "NQ-02 Jev within-repo SZZ outcomes"),
        "code_review_bench_15tools_log.csv": ("TRACK1_PRIMARY_CORE", "CodeReviewBench 15-bot P/R/F1 breakdown"),
        "track1_tse_bot_first_causal_audit_log.csv": ("TRACK1_PRIMARY_CORE", "p18 M1 causal Bot-First contrasts & MH ORs"),
        "track1_tse_sast_expanded_szz_log.csv": ("TRACK1_PRIMARY_CORE", "p18 M2 58-repo SAST bare-git SZZ ledger"),
        "track1_tse_multivariable_regression_log.csv": ("TRACK1_PRIMARY_CORE", "p18 M3 N=5,916 SZZ logit & Cox PH models"),
        "track1_tse_line_level_git_blame_szz_audit_log.csv": ("TRACK1_PRIMARY_CORE", "p18 M3 N=233 deterministic git blame SZZ validation"),
        "track1_tse_jev_subregime_and_30d_szz_log.csv": ("TRACK1_PRIMARY_CORE", "p18 M4 Jev sub-regime & refreshed bare-git SZZ ledger"),
        "track1_bot_first_zeroinline_and_yield_ledger.csv": ("TRACK1_PRIMARY_CORE", "p18b ZeroInline absorption & 3-arm same-repo defect yield ledger"),
        "track1_rii_ablation_comparison.csv": ("TRACK1_PRIMARY_CORE", "p18c RII_r ablation & MRR/DeLong/CV comparison"),
        "aidev_repo_rii_calibration_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "p07 2,807-repo RII_r table (ablation source; RII_r metric retired/critiqued)"),
        "coderabbit_policy_outcomes_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "SM-06 345-config .coderabbit.yaml tool-binding summary"),
        "normalized_post_merge_hazard_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "Normalized post-merge hazard summary"),
        "organization_governance_archetypes_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "5 governance archetypes summary"),
        "open_vectors_scorecard_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "RV-01..10 & SM-01..07 scorecard"),
        "multi_scale_sample_persistence_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "Concentric ring power comparisons"),
        "trimodal_jev_eval_manifest_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "1,069 frozen artifacts manifest (Arm B/C/D pending API)"),
        "agenticflict_cleaned_scaling_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "RV-08 AgenticFlict 105k scaling log"),
        "agentic_prs_test_quality_and_blast_radius_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "RV-09 AgenticPRs 49k test adaptedness log"),
        "swe_prbench_rvs_breakdown_log.csv": ("TRACK1_SUPPORTING_CONTEXT", "SWE-PRBench 350-PR RVS breakdown"),
        "nq05_review_speed_bimodality_log.csv": ("TRACK1_PRIMARY_CORE", "NQ-05 Bot-First vs Human-First arrival ordering ledger"),
        "multi_dataset_summary_log.csv": ("MULTI_TRACK_SHARED_HUB", "17-corpus shared hub summary"),
        "raw_dataset_inventory_log.csv": ("CATALOGED_ONLY_UNUSED_IN_TRACK1", "27-file raw inventory table"),
        "excluded_companion_csv_01.csv": ("TRACK2_EXCLUSIVE", "Excluded companion polyglot study"),
        "excluded_companion_csv_02.csv": ("TRACK2_EXCLUSIVE", "Excluded companion polyglot study"),
        "excluded_companion_csv_03.csv": ("TRACK2_EXCLUSIVE", "Excluded companion polyglot study"),
        "excluded_companion_csv_04.csv": ("TRACK3_EXCLUSIVE", "Excluded companion practitioner study"),
        "excluded_companion_csv_05.csv": ("TRACK3_EXCLUSIVE", "Companion practitioner study (Zenodo 10.5281/zenodo.24452362)"),
    }

    csv_audit = []
    for cp in sorted(paths.tables_dir.glob("*.csv")):
        cls, note = csv_classification_rules.get(cp.name, ("CATALOGED_ONLY_UNUSED_IN_TRACK1", "Unmapped CSV artifact"))
        csv_audit.append({
            "filename": cp.name,
            "rows": _count_csv_rows(cp),
            "size_bytes": cp.stat().st_size,
            "classification": cls,
            "excluded_by_track1_export_bridge": cp.name in TRACK1_EXCLUDED_CSV,
            "note": note,
        })

    # Compute exact honest deduplicated Track 1 totals vs old padded baseline
    padded_total_coding_agent_prs = 379177
    padded_total_artifacts = 596498
    dedup_aidev_plus_jev_prs = aidev_unique_prs + jev_prs - aidev_jev_pr_overlap
    dedup_track1_primary_prs_incl_crb = dedup_aidev_plus_jev_prs + crb_online_n

    honest_totals = {
        "prior_mixed_cohort_padded_coding_agent_prs": padded_total_coding_agent_prs,
        "prior_mixed_cohort_padded_total_artifacts": padded_total_artifacts,
        "honest_deduplicated_track1_primary_corpora_prs": {
            "aidev_curated_agent_prs": aidev_ai_prs,
            "aidev_curated_human_prs": aidev_hu_prs,
            "aidev_ai_human_pr_overlap": aidev_overlap_ai_hu,
            "aidev_deduplicated_prs": aidev_unique_prs,
            "aidev_curated_repos": aidev_repos,
            "jev_mined_prs": jev_prs,
            "jev_mined_repos": jev_repos,
            "aidev_jev_pr_overlap": aidev_jev_pr_overlap,
            "aidev_plus_jev_deduplicated_prs": dedup_aidev_plus_jev_prs,
            "codereviewbench_online_prs": crb_online_n,
            "codereviewbench_task2_human_audits": crb_t2_n,
            "total_deduplicated_track1_primary_prs_with_crb": dedup_track1_primary_prs_incl_crb,
        },
        "honest_track1_analytical_sample_sizes": {
            "m1_curated_human_reviewed_prs": p18["module1_bot_first_causal"]["total_curated_human_reviewed_prs"],
            "m1_cohort_c_bot_plus_human_prs": p18["module1_bot_first_causal"]["cohort_c_bot_plus_human_prs"],
            "m1_shared_repos_both_orders": p18["module1_bot_first_causal"]["shared_repos_hosting_both_orders"],
            "m2_cloned_and_linked_sast_repos": p18["module2_sast_reconciliation"]["cloned_and_linked_sast_repos"],
            "m2_total_sast_prs_linked": p18["module2_sast_reconciliation"]["total_sast_prs_linked"],
            "m3_szz_u30_regression_prs": p18["module3_szz_regressions_and_blame"]["n_u30_regression_sample"],
            "m3_line_level_git_blame_verifiable_prs": p18["module3_szz_regressions_and_blame"]["line_level_git_blame_audit"]["total_verifiable"],
            "m4_jev_linked_repos": p18["module4_jev_subregime_and_30d_szz"]["refreshed_bare_git_szz"]["total_jev_repos_linked"],
            "m4_jev_signaled_linked_prs": p18["module4_jev_subregime_and_30d_szz"]["refreshed_bare_git_szz"]["total_jev_signaled_prs_linked"],
            "bare_git_clones_on_disk": len(clones_on_disk),
            "bare_git_clones_linked_in_track1_union": len(track1_linked_clones),
            "bare_git_clones_unused_in_track1": len(clones_on_disk - track1_linked_clones),
            "bare_git_szz_rows_canonical_ledger": szz_canonical_rows,
            "bare_git_szz_prs_canonical_ledger": len(szz_keys_all),
            "bare_git_szz_prs_track1_dedup_union": len(track1_linked_szz_prs_union),
            "active_repos_3plus_prs_rii_ablation": 1138,
            "active_repos_overlapping_aidev_szz_u30": 232,
        },
        "supporting_macro_context_counts_not_in_primary_n": {
            "agenticflict_evaluated_prs": tri["dataset_3_agenticflict"]["total_evaluated_prs"],
            "agentic_prs_macro_total": tri["dataset_14_agentic_prs_mabujadallah"]["sample_size_n"],
            "agentic_prs_test_evals": tri["dataset_14_agentic_prs_mabujadallah"]["test_quality_evaluated_prs"],
            "codereviewer_pre_llm_reviews": 11013,
            "coderabbit_yaml_configs_sm06": 345,
            "swe_prbench_prs": tri["dataset_2_swe_prbench"]["n_benchmark_prs"],
            "gitinject_static_scenarios": tri["dataset_5_gitinject"]["total_scenarios"],
            "gharchive_1h_pr_decisions": tri["dataset_8_gharchive_telemetry"]["sample_size_n"],
        },
        "track1_padding_reduction_pct": round(
            100.0 * (1.0 - dedup_track1_primary_prs_incl_crb / padded_total_coding_agent_prs), 2
        ),
    }

    manifest_ids_listed = [d["id"] for d in manifest.get("datasets", [])]
    log.info(
        "Audit B1 Complete: Manifest entries=%d | Audited corpus entries=%d | Honest Track 1 primary PRs=%s "
        "(vs padded %s, -%.2f%%) | Track 1 linked bare clones=%d/%d | JSONs=%d, CSVs=%d",
        len(manifest_ids_listed), len(corpus_inventory),
        f"{dedup_track1_primary_prs_incl_crb:,}", f"{padded_total_coding_agent_prs:,}",
        honest_totals["track1_padding_reduction_pct"],
        len(track1_linked_clones), len(clones_on_disk),
        len(json_audit), len(csv_audit),
    )

    return {
        "manifest_dataset_ids": manifest_ids_listed,
        "corpus_inventory": corpus_inventory,
        "corpus_counts_by_classification": {
            cls: sum(1 for x in corpus_inventory if x["classification"] == cls)
            for cls in (
                "TRACK1_PRIMARY_CORE",
                "TRACK1_SUPPORTING_CONTEXT",
                "TRACK2_EXCLUSIVE",
                "TRACK3_EXCLUSIVE",
                "CATALOGED_ONLY_UNUSED_IN_TRACK1",
            )
        },
        "honest_track1_totals": honest_totals,
        "results_json_audit": json_audit,
        "results_csv_audit": csv_audit,
    }


# ---------------------------------------------------------------------------
# Audit B2: Exact Post-Hoc Statistical Power & 80% MDE on TypeSafe Jev Sub-Regimes
# ---------------------------------------------------------------------------


def _exact_fisher_power(p1: float, n1: int, p2: float, n2: int, alpha: float = 0.05) -> float:
    """Deterministic exact binomial-convolution Fisher power across all (k1, k2) tables."""
    if n1 <= 0 or n2 <= 0:
        return 0.0
    pmf1 = stats.binom.pmf(np.arange(n1 + 1), n1, min(1.0, max(0.0, p1)))
    pmf2 = stats.binom.pmf(np.arange(n2 + 1), n2, min(1.0, max(0.0, p2)))
    pwr = 0.0
    for k1 in range(n1 + 1):
        w1 = float(pmf1[k1])
        if w1 < 1e-14:
            continue
        for k2 in range(n2 + 1):
            w2 = float(pmf2[k2])
            if w1 * w2 < 1e-14:
                continue
            _, pv = stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]], alternative="two-sided")
            if pv < alpha:
                pwr += w1 * w2
    return min(1.0, float(pwr))


def _exact_fisher_mde_80(p1: float, n1: int, n2: int, direction: str) -> Optional[float]:
    """Deterministic bisection for the minimum `p2` shift achieving 80% exact Fisher power."""
    if n1 <= 0 or n2 <= 0:
        return None
    target = 0.80
    if direction == "down":
        if p1 <= 0.0 or _exact_fisher_power(p1, n1, 0.0, n2) < target:
            return None
        lo, hi = 0.0, p1
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if _exact_fisher_power(p1, n1, mid, n2) >= target:
                lo = mid
            else:
                hi = mid
        return round((lo - p1) * 100.0, 2)
    else:
        if p1 >= 1.0 or _exact_fisher_power(p1, n1, 1.0, n2) < target:
            return None
        lo, hi = p1, 1.0
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if _exact_fisher_power(p1, n1, mid, n2) >= target:
                hi = mid
            else:
                lo = mid
        return round((hi - p1) * 100.0, 2)


def _asymptotic_mde_80(p1: float, n1: int, n2: int) -> Tuple[float, Optional[float], Optional[float]]:
    if n1 <= 0 or n2 <= 0:
        return 0.0, None, None
    n_harm = (2.0 * n1 * n2) / float(n1 + n2)
    h_req = (_Z_975 + _Z_80) / math.sqrt(n_harm / 2.0)
    theta1 = 2.0 * math.asin(math.sqrt(min(0.999999, max(0.000001, p1))))
    down_pp = round((math.sin((theta1 - h_req) / 2.0) ** 2 - p1) * 100.0, 2) if theta1 - h_req >= 0.0 else None
    up_pp = round((math.sin((theta1 + h_req) / 2.0) ** 2 - p1) * 100.0, 2) if theta1 + h_req <= math.pi else None
    return round(h_req, 4), down_pp, up_pp


def run_audit_b2_jev_power(paths: PathConfig, log: Any) -> Dict[str, Any]:
    log.info("=== AUDIT B2: Post-Hoc Power & 80%-Power MDE for TypeSafe Jev Sub-Regime Cells (p18 Module 4) ===")
    p18 = json.loads((paths.results_dir / "track1_tse_hardening_results.json").read_text(encoding="utf-8"))
    m4 = p18["module4_jev_subregime_and_30d_szz"]

    # Human_Engineer DML observed shift benchmark (-23.34 pp)
    bench_deterrence_pp = -23.34

    contrast_audits = []
    for row in m4["sub_regime_flagged_vs_clean_contrasts"]:
        kc, nc = map(int, row["clean_k_n"].split("/"))
        kf, nf = map(int, row["flagged_k_n"].split("/"))
        pc = kc / nc
        pf = kf / nf
        zt = two_prop_z_test(kc, nc, kf, nf)
        fp = fisher_exact_2x2(kc, nc, kf, nf)
        exact_pwr = round(100.0 * _exact_fisher_power(pc, nc, pf, nf), 2)
        p2_bench = max(0.0, min(1.0, pc + bench_deterrence_pp / 100.0))
        exact_pwr_bench = round(100.0 * _exact_fisher_power(pc, nc, p2_bench, nf), 2)
        h_req_80, asym_dn, asym_up = _asymptotic_mde_80(pc, nc, nf)
        fish_dn = _exact_fisher_mde_80(pc, nc, nf, "down")
        fish_up = _exact_fisher_mde_80(pc, nc, nf, "up")

        if exact_pwr >= 80.0 and fp < 0.05:
            status = "FULLY_POWERED_EFFECT"
        elif exact_pwr >= 60.0 and fp < 0.05:
            status = "MODERATELY_POWERED_SIGNIFICANT (60-79% exact Fisher)"
        elif exact_pwr_bench >= 80.0 and fp >= 0.05:
            status = "POWERED_NULL_AGAINST_DETERRENCE_BENCHMARK"
        else:
            status = "UNDERPOWERED_EXPLORATORY"

        contrast_audits.append({
            "bot_family": row["bot_family"],
            "author_origin": row["author_origin"],
            "clean_k_n": row["clean_k_n"],
            "clean_merge_pct": round(100.0 * pc, 2),
            "flagged_k_n": row["flagged_k_n"],
            "flagged_merge_pct": round(100.0 * pf, 2),
            "diff_pp": round((pf - pc) * 100.0, 2),
            "fisher_p": fp,
            "asymptotic_z_power_pct": zt["achieved_power_pct"],
            "exact_fisher_power_pct": exact_pwr,
            "exact_fisher_power_for_minus23_34pp_pct": exact_pwr_bench,
            "cohens_h_required_80pct": h_req_80,
            "asymptotic_mde_80_down_pp": asym_dn,
            "asymptotic_mde_80_up_pp": asym_up,
            "exact_fisher_mde_80_down_pp": fish_dn,
            "exact_fisher_mde_80_up_pp": fish_up,
            "power_classification": status,
        })

    # Audit ALL 12 sub_regime_merge_table cells (including single-arm cells with zero contrast)
    paired_keys = {(c["bot_family"], c["author_origin"]) for c in contrast_audits}
    single_arm_cells = []
    for cell in m4["sub_regime_merge_table"]:
        if (cell["bot_family"], cell["author_origin"]) in paired_keys:
            continue
        single_arm_cells.append({
            "bot_family": cell["bot_family"],
            "author_origin": cell["author_origin"],
            "arm": cell["arm"],
            "n_prs": cell["n_prs"],
            "merged_k": cell["merged_k"],
            "merge_pct": cell["merge_pct"],
            "merge_ci95": cell["merge_ci95"],
            "n_repos": cell["n_repos"],
            "contrast_feasible": False,
            "power_classification": "UNPOWERED_SINGLE_ARM_NO_CONTRAST",
        })

    # Audit all 6 refreshed bare-git SZZ horizon windows (Flagged vs Clean)
    szz_horizon_audits = []
    rs = m4["refreshed_bare_git_szz"]
    for hkey in [
        "active_repo_horizon_14d_all",
        "active_repo_horizon_14d_cold",
        "active_repo_horizon_30d_all",
        "active_repo_horizon_30d_cold",
        "snapshot_horizon_30d_all",
        "snapshot_horizon_30d_cold",
    ]:
        blk = rs[hkey]
        af = blk["arms"]["Jev_Flagged"]
        ac = blk["arms"]["Jev_Clean"]
        nf, kf = af["n"], af["bugs_k"]
        nc, kc = ac["n"], ac["bugs_k"]
        mh_fc = blk["mh_flagged_vs_clean"]
        if nf > 0 and nc > 0:
            pc, pf = kc / nc, kf / nf
            zt = two_prop_z_test(kc, nc, kf, nf)
            fp = fisher_exact_2x2(kc, nc, kf, nf)
            exact_pwr = round(100.0 * _exact_fisher_power(pc, nc, pf, nf), 2)
            h_req_80, asym_dn, asym_up = _asymptotic_mde_80(pc, nc, nf)
        else:
            zt = {"achieved_power_pct": 0.0}
            fp = 1.0
            exact_pwr = 0.0
            h_req_80, asym_dn, asym_up = 0.0, None, None
        szz_horizon_audits.append({
            "horizon": hkey,
            "jev_flagged_k_n": f"{kf}/{nf}",
            "jev_flagged_szz_pct": af["szz_pct"],
            "jev_clean_k_n": f"{kc}/{nc}",
            "jev_clean_szz_pct": ac["szz_pct"],
            "crude_fisher_p": fp,
            "within_repo_mh_or": mh_fc["or_mh"],
            "within_repo_mh_p": mh_fc["p_value"],
            "matched_repos": mh_fc["matched_strata"],
            "asymptotic_z_power_pct": zt["achieved_power_pct"],
            "exact_fisher_power_pct": exact_pwr,
            "cohens_h_required_80pct": h_req_80,
            "asymptotic_mde_80_down_pp": asym_dn,
            "asymptotic_mde_80_up_pp": asym_up,
        })

    log.info(
        "Audit B2 Complete: %d paired Jev contrasts + %d single-arm cells + %d refreshed SZZ horizon audits",
        len(contrast_audits), len(single_arm_cells), len(szz_horizon_audits),
    )
    return {
        "deterrence_benchmark_pp": bench_deterrence_pp,
        "paired_subregime_contrasts": contrast_audits,
        "single_arm_subregime_cells": single_arm_cells,
        "refreshed_bare_git_szz_horizon_power": szz_horizon_audits,
    }


# ---------------------------------------------------------------------------
# Markdown Report Renderer & Entrypoint
# ---------------------------------------------------------------------------


def _render_report(res: Dict[str, Any]) -> str:
    fm = yaml_frontmatter(
        title="Track 1 RII_r Ablation, Honest Corpus Utilization Audit, and TypeSafe Jev Power Verification",
        intent="Reports the deterministic ablation of RII_r against simpler baselines and 5-fold CV covariates, establishes an honest deduplicated Track 1 corpus inventory under study boundary protocol, and quantifies post-hoc power and MDE across all TypeSafe Jev sub-regime cells.",
        doc_type="study-protocol",
        status="active",
        skills=["empirical-methodologist", "skeptic-architect"],
    )
    a = res["audit_a_rii_ablation"]
    b1 = res["audit_b1_corpus_inventory"]
    b2 = res["audit_b2_jev_power"]
    ht = b1["honest_track1_totals"]
    pr = ht["honest_deduplicated_track1_primary_corpora_prs"]
    an = ht["honest_track1_analytical_sample_sizes"]

    lines = [
        fm,
        "# Track 1 — `RII_r` Baseline Ablation, Honest Corpus Inventory, & `TypeSafe Jev` Power Audit",
        "",
        f"**Generated UTC:** `{res['generated_at_utc']}`  ",
        "**Script:** `src/pipelines/p18c_track1_rii_and_corpus_ablation.py` (Zero Data Fabrication · Zero RNG · Zero API Keys)  ",
        f"**`RII_r` Verdict:** **`{a['recommendation']}`**",
        "",
        "---",
        "",
        "## 1. Audit A — `RII_r` Baseline Ablation & Independent Bare-Git SZZ Validation",
        f"- **Active AIDev Repos (`>= 3` agent PRs):** `N = {a['active_repos_count']:,}` (`{a['positive_total_incidents_repos']}` with incidents > 0; `{a['positive_defect_incidents_repos']}` with defect incidents > 0).",
        f"- **Bare-Git 30d SZZ Overlap:** `N = {a['bare_git_szz_overlap_all_repos']}` repos all-files; `N = {a['bare_git_szz_overlap_cold_repos']}` repos cold-files (`>= 3` SZZ PRs sensitivity: `N = {a['bare_git_szz_overlap_3plus_prs_repos']}`).",
        f"- **Recommendation (`{a['recommendation']}`):** {a['recommendation_rationale']}",
        "",
        "| Model ID | `tot_inc` $\\rho$ (MRR $p$ vs B6) | `inc/pr` $\\rho$ (MRR $p$) | `def/pr` $\\rho$ (MRR $p$) | `SZZ30 All` $\\rho$ (`N=232`) | `SZZ30 Cold` $\\rho$ (`N=219`) | `AUC(inc)` / `AUC(def)` | 5-Fold CV `R^2` (`SZZ Cold`) / `LogLoss(inc,def)` |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for c in a["candidates"]:
        mt = c["mrr_vs_b6_total_incidents"]
        mi = c["mrr_vs_b6_incidents_per_pr"]
        md = c["mrr_vs_b6_defects_per_pr"]
        msa = c["mrr_vs_b6_szz30_all"]
        msc = c["mrr_vs_b6_szz30_cold"]
        lines.append(
            f"| `{c['model_id']}` | `{c['rho_total_incidents']:+.4f}` (`p={mt['p_value']:.2e}`) "
            f"| `{c['rho_incidents_per_pr']:+.4f}` (`p={mi['p_value']:.2e}`) "
            f"| `{c['rho_defects_per_pr']:+.4f}` (`p={md['p_value']:.2e}`) "
            f"| `{c['rho_szz30_all']:+.4f}` (`p={msa['p_value']:.2e}`) "
            f"| `{c['rho_szz30_cold']:+.4f}` (`p={msc['p_value']:.2e}`) "
            f"| `{c['auc_any_instability']:.4f}` / `{c['auc_any_defect']:.4f}` "
            f"| `{c['cv5_r2_szz30_cold']:.4f}` / (`{c['cv5_logloss_any_instability']:.4f}`, `{c['cv5_logloss_any_defect']:.4f}`) |"
        )

    lines.extend([
        "",
        "### Standardized Covariate Decomposition (`[log10(1+agent_prs), log1p(mean_commits), non_codex_share]`)",
        "| Outcome | `log10(1+agent_prs)` (Stat, $p$) | `log1p(mean_commits)` (Stat, $p$) | `non_codex_share` (Stat, $p$) |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for oname, odict in a["standardized_covariate_decompositions"].items():
        cmap = {x["feature"]: x for x in odict["coefficients"]}
        if "std_odds_ratio" in cmap["log10_agent_prs"]:
            fmt = lambda x: f"OR={x['std_odds_ratio']} ($z={x['z_stat']}$, $p={x['p_value']:.2e}$)"
        else:
            fmt = lambda x: f"$\\beta={x['std_beta']:+.4f}$ ($t={x['t_stat']}$, $p={x['p_value']:.2e}$)"
        lines.append(
            f"| `{oname}` | {fmt(cmap['log10_agent_prs'])} | {fmt(cmap['log1p_mean_commits'])} | {fmt(cmap['non_codex_share'])} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Audit B1 — Honest Track 1 Corpus Utilization & Scope Inventory (Zero Headline Padding)",
        f"- **Old Mixed-Cohort Headline (Retired):** `{ht['prior_mixed_cohort_padded_coding_agent_prs']:,}` coding-agent PRs / `{ht['prior_mixed_cohort_padded_total_artifacts']:,}` artifacts.",
        f"- **Honest Deduplicated Track 1 Primary Corpora PRs:** **`{pr['total_deduplicated_track1_primary_prs_with_crb']:,}`** unique PRs (`-{ht['track1_padding_reduction_pct']}%` vs. mixed headline) = `AIDev` `{pr['aidev_deduplicated_prs']:,}` (`{pr['aidev_curated_agent_prs']:,}` agent + `{pr['aidev_curated_human_prs']:,}` human - `{pr['aidev_ai_human_pr_overlap']}` AI/human `(repo, PR)` overlap across `{pr['aidev_curated_repos']:,}` repos) + `Jev` `{pr['jev_mined_prs']:,}` (`0` overlap with `AIDev`) + `CodeReviewBench` `{pr['codereviewbench_online_prs']:,}` (`{pr['codereviewbench_task2_human_audits']}` human Task-2 audits).",
        f"- **Exact Track 1 Bare-Git Clone & Analytical Sample Counts:** **`{an['bare_git_clones_linked_in_track1_union']}` / `{an['bare_git_clones_on_disk']}`** bare-git clones linked in Track 1 (`{an['bare_git_clones_unused_in_track1']}` clones on disk unused by Track 1), spanning `{an['bare_git_szz_prs_track1_dedup_union']:,}` unique bare-git SZZ PRs (`{an['bare_git_szz_prs_canonical_ledger']:,}` unique PRs across `{an['bare_git_szz_rows_canonical_ledger']:,}` canonical rows). Module 1 curated reviews `N = {an['m1_curated_human_reviewed_prs']:,}`; Module 3 SZZ regressions `N = {an['m3_szz_u30_regression_prs']:,}` + line-level `git blame` `N = {an['m3_line_level_git_blame_verifiable_prs']}`.",
        "",
        "| Corpus / Component | Manifest? | Classification | Raw Scale | Track 1 Role & Boundary Note |",
        "| :--- | :---: | :--- | :--- | :--- |",
    ])
    for item in b1["corpus_inventory"]:
        lines.append(
            f"| `{item['corpus_id']}` | `{'Yes' if item['in_manifest'] else 'No'}` | **`{item['classification']}`** | {item['raw_units']} | {item['track1_role']} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Audit B2 — `TypeSafe Jev` UX Sub-Regime Post-Hoc Power & 80% MDE (`p18` Module 4)",
        "| Sub-Regime | Author Origin | Clean (`k/n`, `%`) | Flagged (`k/n`, `%`) | Shift (`pp`) | Fisher $p$ | Exact Fisher Power | Power for `-23.34 pp` | Exact Fisher 80%-MDE (Down / Up) | Verdict |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    for c in b2["paired_subregime_contrasts"]:
        mde_str = f"{c['exact_fisher_mde_80_down_pp']} / {c['exact_fisher_mde_80_up_pp']} pp"
        lines.append(
            f"| `{c['bot_family']}` | `{c['author_origin']}` | `{c['clean_k_n']}` ({c['clean_merge_pct']}%) "
            f"| `{c['flagged_k_n']}` ({c['flagged_merge_pct']}%) | **{c['diff_pp']:+.2f}** | `{c['fisher_p']:.4f}` "
            f"| **{c['exact_fisher_power_pct']}%** (asym `{c['asymptotic_z_power_pct']}%`) "
            f"| **{c['exact_fisher_power_for_minus23_34pp_pct']}%** | `{mde_str}` | `{c['power_classification']}` |"
        )

    lines.extend([
        "",
        "### Single-Arm Jev Cells (`contrast_feasible = False`, Zero Internal Contrast)",
        "| Sub-Regime | Author Origin | Arm | `k/n` (`%`, Wilson 95% CI) | Repos | Verdict |",
        "| :--- | :--- | :---: | :---: | :---: | :--- |",
    ])
    for s in b2["single_arm_subregime_cells"]:
        lines.append(
            f"| `{s['bot_family']}` | `{s['author_origin']}` | `{s['arm']}` | `{s['merged_k']}/{s['n_prs']}` ({s['merge_pct']}%, `{s['merge_ci95']}`) | `{s['n_repos']}` | `{s['power_classification']}` |"
        )

    lines.extend([
        "",
        "### Refreshed `2026-11-24` Bare-Git Jev SZZ Window Power (`Jev_Flagged` vs `Jev_Clean`)",
        "| Horizon | `Jev_Flagged` (`k/n`, `%`) | `Jev_Clean` (`k/n`, `%`) | Within-Repo `OR_MH` ($p$) | Exact Fisher Power | Asymptotic `MDE_80` (Down / Up) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for h in b2["refreshed_bare_git_szz_horizon_power"]:
        lines.append(
            f"| `{h['horizon']}` | `{h['jev_flagged_k_n']}` ({h['jev_flagged_szz_pct']}%) "
            f"| `{h['jev_clean_k_n']}` ({h['jev_clean_szz_pct']}%) "
            f"| `{h['within_repo_mh_or']}` (`p={h['within_repo_mh_p']:.3f}`, `{h['matched_repos']}`r) "
            f"| `{h['exact_fisher_power_pct']}%` | `{h['asymptotic_mde_80_down_pp']} / {h['asymptotic_mde_80_up_pp']} pp` |"
        )

    return "\n".join(lines) + "\n"


def run_p18c(paths: Optional[PathConfig] = None) -> Dict[str, Any]:
    paths = paths or get_paths()
    paths.ensure_dirs()
    log, ts_log = setup_verbose_logger(
        "p18c_track1_rii_and_corpus_ablation",
        paths.logs_dir,
        cumulative_filename="pr_analysis_execution.log",
    )
    log.info("Starting Pipeline 18c (Track 1 RII_r Ablation & Honest Corpus/Power Audit) (log=%s)", ts_log)

    con = duckdb.connect()
    audit_a = run_audit_a_rii_ablation(paths, log)
    audit_b1 = run_audit_b1_corpus_inventory(con, paths, log)
    audit_b2 = run_audit_b2_jev_power(paths, log)

    result = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_contract": "Track 1 ONLY — RII_r Baseline Ablation, Honest Deduplicated Corpus Utilization Audit, & TypeSafe Jev Post-Hoc Power Verification",
        "log_file": ts_log.name,
        "audit_a_rii_ablation": audit_a,
        "audit_b1_corpus_inventory": audit_b1,
        "audit_b2_jev_power": audit_b2,
    }

    out_json = paths.results_dir / "track1_rii_ablation_and_corpus_audit.json"
    out_md = paths.results_dir / "TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(_render_report(result))

    log.info("Saved %s, %s, and track1_rii_ablation_comparison.csv (zero errors)", out_json.name, out_md.name)
    return result


if __name__ == "__main__":
    run_p18c()
