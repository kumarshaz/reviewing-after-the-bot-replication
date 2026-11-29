#!/usr/bin/env python3
r"""
Pipeline 18B (Track 1 Additive): Causal Mechanism Decomposition (`ZeroInline` / `ZeroCommit`)
& Same-Repo Defect Throughput Yield Proof (IEEE TSE)
=============================================================================================
Strictly additive, zero-fabrication Track-1 pipeline grounded 100% in observable
AIDev parquet telemetry and verified bare-git SZZ ledgers (zero GitHub/LLM API keys,
zero random/mocking/simulation):

  Test A — Refuting Benign Pre-Merge Bot Absorption (`ZeroInline` & `ZeroCommit` Decomposition):
    1. Counts exact inline code review comments posted by `TIER1_REVIEW_BOTS` in
       `pr_review_comments_v2.parquet` (capturing both `rc.user IN TIER1_REVIEW_BOTS` and
       Copilot inline reviews where `r.user = 'copilot-pull-request-reviewer[bot]'` and
       `rc.user_type = 'Bot'`, while excluding `copilot-swe-agent[bot]`).
    2. Partitions `Bot_First` (`N = 1,284`) into `Bot_First_ZeroInline` (pure top-level
       summary/walkthrough with ZERO pre-human inline code comments) vs.
       `Bot_First_WithInline` (`>= 1` pre-human inline comments), and contrasts against
       `Human_First` (`N = 392`) and `No_Tier1_Bot` (`N = 4,328`) across `first_rev_cr`,
       `any_cr`, and `is_merged`.
    3. Runs within-repo Cochran-Mantel-Haenszel (`OR_MH`, `RD_MH`, CMH p) and strictly
       pre-treatment multivariable logistic regressions (`Cohort C` and full `N = 6,004`,
       including `has_manual_summon == 0`).
    4. Checks pre-human commit/force-push activity (`pr_timeline.parquet`) to split
       `Bot_First` into `Zero_Commit_Between_Bot_And_Human` vs `Has_Commit_Between_Bot_And_Human`
       and tests the `ZeroInline x ZeroCommit` core.
    5. Reports per-bot stratification (`N >= 15`) comparing `Bot_First` vs `Human_First`
       and same-repo `No_Tier1_Bot`.

  Test B — Refuting Reverse Causality & Quantifying Net Defect Throughput (3-Arm Same-Repo Yield):
    1. Restricts to identical repositories hosting BOTH `Bot_First` and `No_Tier1_Bot`
       (and separately `Bot_First_ZeroInline` vs `No_Tier1_Bot`, plus 62 3-arm repos) and
       computes within-repo `OR_MH`, `RD_MH`, and pre-treatment logistic regression for `is_merged`.
    2. Joins curated reviewed PRs to verified bare-git 30d SZZ
       (`results/data_tables/szz_defect_traceability_ledger.csv`, `corpus == 'AIDev'`,
       `uncensored_30d == 1`, all files AND cold files `pre_pr_30d_hotspot_fixes == 0`).
    3. Quantifies BOTH per-merged-PR 30d SZZ AND expected post-merge bugfix PRs per 100
       submitted PRs (`merge_rate * szz_30d_rate`), uncalibrated AND line-blame calibrated
       (using `p18`'s `N = 233` verified strict & strict+`+-5L` precision rates from
       `results/track1_tse_hardening_results.json`), with deterministic delta-method /
       Wilson 95% CIs and Benjamini-Hochberg FDR across all primary tests.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import duckdb
import numpy as np
from scipy import stats

PR_ANALYSIS_ROOT = Path(__file__).resolve().parents[2]
if str(PR_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(PR_ANALYSIS_ROOT))

from config.bot_catalog import (  # noqa: E402
    TIER1_PR_COMMENTS_BOTS,
    TIER1_REVIEW_BOTS,
    sql_in_list,
)
from config.paths import PathConfig, get_paths  # noqa: E402
from src.pipelines.p00b_build_szz_constraints import (  # noqa: E402
    _anonymous_git_env,
    parse_iso_ts,
)
from src.pipelines.p18_track1_tse_hardening import (  # noqa: E402
    fit_logistic_regression_mle,
    mantel_haenszel_2x2,
)
from src.utils.logging_utils import setup_verbose_logger  # noqa: E402
from src.utils.stats_utils import (  # noqa: E402
    bh_fdr,
    fisher_exact_2x2,
    two_prop_z_test,
    wilson_ci,
    yaml_frontmatter,
)

_Z_975 = 1.959963984540054


# ---------------------------------------------------------------------------
# Deterministic Statistical & IO Helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def mantel_haenszel_rd(strata: Sequence[Tuple[int, int, int, int]]) -> Dict[str, Any]:
    """
    Exact Mantel-Haenszel / Greenland-Robins stratum-weighted risk difference (in percentage
    points, treat - ctrl) and 95% CI across 2x2 strata `(a, b, c, d)`.
    """
    valid = [(a, b, c, d) for (a, b, c, d) in strata if (a + b) > 0 and (c + d) > 0]
    if not valid:
        return {
            "matched_strata": 0,
            "rd_mh_pp": None,
            "ci95_low_pp": None,
            "ci95_high_pp": None,
            "se_pp": None,
            "p_value": 1.0,
        }

    w_sum = 0.0
    num_sum = 0.0
    var_num = 0.0
    for a, b, c, d in valid:
        n1 = a + b
        n0 = c + d
        n = n1 + n0
        w_i = (n1 * n0) / float(n)
        p1 = a / float(n1)
        p0 = c / float(n0)
        w_sum += w_i
        num_sum += w_i * (p1 - p0)
        # Greenland-Robins binomial variance contribution inside stratum
        v1 = (p1 * (1.0 - p1)) / float(n1)
        v0 = (p0 * (1.0 - p0)) / float(n0)
        var_num += (w_i * w_i) * (v1 + v0)

    rd = num_sum / w_sum if w_sum > 0 else 0.0
    se = math.sqrt(max(0.0, var_num)) / w_sum if w_sum > 0 else 0.0
    z = rd / se if se > 0 else 0.0
    p_val = 2.0 * (1.0 - _norm_cdf(abs(z))) if se > 0 else 1.0
    return {
        "matched_strata": len(valid),
        "rd_mh_pp": round(100.0 * rd, 2),
        "ci95_low_pp": round(100.0 * (rd - _Z_975 * se), 2),
        "ci95_high_pp": round(100.0 * (rd + _Z_975 * se), 2),
        "se_pp": round(100.0 * se, 3),
        "p_value": float(p_val),
    }


def compute_within_repo_mh(
    by_repo: Dict[str, List[Dict[str, Any]]],
    treat_pred: Callable[[Dict[str, Any]], bool],
    ctrl_pred: Callable[[Dict[str, Any]], bool],
    outcome_key: str,
) -> Dict[str, Any]:
    """Compute both OR_MH and RD_MH within identical repositories hosting both arms."""
    strata: List[Tuple[int, int, int, int]] = []
    for _, lst in sorted(by_repo.items()):
        t = [r for r in lst if treat_pred(r)]
        c = [r for r in lst if ctrl_pred(r)]
        if t and c:
            a = sum(int(r[outcome_key]) for r in t)
            cv = sum(int(r[outcome_key]) for r in c)
            strata.append((a, len(t) - a, cv, len(c) - cv))
    mh_or = mantel_haenszel_2x2(strata)
    mh_rd = mantel_haenszel_rd(strata)
    return {
        **mh_or,
        "rd_mh_pp": mh_rd["rd_mh_pp"],
        "rd_ci95_low_pp": mh_rd["ci95_low_pp"],
        "rd_ci95_high_pp": mh_rd["ci95_high_pp"],
        "rd_p_value": mh_rd["p_value"],
    }


def summarize_arm_outcome(rows: List[Dict[str, Any]], outcome_key: str) -> Dict[str, Any]:
    """Summarize exact binomial count, rate, and Wilson 95% CI for an arm."""
    n = len(rows)
    k = sum(int(r[outcome_key]) for r in rows)
    lo, hi = wilson_ci(k, n)
    return {
        "n": n,
        "k": k,
        "pct": round(100.0 * k / n, 2) if n else 0.0,
        "ci95": [round(100.0 * lo, 2), round(100.0 * hi, 2)],
    }


def compare_two_arms(
    label: str,
    treat_rows: List[Dict[str, Any]],
    ctrl_rows: List[Dict[str, Any]],
    outcome_key: str,
    by_repo: Dict[str, List[Dict[str, Any]]],
    treat_pred: Callable[[Dict[str, Any]], bool],
    ctrl_pred: Callable[[Dict[str, Any]], bool],
) -> Dict[str, Any]:
    """Compare two arms unconditionally (Fisher/Z) and within shared repositories (OR_MH, RD_MH)."""
    nt = len(treat_rows)
    kt = sum(int(r[outcome_key]) for r in treat_rows)
    nc = len(ctrl_rows)
    kc = sum(int(r[outcome_key]) for r in ctrl_rows)
    zt = two_prop_z_test(kc, nc, kt, nt)
    fp = fisher_exact_2x2(kc, nc, kt, nt)
    pt = kt / nt if nt else 0.0
    pc = kc / nc if nc else 0.0
    ratio = round(pc / pt, 2) if (pt > 0 and nc > 0) else None
    rr = round(pt / pc, 3) if (pc > 0 and nt > 0) else None
    mh = compute_within_repo_mh(by_repo, treat_pred, ctrl_pred, outcome_key)
    return {
        "contrast": label,
        "outcome": outcome_key,
        "treat_k": kt,
        "treat_n": nt,
        "treat_pct": round(100.0 * pt, 2),
        "treat_ci95": [round(100.0 * x, 2) for x in wilson_ci(kt, nt)],
        "ctrl_k": kc,
        "ctrl_n": nc,
        "ctrl_pct": round(100.0 * pc, 2),
        "ctrl_ci95": [round(100.0 * x, 2) for x in wilson_ci(kc, nc)],
        "diff_pp_treat_minus_ctrl": zt["diff_pp"],
        "risk_ratio_treat_over_ctrl": rr,
        "ctrl_to_treat_ratio_x": ratio,
        "z_stat": zt["z_stat"],
        "z_p_value": zt["p_value"],
        "fisher_p": fp,
        "achieved_power_pct": zt["achieved_power_pct"],
        "within_repo_mh": mh,
    }


def compute_yield_per_100(
    k_merge: int,
    n_submitted: int,
    k_szz: int,
    n_szz: int,
    cal_k: Optional[int] = None,
    cal_n: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Compute expected post-merge bugfix PRs per 100 submitted PRs (`100 * p_merge * p_szz`
    and optional `100 * p_merge * p_szz * p_cal`) with exact deterministic delta-method
    linear SEs and log-scale 95% CIs (zero random sampling).
    """
    if n_submitted <= 0 or n_szz <= 0:
        return {
            "k_merge": k_merge,
            "n_submitted": n_submitted,
            "merge_pct": 0.0,
            "k_szz": k_szz,
            "n_szz": n_szz,
            "szz_pct": 0.0,
            "yield_per_100": 0.0,
            "se_linear": 0.0,
            "ci95_log_delta": [0.0, 0.0],
        }

    pm = k_merge / float(n_submitted)
    ps = k_szz / float(n_szz)
    vm = (pm * (1.0 - pm)) / float(n_submitted)
    vs = (ps * (1.0 - ps)) / float(n_szz)

    if cal_k is not None and cal_n is not None and cal_n > 0:
        pc = cal_k / float(cal_n)
        vc = (pc * (1.0 - pc)) / float(cal_n)
        y = 100.0 * pm * ps * pc
        var_y = (100.0 ** 2) * (
            (ps * pc) ** 2 * vm + (pm * pc) ** 2 * vs + (pm * ps) ** 2 * vc
        )
        var_log = (
            (1.0 - pm) / max(0.5, float(k_merge))
            + (1.0 - ps) / max(0.5, float(k_szz))
            + (1.0 - pc) / max(0.5, float(cal_k))
        )
    else:
        pc = 1.0
        y = 100.0 * pm * ps
        var_y = (100.0 ** 2) * ((ps ** 2) * vm + (pm ** 2) * vs)
        var_log = (1.0 - pm) / max(0.5, float(k_merge)) + (1.0 - ps) / max(0.5, float(k_szz))

    se_lin = math.sqrt(max(0.0, var_y))
    se_log = math.sqrt(max(0.0, var_log))
    if y > 0.0:
        ci_lo = y * math.exp(-_Z_975 * se_log)
        ci_hi = y * math.exp(_Z_975 * se_log)
    else:
        ci_lo = 0.0
        ci_hi = 0.0

    m_lo, m_hi = wilson_ci(k_merge, n_submitted)
    s_lo, s_hi = wilson_ci(k_szz, n_szz)
    return {
        "k_merge": int(k_merge),
        "n_submitted": int(n_submitted),
        "merge_pct": round(100.0 * pm, 2),
        "merge_ci95": [round(100.0 * m_lo, 2), round(100.0 * m_hi, 2)],
        "k_szz": int(k_szz),
        "n_szz": int(n_szz),
        "szz_pct": round(100.0 * ps, 2),
        "szz_ci95": [round(100.0 * s_lo, 2), round(100.0 * s_hi, 2)],
        "cal_factor_pct": round(100.0 * pc, 2) if cal_k is not None else 100.0,
        "yield_per_100": round(y, 2),
        "se_linear": round(se_lin, 3),
        "ci95_log_delta": [round(ci_lo, 2), round(ci_hi, 2)],
        "_raw_pm": pm,
        "_raw_ps": ps,
        "_raw_vm": vm,
        "_raw_vs": vs,
        "_raw_y": y,
    }


def compare_yield_per_100(
    treat_y: Dict[str, Any],
    ctrl_y: Dict[str, Any],
    cal_k: Optional[int] = None,
    cal_n: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Deterministic delta-method test comparing `treat_y - ctrl_y` per 100 submitted PRs,
    properly accounting for shared calibration precision variance when `cal_k`/`cal_n` are set.
    """
    y1_uncal = 100.0 * treat_y["_raw_pm"] * treat_y["_raw_ps"]
    y0_uncal = 100.0 * ctrl_y["_raw_pm"] * ctrl_y["_raw_ps"]
    v1_uncal = (100.0 ** 2) * (
        (treat_y["_raw_ps"] ** 2) * treat_y["_raw_vm"]
        + (treat_y["_raw_pm"] ** 2) * treat_y["_raw_vs"]
    )
    v0_uncal = (100.0 ** 2) * (
        (ctrl_y["_raw_ps"] ** 2) * ctrl_y["_raw_vm"]
        + (ctrl_y["_raw_pm"] ** 2) * ctrl_y["_raw_vs"]
    )

    if cal_k is not None and cal_n is not None and cal_n > 0:
        pc = cal_k / float(cal_n)
        vc = (pc * (1.0 - pc)) / float(cal_n)
        diff = pc * (y1_uncal - y0_uncal)
        var_diff = (pc ** 2) * (v1_uncal + v0_uncal) + ((y1_uncal - y0_uncal) ** 2) * vc
        ratio = (y1_uncal / y0_uncal) if y0_uncal > 0 else None
    else:
        diff = y1_uncal - y0_uncal
        var_diff = v1_uncal + v0_uncal
        ratio = (y1_uncal / y0_uncal) if y0_uncal > 0 else None

    se = math.sqrt(max(0.0, var_diff))
    z = diff / se if se > 0 else 0.0
    p_val = 2.0 * (1.0 - _norm_cdf(abs(z))) if se > 0 else 1.0
    return {
        "diff_per_100": round(diff, 2),
        "diff_ci95": [round(diff - _Z_975 * se, 2), round(diff + _Z_975 * se, 2)],
        "se_diff": round(se, 3),
        "ratio_x": round(ratio, 3) if ratio is not None else None,
        "z_stat": round(z, 3),
        "p_value": float(p_val),
    }


def _strip_raw_yield_keys(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if not k.startswith("_raw_")}


# ---------------------------------------------------------------------------
# Data Extraction & Join Pipeline
# ---------------------------------------------------------------------------


def load_curated_prs_and_mechanisms(
    con: duckdb.DuckDBPyConnection,
    paths: PathConfig,
    log: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Load all N = 6,004 curated human-reviewed AIDev PRs with:
      - Exact arrival ordering (`1_Bot_First`, `2_Human_First`, `3_No_Tier1_Bot`)
      - Exact pre-human and total Tier-1 inline code comments from `pr_review_comments_v2.parquet`
      - Exact pre-human commit / force-push activity from `pr_timeline.parquet`
      - Strictly pre-treatment covariates and verified bare-git SZZ join
    """
    aidev_dir = paths.scratch_dir / "aidev"
    input_files = [
        aidev_dir / "pull_request.parquet",
        aidev_dir / "repository.parquet",
        aidev_dir / "pr_reviews.parquet",
        aidev_dir / "pr_comments.parquet",
        aidev_dir / "pr_review_comments_v2.parquet",
        aidev_dir / "pr_commits.parquet",
        aidev_dir / "pr_timeline.parquet",
        aidev_dir / "related_issue.parquet",
    ]
    szz_path = paths.tables_dir / "szz_defect_traceability_ledger.csv"
    blame_log_path = paths.tables_dir / "track1_tse_line_level_git_blame_szz_audit_log.csv"
    p18_json_path = paths.results_dir / "track1_tse_hardening_results.json"

    for fpath in [*input_files, szz_path, blame_log_path, p18_json_path]:
        if not fpath.exists():
            raise FileNotFoundError(f"Required input missing: {fpath}")
        log.info(
            "Input file verified: %s | bytes=%d | sha256=%s",
            fpath.name,
            fpath.stat().st_size,
            _sha256_file(fpath)[:16],
        )

    f_pr = (aidev_dir / "pull_request.parquet").as_posix()
    f_repo = (aidev_dir / "repository.parquet").as_posix()
    f_rev = (aidev_dir / "pr_reviews.parquet").as_posix()
    f_comm = (aidev_dir / "pr_comments.parquet").as_posix()
    f_rc2 = (aidev_dir / "pr_review_comments_v2.parquet").as_posix()
    f_tl = (aidev_dir / "pr_timeline.parquet").as_posix()
    f_rel = (aidev_dir / "related_issue.parquet").as_posix()

    t1_all = sql_in_list(TIER1_REVIEW_BOTS)
    t1_comm = sql_in_list(TIER1_PR_COMMENTS_BOTS)

    # Check schema provenance for pr_commits vs pr_timeline
    pr_commits_cols = [
        r[0]
        for r in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{(aidev_dir / 'pr_commits.parquet').as_posix()}')"
        ).fetchall()
    ]
    log.info("pr_commits.parquet schema columns (no commit timestamps): %s", pr_commits_cols)

    q = f"""
    WITH hrev AS (
        SELECT
            pr_id,
            MIN(TRY_CAST(submitted_at AS TIMESTAMPTZ)) AS first_human_ts,
            ARG_MIN(state, TRY_CAST(submitted_at AS TIMESTAMPTZ)) AS first_human_state,
            MAX(CASE WHEN state = 'CHANGES_REQUESTED' THEN 1 ELSE 0 END) AS any_cr,
            MAX(CASE WHEN state = 'APPROVED' AND LENGTH(TRIM(COALESCE(body, ''))) <= 15 THEN 1 ELSE 0 END) AS has_rs_app,
            MAX(CASE WHEN state = 'CHANGES_REQUESTED' OR LENGTH(TRIM(COALESCE(body, ''))) > 15 THEN 1 ELSE 0 END) AS has_sub
        FROM read_parquet('{f_rev}')
        WHERE user_type = 'User'
          AND LOWER(COALESCE("user", '')) NOT IN ('loopway-bot', 'all-hands-bot', 'copilot', 'github-actions')
          AND LOWER(COALESCE("user", '')) NOT LIKE '%[bot]'
          AND submitted_at IS NOT NULL
        GROUP BY 1
    ),
    h_inline AS (
        SELECT r.pr_id, COUNT(rc.id) AS inline_comments
        FROM read_parquet('{f_rc2}') rc
        JOIN read_parquet('{f_rev}') r ON rc.pull_request_review_id = r.id
        WHERE rc.user_type = 'User'
          AND LOWER(COALESCE(rc."user", '')) NOT IN ('loopway-bot', 'all-hands-bot', 'copilot', 'github-actions')
          AND LOWER(COALESCE(rc."user", '')) NOT LIKE '%[bot]'
        GROUP BY 1
    ),
    bot_events AS (
        SELECT pr_id, "user" AS bot_login, TRY_CAST(submitted_at AS TIMESTAMPTZ) AS ts
        FROM read_parquet('{f_rev}')
        WHERE "user" IN ({t1_all}) AND submitted_at IS NOT NULL
        UNION ALL
        SELECT pr_id, "user" AS bot_login, TRY_CAST(created_at AS TIMESTAMPTZ) AS ts
        FROM read_parquet('{f_comm}')
        WHERE "user" IN ({t1_comm}) AND created_at IS NOT NULL
        UNION ALL
        SELECT
            r.pr_id,
            CASE WHEN rc."user" IN ({t1_all}) THEN rc."user" ELSE r."user" END AS bot_login,
            TRY_CAST(rc.created_at AS TIMESTAMPTZ) AS ts
        FROM read_parquet('{f_rc2}') rc
        JOIN read_parquet('{f_rev}') r ON rc.pull_request_review_id = r.id
        WHERE (rc."user" IN ({t1_all}) OR (r."user" IN ({t1_all}) AND rc.user_type = 'Bot'))
          AND COALESCE(r."user", '') != 'copilot-swe-agent[bot]'
          AND rc.created_at IS NOT NULL
    ),
    bot_ts AS (
        SELECT pr_id, MIN(ts) AS first_bot_ts, ARG_MIN(bot_login, ts) AS first_bot_login
        FROM bot_events
        GROUP BY 1
    ),
    bot_inline AS (
        SELECT
            r.pr_id,
            COUNT(*) AS total_bot_inline_comments,
            COUNT(*) FILTER (WHERE TRY_CAST(rc.created_at AS TIMESTAMPTZ) < h.first_human_ts) AS pre_human_bot_inline_comments,
            COUNT(*) FILTER (WHERE rc."user" IN ({t1_all}) AND TRY_CAST(rc.created_at AS TIMESTAMPTZ) < h.first_human_ts) AS pre_human_bot_inline_strict_rc_user
        FROM read_parquet('{f_rc2}') rc
        JOIN read_parquet('{f_rev}') r ON rc.pull_request_review_id = r.id
        JOIN hrev h ON r.pr_id = h.pr_id
        WHERE (rc."user" IN ({t1_all}) OR (r."user" IN ({t1_all}) AND rc.user_type = 'Bot'))
          AND COALESCE(r."user", '') != 'copilot-swe-agent[bot]'
          AND rc.created_at IS NOT NULL
        GROUP BY 1
    ),
    bot_pre_cr AS (
        SELECT
            r.pr_id,
            MAX(CASE WHEN r.state = 'CHANGES_REQUESTED' THEN 1 ELSE 0 END) AS bot_pre_human_cr
        FROM read_parquet('{f_rev}') r
        JOIN hrev h ON r.pr_id = h.pr_id
        WHERE r."user" IN ({t1_all})
          AND r.submitted_at IS NOT NULL
          AND TRY_CAST(r.submitted_at AS TIMESTAMPTZ) < h.first_human_ts
        GROUP BY 1
    ),
    manual_summon AS (
        SELECT DISTINCT pr_id, 1 AS has_manual_summon
        FROM read_parquet('{f_comm}')
        WHERE user_type = 'User'
          AND REGEXP_MATCHES(
              LOWER(COALESCE(body, '')),
              '@(coderabbit|copilot|greptile|cursor|qodo|claude|gemini|sourcery|ellipsis|bugbot|cubic)'
          )
    ),
    pr_issue_oracle AS (
        SELECT DISTINCT pr_id, 1 AS has_linked_issue
        FROM read_parquet('{f_rel}')
    ),
    -- Pre-human commit / force-push check from pr_timeline (file_row_number preserves API timeline order)
    rev_ranked AS (
        SELECT
            pr_id,
            "user",
            user_type,
            ROW_NUMBER() OVER (PARTITION BY pr_id ORDER BY TRY_CAST(submitted_at AS TIMESTAMPTZ), id) AS rev_ord
        FROM read_parquet('{f_rev}')
        WHERE pr_id IN (SELECT pr_id FROM hrev)
          AND submitted_at IS NOT NULL
    ),
    first_hum_ord AS (
        SELECT pr_id, MIN(rev_ord) AS hum_rev_ord
        FROM rev_ranked
        WHERE user_type = 'User'
          AND LOWER(COALESCE("user", '')) NOT IN ('loopway-bot', 'all-hands-bot', 'copilot', 'github-actions')
          AND LOWER(COALESCE("user", '')) NOT LIKE '%[bot]'
        GROUP BY 1
    ),
    rev_cnt AS (
        SELECT pr_id, COUNT(*) AS n_pr_reviews FROM rev_ranked GROUP BY 1
    ),
    tl_raw AS (
        SELECT
            t.pr_id,
            t.file_row_number AS rn,
            t.event,
            TRY_CAST(t.created_at AS TIMESTAMPTZ) AS ts
        FROM read_parquet('{f_tl}', file_row_number=true) t
        WHERE t.pr_id IN (SELECT pr_id FROM hrev)
    ),
    tl_bracket AS (
        SELECT
            *,
            CASE
                WHEN event = 'reviewed'
                THEN SUM(CASE WHEN event = 'reviewed' THEN 1 ELSE 0 END) OVER (PARTITION BY pr_id ORDER BY rn)
                ELSE NULL
            END AS tl_rev_ord,
            COUNT(*) FILTER (WHERE event = 'reviewed') OVER (PARTITION BY pr_id) AS n_tl_rev,
            MAX(ts) OVER (PARTITION BY pr_id ORDER BY rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS prev_ts,
            MIN(ts) OVER (PARTITION BY pr_id ORDER BY rn ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING) AS next_ts
        FROM tl_raw
    ),
    tl_bounds AS (
        SELECT
            p.id AS pr_id,
            MAX(CASE WHEN t.n_tl_rev = rc.n_pr_reviews THEN 1 ELSE 0 END) AS rev_parity,
            MIN(t.rn) FILTER (
                WHERE (t.ts IS NOT NULL AND t.ts >= b.first_bot_ts)
                   OR (t.tl_rev_ord = 1 AND (t.next_ts IS NULL OR t.next_ts >= b.first_bot_ts))
            ) AS bot_rn_approx,
            MIN(t.rn) FILTER (
                WHERE t.tl_rev_ord = fho.hum_rev_ord AND t.n_tl_rev = rc.n_pr_reviews
            ) AS exact_hum_rn
        FROM read_parquet('{f_pr}') p
        JOIN hrev h ON p.id = h.pr_id
        LEFT JOIN bot_ts b ON p.id = b.pr_id
        LEFT JOIN tl_bracket t ON p.id = t.pr_id
        LEFT JOIN first_hum_ord fho ON p.id = fho.pr_id
        LEFT JOIN rev_cnt rc ON p.id = rc.pr_id
        GROUP BY 1
    ),
    tl_commit_flags AS (
        SELECT
            p.id AS pr_id,
            COALESCE(tb.rev_parity, 0) AS rev_parity,
            COUNT(*) FILTER (
                WHERE b.first_bot_ts < h.first_human_ts
                  AND t.event = 'head_ref_force_pushed'
                  AND t.ts IS NOT NULL
                  AND t.ts > b.first_bot_ts
                  AND t.ts < h.first_human_ts
            ) AS fp_between_ts_cnt,
            COUNT(*) FILTER (
                WHERE b.first_bot_ts < h.first_human_ts
                  AND t.event IN ('committed', 'head_ref_force_pushed')
                  AND (
                      (t.ts IS NOT NULL AND t.ts > b.first_bot_ts AND t.ts < h.first_human_ts)
                      OR (
                          t.ts IS NULL
                          AND t.prev_ts IS NOT NULL AND t.prev_ts >= b.first_bot_ts
                          AND t.next_ts IS NOT NULL AND t.next_ts <= h.first_human_ts
                      )
                  )
            ) AS tight_commit_between_cnt,
            COUNT(*) FILTER (
                WHERE b.first_bot_ts < h.first_human_ts
                  AND tb.rev_parity = 1
                  AND t.event IN ('committed', 'head_ref_force_pushed')
                  AND t.rn > tb.bot_rn_approx
                  AND t.rn < tb.exact_hum_rn
            ) AS exact_commit_between_cnt
        FROM read_parquet('{f_pr}') p
        JOIN hrev h ON p.id = h.pr_id
        LEFT JOIN bot_ts b ON p.id = b.pr_id
        LEFT JOIN tl_bounds tb ON p.id = tb.pr_id
        LEFT JOIN tl_bracket t ON p.id = t.pr_id
        GROUP BY 1, 2
    )
    SELECT
        p.id AS pr_id,
        p.number AS pr_number,
        COALESCE(r.full_name, 'unknown') AS repo_full_name,
        COALESCE(p.agent, 'unknown') AS agent,
        CASE WHEN p.merged_at IS NOT NULL THEN 1 ELSE 0 END AS is_merged,
        CAST(p.created_at AS VARCHAR) AS pr_created_at,
        DATE_DIFF('second', TRY_CAST(p.created_at AS TIMESTAMPTZ), TRY_CAST(COALESCE(p.merged_at, p.closed_at) AS TIMESTAMPTZ)) / 60.0 AS lifetime_mins,
        LENGTH(COALESCE(p.body, '')) AS pr_body_chars,
        COALESCE(pio.has_linked_issue, 0) AS has_linked_issue,
        h.any_cr,
        CASE WHEN h.first_human_state = 'CHANGES_REQUESTED' THEN 1 ELSE 0 END AS first_rev_cr,
        CASE WHEN h.has_rs_app = 1 AND h.has_sub = 0 AND COALESCE(hi.inline_comments, 0) = 0 THEN 1 ELSE 0 END AS rubber_stamp_only,
        COALESCE(ms.has_manual_summon, 0) AS has_manual_summon,
        COALESCE(b.first_bot_login, 'NONE') AS first_bot_login,
        DATE_DIFF('second', TRY_CAST(p.created_at AS TIMESTAMPTZ), b.first_bot_ts) / 60.0 AS open_to_bot_m,
        DATE_DIFF('second', TRY_CAST(p.created_at AS TIMESTAMPTZ), h.first_human_ts) / 60.0 AS open_to_human_m,
        CASE
            WHEN b.first_bot_ts IS NULL THEN '3_No_Tier1_Bot'
            WHEN b.first_bot_ts < h.first_human_ts THEN '1_Bot_First'
            ELSE '2_Human_First'
        END AS arrival_order,
        COALESCE(bi.total_bot_inline_comments, 0) AS total_bot_inline_comments,
        COALESCE(bi.pre_human_bot_inline_comments, 0) AS pre_human_bot_inline_comments,
        COALESCE(bi.pre_human_bot_inline_strict_rc_user, 0) AS pre_human_bot_inline_strict_rc_user,
        COALESCE(bpc.bot_pre_human_cr, 0) AS bot_pre_human_cr,
        COALESCE(tcf.rev_parity, 0) AS rev_parity,
        COALESCE(tcf.fp_between_ts_cnt, 0) AS fp_between_ts_cnt,
        COALESCE(tcf.tight_commit_between_cnt, 0) AS tight_commit_between_cnt,
        COALESCE(tcf.exact_commit_between_cnt, 0) AS exact_commit_between_cnt
    FROM read_parquet('{f_pr}') p
    JOIN hrev h ON p.id = h.pr_id
    LEFT JOIN h_inline hi ON p.id = hi.pr_id
    LEFT JOIN bot_ts b ON p.id = b.pr_id
    LEFT JOIN bot_inline bi ON p.id = bi.pr_id
    LEFT JOIN bot_pre_cr bpc ON p.id = bpc.pr_id
    LEFT JOIN tl_commit_flags tcf ON p.id = tcf.pr_id
    LEFT JOIN read_parquet('{f_repo}') r ON p.repo_id = r.id
    LEFT JOIN manual_summon ms ON p.id = ms.pr_id
    LEFT JOIN pr_issue_oracle pio ON p.id = pio.pr_id
    ORDER BY p.id
    """

    cols = [
        "pr_id", "pr_number", "repo_full_name", "agent", "is_merged", "pr_created_at",
        "lifetime_mins", "pr_body_chars",
        "has_linked_issue", "any_cr", "first_rev_cr", "rubber_stamp_only", "has_manual_summon",
        "first_bot_login", "open_to_bot_m", "open_to_human_m", "arrival_order",
        "total_bot_inline_comments", "pre_human_bot_inline_comments",
        "pre_human_bot_inline_strict_rc_user", "bot_pre_human_cr",
        "rev_parity", "fp_between_ts_cnt", "tight_commit_between_cnt", "exact_commit_between_cnt",
    ]
    rows: List[Dict[str, Any]] = []
    for raw in con.execute(q).fetchall():
        d = dict(zip(cols, raw))
        ao = d["arrival_order"]
        if ao == "1_Bot_First":
            d["zero_inline_arm"] = (
                "1a_Bot_First_ZeroInline"
                if int(d["pre_human_bot_inline_comments"]) == 0
                else "1b_Bot_First_WithInline"
            )
            has_hybrid_commit = (
                int(d["exact_commit_between_cnt"]) > 0
                if int(d["rev_parity"]) == 1
                else int(d["tight_commit_between_cnt"]) > 0
            )
            d["commits_or_fp_between_bot_human"] = 1 if has_hybrid_commit else 0
            d["commits_or_fp_between_tight"] = 1 if int(d["tight_commit_between_cnt"]) > 0 else 0
            d["fp_between_ts_only"] = 1 if int(d["fp_between_ts_cnt"]) > 0 else 0
        else:
            d["zero_inline_arm"] = ao
            d["commits_or_fp_between_bot_human"] = 0
            d["commits_or_fp_between_tight"] = 0
            d["fp_between_ts_only"] = 0
        rows.append(d)

    # Load verified bare-git SZZ ledger (AIDev corpus)
    szz_map: Dict[Tuple[str, int], Dict[str, Any]] = {}
    with open(szz_path, "r", encoding="utf-8") as f:
        for sr in csv.DictReader(f):
            if sr["corpus"] == "AIDev":
                szz_map[(sr["repo_full_name"], int(sr["pr_number"]))] = sr

    for d in rows:
        key = (d["repo_full_name"], int(d["pr_number"]))
        if key in szz_map:
            sr = szz_map[key]
            u30 = 1 if sr["uncensored_30d"] in ("1", "True", "true") else 0
            pre_hs = int(float(sr["pre_pr_30d_hotspot_fixes"] or 0))
            d["szz_linked"] = 1
            d["szz_uncensored_30d"] = u30
            d["szz_bugfix_30d"] = int(float(sr["szz_bugfix_30d"] or 0))
            d["szz_reverted_30d"] = int(float(sr["reverted_30d"] or 0))
            d["pre_pr_30d_hotspot_fixes"] = pre_hs
            d["is_cold_file_30d"] = 1 if (u30 == 1 and pre_hs == 0) else 0
            d["szz_src_files_count"] = int(float(sr["src_files_count"] or 0))
            d["szz_test_files_count"] = int(float(sr["test_files_count"] or 0))
            d["szz_iac_boundary_touched"] = int(float(sr["iac_boundary_touched"] or 0))
            d["szz_constraint_tier"] = int(float(sr["constraint_tier"] or 0))
        else:
            d["szz_linked"] = 0
            d["szz_uncensored_30d"] = 0
            d["szz_bugfix_30d"] = 0
            d["szz_reverted_30d"] = 0
            d["pre_pr_30d_hotspot_fixes"] = 0
            d["is_cold_file_30d"] = 0
            d["szz_src_files_count"] = 0
            d["szz_test_files_count"] = 0
            d["szz_iac_boundary_touched"] = 0
            d["szz_constraint_tier"] = 0

    # Resolve exact bare-git `repo_max_dt` (matching p00b `commits[-1]['dt']` via `--first-parent --format=%aI`)
    cloned_aidev_repos = sorted({rn for rn, _ in szz_map.keys()})
    git_env = _anonymous_git_env()

    def _get_repo_max_dt(rn: str) -> Tuple[str, Optional[datetime.datetime]]:
        bare_dir = paths.clones_dir / f"{rn.replace('/', '__')}.git"
        if not (bare_dir / "HEAD").exists():
            return rn, None
        p = subprocess.run(
            ["git", "-C", str(bare_dir), "log", "--no-renames", "--first-parent", "--since=2024-01-01", "-n", "25000", "--format=%aI"],
            capture_output=True, text=True, timeout=60, check=False, env=git_env,
        )
        if p.returncode != 0 or not p.stdout.strip():
            p = subprocess.run(
                ["git", "-C", str(bare_dir), "log", "--no-renames", "--first-parent", "-n", "6000", "--format=%aI"],
                capture_output=True, text=True, timeout=60, check=False, env=git_env,
            )
        dts = [parse_iso_ts(ln.strip()) for ln in p.stdout.splitlines() if ln.strip()]
        valid_dts = [dt for dt in dts if dt is not None]
        return rn, max(valid_dts) if valid_dts else None

    repo_max_dt_map: Dict[str, datetime.datetime] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(_get_repo_max_dt, rn) for rn in cloned_aidev_repos]):
            rn, max_dt = fut.result()
            if max_dt is not None:
                repo_max_dt_map[rn] = max_dt

    y_audit_counts: Dict[str, Counter] = defaultdict(Counter)
    for d in rows:
        rn = d["repo_full_name"]
        arm = d["zero_inline_arm"]
        if rn not in repo_max_dt_map:
            d["repo_max_dt_utc"] = ""
            d["calendar_eligible_30d"] = 0
            d["y_escaped_eligible_30d"] = 0
            d["y_escaped_bug_30d"] = 0
            d["y_escaped_cold_bug_30d"] = 0
            continue

        max_dt = repo_max_dt_map[rn]
        d["repo_max_dt_utc"] = max_dt.isoformat()
        open_dt = parse_iso_ts(str(d.get("pr_created_at") or ""))
        cal_ok = open_dt is not None and (max_dt - open_dt).total_seconds() >= 30 * 86400
        d["calendar_eligible_30d"] = 1 if cal_ok else 0
        if not cal_ok:
            y_audit_counts[arm]["excluded_calendar_lt_30d"] += 1
            d["y_escaped_eligible_30d"] = 0
            d["y_escaped_bug_30d"] = 0
            d["y_escaped_cold_bug_30d"] = 0
            continue

        if int(d["is_merged"]) == 0:
            y_audit_counts[arm]["eligible_unmerged"] += 1
            d["y_escaped_eligible_30d"] = 1
            d["y_escaped_bug_30d"] = 0
            d["y_escaped_cold_bug_30d"] = 0
        elif int(d["szz_uncensored_30d"]) == 1:
            y_audit_counts[arm]["eligible_merged_u30"] += 1
            bug = int(d["szz_bugfix_30d"])
            cold = int(d["is_cold_file_30d"])
            d["y_escaped_eligible_30d"] = 1
            d["y_escaped_bug_30d"] = bug
            d["y_escaped_cold_bug_30d"] = 1 if (bug == 1 and cold == 1) else 0
        else:
            y_audit_counts[arm]["excluded_merged_unlinked_or_censored"] += 1
            d["y_escaped_eligible_30d"] = 0
            d["y_escaped_bug_30d"] = 0
            d["y_escaped_cold_bug_30d"] = 0

    # Shared repository memberships
    by_repo_arms: Dict[str, set] = defaultdict(set)
    by_repo_zi_arms: Dict[str, set] = defaultdict(set)
    for d in rows:
        by_repo_arms[d["repo_full_name"]].add(d["arrival_order"])
        by_repo_zi_arms[d["repo_full_name"]].add(d["zero_inline_arm"])

    shared_bf_hf = {rn for rn, s in by_repo_arms.items() if {"1_Bot_First", "2_Human_First"} <= s}
    shared_bf_nb = {rn for rn, s in by_repo_arms.items() if {"1_Bot_First", "3_No_Tier1_Bot"} <= s}
    shared_hf_nb = {rn for rn, s in by_repo_arms.items() if {"2_Human_First", "3_No_Tier1_Bot"} <= s}
    shared_zi_nb = {rn for rn, s in by_repo_zi_arms.items() if {"1a_Bot_First_ZeroInline", "3_No_Tier1_Bot"} <= s}
    shared_3arm = {rn for rn, s in by_repo_arms.items() if len(s) == 3}

    for d in rows:
        rn = d["repo_full_name"]
        d["in_shared_bf_hf_repos"] = 1 if rn in shared_bf_hf else 0
        d["in_shared_bf_nobot_repos"] = 1 if rn in shared_bf_nb else 0
        d["in_shared_zi_nobot_repos"] = 1 if rn in shared_zi_nb else 0
        d["in_shared_3arm_repos"] = 1 if rn in shared_3arm else 0

    # Load p18 line-blame calibration precision
    with open(p18_json_path, "r", encoding="utf-8") as f:
        p18_obj = json.load(f)
    bl_meta = p18_obj["module3_szz_regressions_and_blame"]["line_level_git_blame_audit"]
    pooled_verifiable = int(bl_meta["total_verifiable"])
    pooled_strict_k = sum(int(v["strict_line_blame_hits"]) for v in bl_meta["by_arm"].values())
    pooled_sp_k = sum(
        int(v["strict_line_blame_hits"]) + int(v["proximity_hunk_hits"])
        for v in bl_meta["by_arm"].values()
    )

    # Also cross-tabulate p18's N=233 verifiable line-blame PRs directly against arrival order
    pr_to_arm = {(d["repo_full_name"], int(d["pr_number"])): d["zero_inline_arm"] for d in rows}
    blame_by_arrival: Dict[str, Dict[str, int]] = defaultdict(lambda: {"verifiable": 0, "strict": 0, "prox": 0})
    with open(blame_log_path, "r", encoding="utf-8") as f:
        for br in csv.DictReader(f):
            if br["blame_verdict"] in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY"):
                continue
            key = (br["repo_full_name"], int(br["pr_number"]))
            arm = pr_to_arm.get(key, "Unreviewed_or_Other")
            blame_by_arrival[arm]["verifiable"] += 1
            if br["blame_verdict"] == "STRICT_LINE_BLAME_HIT":
                blame_by_arrival[arm]["strict"] += 1
            elif br["blame_verdict"] == "PROXIMITY_HUNK_HIT":
                blame_by_arrival[arm]["prox"] += 1

    meta = {
        "pr_commits_schema_cols": pr_commits_cols,
        "cloned_aidev_repos_resolved": len(repo_max_dt_map),
        "y_escaped_eligibility_audit": {k: dict(v) for k, v in sorted(y_audit_counts.items())},
        "shared_bf_hf_repos": len(shared_bf_hf),
        "shared_bf_nobot_repos": len(shared_bf_nb),
        "shared_hf_nobot_repos": len(shared_hf_nb),
        "shared_zi_nobot_repos": len(shared_zi_nb),
        "shared_3arm_repos": len(shared_3arm),
        "p18_blame_pooled": {
            "verifiable_n": pooled_verifiable,
            "strict_k": pooled_strict_k,
            "strict_pct": round(100.0 * pooled_strict_k / max(1, pooled_verifiable), 2),
            "strict_or_prox_k": pooled_sp_k,
            "strict_or_prox_pct": round(100.0 * pooled_sp_k / max(1, pooled_verifiable), 2),
            "arm_prosebot_human": bl_meta["by_arm"]["Agent+ProseBot+Human"],
            "arm_human_only": bl_meta["by_arm"]["Agent+HumanOnly"],
        },
        "blame_crosswalk_by_arrival_order": {k: dict(v) for k, v in sorted(blame_by_arrival.items())},
    }

    log.info(
        "Loaded N=%d curated reviewed PRs (Bot_First=%d [ZeroInline=%d, WithInline=%d], "
        "Human_First=%d, No_Tier1_Bot=%d) | SZZ uncensored-30d=%d | Y_escaped eligible=%d (%d repos)",
        len(rows),
        sum(1 for r in rows if r["arrival_order"] == "1_Bot_First"),
        sum(1 for r in rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"),
        sum(1 for r in rows if r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        sum(1 for r in rows if r["arrival_order"] == "2_Human_First"),
        sum(1 for r in rows if r["arrival_order"] == "3_No_Tier1_Bot"),
        sum(1 for r in rows if r["szz_uncensored_30d"] == 1),
        sum(1 for r in rows if r["y_escaped_eligible_30d"] == 1),
        len(repo_max_dt_map),
    )
    return rows, meta


# ---------------------------------------------------------------------------
# Pre-Treatment Regression Helpers
# ---------------------------------------------------------------------------


def _run_pretreatment_logit(
    subset: List[Dict[str, Any]],
    all_rows_for_baseline: List[Dict[str, Any]],
    baseline_col: str,
    outcome_col: str,
    treatment_specs: List[Tuple[str, Callable[[Dict[str, Any]], float]]],
    include_manual_summon: bool = True,
    include_open_to_human: bool = True,
) -> Dict[str, Any]:
    """Run strictly pre-treatment MLE logistic regression with LOO repository baseline."""
    repo_sum: Dict[str, int] = defaultdict(int)
    repo_n: Dict[str, int] = defaultdict(int)
    glob_prior = sum(int(r[baseline_col]) for r in all_rows_for_baseline) / max(1, len(all_rows_for_baseline))
    for r in all_rows_for_baseline:
        repo_sum[r["repo_full_name"]] += int(r[baseline_col])
        repo_n[r["repo_full_name"]] += 1

    valid = [
        r for r in subset
        if not include_open_to_human or (r["open_to_human_m"] is not None and float(r["open_to_human_m"]) >= 0.0)
    ]
    top_agents = [a for a, _ in Counter(r["agent"] for r in valid).most_common(5)]
    ref_agent = top_agents[0]
    agent_dummies = top_agents[1:]

    feat_names = [nm for nm, _ in treatment_specs] + [f"repo_loo_{baseline_col}_baseline"]
    if include_open_to_human:
        feat_names.append("log1p_open_to_human_mins")
    feat_names.extend(["log1p_pr_body_chars", "has_linked_issue_oracle"])
    if include_manual_summon:
        feat_names.append("has_manual_summon")
    feat_names.extend([f"agent_{a}" for a in agent_dummies])

    X_rows: List[List[float]] = []
    y_vals: List[int] = []
    for r in valid:
        rn = r["repo_full_name"]
        n_other = repo_n[rn] - 1
        k_other = repo_sum[rn] - int(r[baseline_col])
        loo_rate = (k_other + 5.0 * glob_prior) / (n_other + 5.0)
        vec = [float(fn(r)) for _, fn in treatment_specs] + [float(loo_rate)]
        if include_open_to_human:
            vec.append(math.log1p(max(0.0, float(r["open_to_human_m"]))))
        vec.extend([
            math.log1p(max(0.0, float(r["pr_body_chars"]))),
            float(r["has_linked_issue"]),
        ])
        if include_manual_summon:
            vec.append(float(r["has_manual_summon"]))
        vec.extend([1.0 if r["agent"] == a else 0.0 for a in agent_dummies])
        X_rows.append(vec)
        y_vals.append(int(r[outcome_col]))

    res = fit_logistic_regression_mle(np.array(X_rows, dtype=np.float64), np.array(y_vals), feat_names)
    res["reference_agent"] = ref_agent
    res["baseline_col"] = baseline_col
    return res


# ---------------------------------------------------------------------------
# Test A: ZeroInline, ZeroCommit, & Per-Bot Stratification
# ---------------------------------------------------------------------------


def run_test_a_zeroinline_and_commits(
    rows: List[Dict[str, Any]],
    log: Any,
) -> Dict[str, Any]:
    log.info("=== TEST A: ZeroInline Decomposition, Pre-Human Commit Check & Per-Bot Stratification ===")
    by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_repo[r["repo_full_name"]].append(r)

    bf_all = [r for r in rows if r["arrival_order"] == "1_Bot_First"]
    bf_zi = [r for r in rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"]
    bf_wi = [r for r in rows if r["zero_inline_arm"] == "1b_Bot_First_WithInline"]
    hf = [r for r in rows if r["arrival_order"] == "2_Human_First"]
    nb = [r for r in rows if r["arrival_order"] == "3_No_Tier1_Bot"]
    cohort_c = [r for r in rows if r["arrival_order"] in ("1_Bot_First", "2_Human_First")]

    # A1. 4-Arm Summary (plus pooled Bot_First)
    arm_groups = [
        ("1_Bot_First_Pooled", bf_all),
        ("1a_Bot_First_ZeroInline", bf_zi),
        ("1b_Bot_First_WithInline", bf_wi),
        ("2_Human_First", hf),
        ("3_No_Tier1_Bot", nb),
    ]
    arm_summary: Dict[str, Any] = {}
    for name, grp in arm_groups:
        arm_summary[name] = {
            "n_prs": len(grp),
            "first_rev_cr": summarize_arm_outcome(grp, "first_rev_cr"),
            "any_cr": summarize_arm_outcome(grp, "any_cr"),
            "is_merged": summarize_arm_outcome(grp, "is_merged"),
            "rubber_stamp_only": summarize_arm_outcome(grp, "rubber_stamp_only"),
            "bot_pre_human_cr_k": sum(int(r["bot_pre_human_cr"]) for r in grp),
        }

    # Sensitivity: Total inline == 0 (across entire PR)
    bf_tot_zi = [r for r in bf_all if int(r["total_bot_inline_comments"]) == 0]
    bf_tot_wi = [r for r in bf_all if int(r["total_bot_inline_comments"]) > 0]
    total_inline_sensitivity = {
        "Bot_First_ZeroTotalInline": {
            "n_prs": len(bf_tot_zi),
            "first_rev_cr": summarize_arm_outcome(bf_tot_zi, "first_rev_cr"),
            "any_cr": summarize_arm_outcome(bf_tot_zi, "any_cr"),
            "is_merged": summarize_arm_outcome(bf_tot_zi, "is_merged"),
        },
        "Bot_First_WithTotalInline": {
            "n_prs": len(bf_tot_wi),
            "first_rev_cr": summarize_arm_outcome(bf_tot_wi, "first_rev_cr"),
            "any_cr": summarize_arm_outcome(bf_tot_wi, "any_cr"),
            "is_merged": summarize_arm_outcome(bf_tot_wi, "is_merged"),
        },
    }

    # A2. Pairwise + Within-Repo MH contrasts across first_rev_cr, any_cr, is_merged
    contrast_specs = [
        ("Bot_First_ZeroInline_vs_Human_First", bf_zi, hf, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "2_Human_First"),
        ("Bot_First_ZeroInline_vs_No_Tier1_Bot", bf_zi, nb, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_WithInline_vs_Human_First", bf_wi, hf, lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline", lambda r: r["arrival_order"] == "2_Human_First"),
        ("Bot_First_WithInline_vs_No_Tier1_Bot", bf_wi, nb, lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_ZeroInline_vs_WithInline", bf_zi, bf_wi, lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("Bot_First_Pooled_vs_No_Tier1_Bot", bf_all, nb, lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Human_First_vs_No_Tier1_Bot_Placebo", hf, nb, lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]
    contrasts: List[Dict[str, Any]] = []
    for cname, tr, cr, t_pred, c_pred in contrast_specs:
        for outcome in ("first_rev_cr", "any_cr", "is_merged"):
            contrasts.append(compare_two_arms(cname, tr, cr, outcome, by_repo, t_pred, c_pred))

    # A3. Strictly Pre-Treatment Multivariable Logistic Regressions
    cohort_c_specs = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
        ("is_bot_first_withinline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
    ]
    all_specs = cohort_c_specs + [
        ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
    ]

    regressions = {
        "cohort_c_first_rev_cr_ref_human_first": _run_pretreatment_logit(
            cohort_c, rows, "any_cr", "first_rev_cr", cohort_c_specs, include_manual_summon=True
        ),
        "cohort_c_first_rev_cr_no_summon_ref_human_first": _run_pretreatment_logit(
            [r for r in cohort_c if int(r["has_manual_summon"]) == 0],
            rows, "any_cr", "first_rev_cr", cohort_c_specs, include_manual_summon=False,
        ),
        "all_6004_first_rev_cr_ref_no_tier1_bot": _run_pretreatment_logit(
            rows, rows, "any_cr", "first_rev_cr", all_specs, include_manual_summon=True
        ),
        "all_6004_first_rev_cr_no_summon_ref_no_tier1_bot": _run_pretreatment_logit(
            [r for r in rows if int(r["has_manual_summon"]) == 0],
            rows, "any_cr", "first_rev_cr", all_specs, include_manual_summon=False,
        ),
        "all_6004_any_cr_ref_no_tier1_bot": _run_pretreatment_logit(
            rows, rows, "any_cr", "any_cr", all_specs, include_manual_summon=True
        ),
        "all_6004_first_rev_cr_loo_f1_sensitivity": _run_pretreatment_logit(
            rows, rows, "first_rev_cr", "first_rev_cr", all_specs, include_manual_summon=True
        ),
    }

    # A4. Pre-Human Bot-Fix Commit Check (pr_timeline.parquet)
    bf_zero_comm = [r for r in bf_all if int(r["commits_or_fp_between_bot_human"]) == 0]
    bf_has_comm = [r for r in bf_all if int(r["commits_or_fp_between_bot_human"]) == 1]
    bf_zi_zc = [r for r in bf_zi if int(r["commits_or_fp_between_bot_human"]) == 0]
    bf_zi_hc = [r for r in bf_zi if int(r["commits_or_fp_between_bot_human"]) == 1]
    bf_wi_zc = [r for r in bf_wi if int(r["commits_or_fp_between_bot_human"]) == 0]
    bf_wi_hc = [r for r in bf_wi if int(r["commits_or_fp_between_bot_human"]) == 1]

    # Sensitivity views on commit check
    bf_tight_zc = [r for r in bf_all if int(r["commits_or_fp_between_tight"]) == 0]
    bf_tight_hc = [r for r in bf_all if int(r["commits_or_fp_between_tight"]) == 1]
    bf_revpar = [r for r in bf_all if int(r["rev_parity"]) == 1]
    bf_revpar_zc = [r for r in bf_revpar if int(r["commits_or_fp_between_bot_human"]) == 0]
    bf_revpar_hc = [r for r in bf_revpar if int(r["commits_or_fp_between_bot_human"]) == 1]
    bf_fp_only_zero = [r for r in bf_all if int(r["fp_between_ts_only"]) == 0]
    bf_fp_only_has = [r for r in bf_all if int(r["fp_between_ts_only"]) == 1]

    commit_check = {
        "hybrid_exact_plus_tight": {
            "Zero_Commit_Between_Bot_And_Human": {
                "n_prs": len(bf_zero_comm),
                "first_rev_cr": summarize_arm_outcome(bf_zero_comm, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_zero_comm, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_zero_comm, "is_merged"),
            },
            "Has_Commit_Between_Bot_And_Human": {
                "n_prs": len(bf_has_comm),
                "first_rev_cr": summarize_arm_outcome(bf_has_comm, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_has_comm, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_has_comm, "is_merged"),
            },
            "mh_zero_commit_vs_human_first_f1": compute_within_repo_mh(
                by_repo,
                lambda r: r["arrival_order"] == "1_Bot_First" and int(r["commits_or_fp_between_bot_human"]) == 0,
                lambda r: r["arrival_order"] == "2_Human_First",
                "first_rev_cr",
            ),
            "mh_zero_commit_vs_no_bot_f1": compute_within_repo_mh(
                by_repo,
                lambda r: r["arrival_order"] == "1_Bot_First" and int(r["commits_or_fp_between_bot_human"]) == 0,
                lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
                "first_rev_cr",
            ),
        },
        "zeroinline_x_zerocommit_2x2": {
            "ZeroInline_ZeroCommit": {
                "n_prs": len(bf_zi_zc),
                "first_rev_cr": summarize_arm_outcome(bf_zi_zc, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_zi_zc, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_zi_zc, "is_merged"),
            },
            "ZeroInline_HasCommit": {
                "n_prs": len(bf_zi_hc),
                "first_rev_cr": summarize_arm_outcome(bf_zi_hc, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_zi_hc, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_zi_hc, "is_merged"),
            },
            "WithInline_ZeroCommit": {
                "n_prs": len(bf_wi_zc),
                "first_rev_cr": summarize_arm_outcome(bf_wi_zc, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_wi_zc, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_wi_zc, "is_merged"),
            },
            "WithInline_HasCommit": {
                "n_prs": len(bf_wi_hc),
                "first_rev_cr": summarize_arm_outcome(bf_wi_hc, "first_rev_cr"),
                "any_cr": summarize_arm_outcome(bf_wi_hc, "any_cr"),
                "is_merged": summarize_arm_outcome(bf_wi_hc, "is_merged"),
            },
            "pure_zero_zi_zc_vs_human_first": compare_two_arms(
                "ZeroInline_ZeroCommit_vs_Human_First",
                bf_zi_zc,
                hf,
                "first_rev_cr",
                by_repo,
                lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" and int(r["commits_or_fp_between_bot_human"]) == 0,
                lambda r: r["arrival_order"] == "2_Human_First",
            ),
            "pure_zero_zi_zc_vs_no_tier1_bot": compare_two_arms(
                "ZeroInline_ZeroCommit_vs_No_Tier1_Bot",
                bf_zi_zc,
                nb,
                "first_rev_cr",
                by_repo,
                lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" and int(r["commits_or_fp_between_bot_human"]) == 0,
                lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
            ),
            "logit_6004_zi_zc_decomposition": _run_pretreatment_logit(
                rows,
                rows,
                "any_cr",
                "first_rev_cr",
                [
                    ("is_zi_zero_commit", lambda r: 1.0 if (r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" and int(r["commits_or_fp_between_bot_human"]) == 0) else 0.0),
                    ("is_zi_has_commit", lambda r: 1.0 if (r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" and int(r["commits_or_fp_between_bot_human"]) == 1) else 0.0),
                    ("is_with_inline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
                    ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
                ],
                include_manual_summon=True,
            ),
        },
        "sensitivity_views": {
            "exact_review_parity_subset_n": len(bf_revpar),
            "exact_revpar_zero_commit": summarize_arm_outcome(bf_revpar_zc, "first_rev_cr"),
            "exact_revpar_has_commit": summarize_arm_outcome(bf_revpar_hc, "first_rev_cr"),
            "tight_bracket_zero_commit": summarize_arm_outcome(bf_tight_zc, "first_rev_cr"),
            "tight_bracket_has_commit": summarize_arm_outcome(bf_tight_hc, "first_rev_cr"),
            "force_push_only_zero": summarize_arm_outcome(bf_fp_only_zero, "first_rev_cr"),
            "force_push_only_has": summarize_arm_outcome(bf_fp_only_has, "first_rev_cr"),
        },
    }

    # A5. Per-Bot Stratification (N >= 15 in Cohort C)
    by_bot: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in cohort_c:
        by_bot[r["first_bot_login"]].append(r)

    per_bot_rows: List[Dict[str, Any]] = []
    for bname, items in sorted(by_bot.items(), key=lambda kv: -len(kv[1])):
        if len(items) < 15:
            continue
        b_bf = [x for x in items if x["arrival_order"] == "1_Bot_First"]
        b_zi = [x for x in b_bf if x["zero_inline_arm"] == "1a_Bot_First_ZeroInline"]
        b_hf = [x for x in items if x["arrival_order"] == "2_Human_First"]
        bf_repos = {x["repo_full_name"] for x in b_bf}
        same_repo_nb = [
            x for rn in sorted(bf_repos) for x in by_repo[rn] if x["arrival_order"] == "3_No_Tier1_Bot"
        ]
        # Within-repo MH of this bot's Bot_First vs same-repo No_Tier1_Bot
        mh_vs_nb_f1 = compute_within_repo_mh(
            {rn: by_repo[rn] for rn in bf_repos},
            lambda x, bn=bname: x["arrival_order"] == "1_Bot_First" and x["first_bot_login"] == bn,
            lambda x: x["arrival_order"] == "3_No_Tier1_Bot",
            "first_rev_cr",
        )
        mh_vs_nb_mrg = compute_within_repo_mh(
            {rn: by_repo[rn] for rn in bf_repos},
            lambda x, bn=bname: x["arrival_order"] == "1_Bot_First" and x["first_bot_login"] == bn,
            lambda x: x["arrival_order"] == "3_No_Tier1_Bot",
            "is_merged",
        )
        mh_vs_hf_f1 = compute_within_repo_mh(
            by_repo,
            lambda x, bn=bname: x["arrival_order"] == "1_Bot_First" and x["first_bot_login"] == bn,
            lambda x, bn=bname: x["arrival_order"] == "2_Human_First" and x["first_bot_login"] == bn,
            "first_rev_cr",
        )
        bf_f1_k = sum(int(x["first_rev_cr"]) for x in b_bf)
        hf_f1_k = sum(int(x["first_rev_cr"]) for x in b_hf)
        nb_f1_k = sum(int(x["first_rev_cr"]) for x in same_repo_nb)
        per_bot_rows.append({
            "bot_login": bname,
            "n_cohort_c": len(items),
            "n_bot_first": len(b_bf),
            "n_bf_zero_inline": len(b_zi),
            "bf_first_rev_cr": summarize_arm_outcome(b_bf, "first_rev_cr"),
            "bf_any_cr": summarize_arm_outcome(b_bf, "any_cr"),
            "bf_is_merged": summarize_arm_outcome(b_bf, "is_merged"),
            "n_human_first": len(b_hf),
            "hf_first_rev_cr": summarize_arm_outcome(b_hf, "first_rev_cr"),
            "hf_any_cr": summarize_arm_outcome(b_hf, "any_cr"),
            "same_repo_no_bot_n": len(same_repo_nb),
            "same_repo_no_bot_first_rev_cr": summarize_arm_outcome(same_repo_nb, "first_rev_cr"),
            "same_repo_no_bot_is_merged": summarize_arm_outcome(same_repo_nb, "is_merged"),
            "fisher_p_bf_vs_hf_f1": fisher_exact_2x2(hf_f1_k, len(b_hf), bf_f1_k, len(b_bf)) if (b_bf and b_hf) else 1.0,
            "fisher_p_bf_vs_same_repo_nb_f1": fisher_exact_2x2(nb_f1_k, len(same_repo_nb), bf_f1_k, len(b_bf)) if (b_bf and same_repo_nb) else 1.0,
            "mh_bf_vs_hf_f1": mh_vs_hf_f1,
            "mh_bf_vs_nb_f1": mh_vs_nb_f1,
            "mh_bf_vs_nb_merged": mh_vs_nb_mrg,
        })

    log.info(
        "Test A summary: ZeroInline N=%d (first_rev_cr=%.2f%%, merge=%.2f%%) | "
        "WithInline N=%d (first_rev_cr=%.2f%%, merge=%.2f%%) | "
        "Human_First N=%d (first_rev_cr=%.2f%%) | ZeroInline&ZeroCommit N=%d (first_rev_cr=%.2f%%)",
        len(bf_zi), arm_summary["1a_Bot_First_ZeroInline"]["first_rev_cr"]["pct"], arm_summary["1a_Bot_First_ZeroInline"]["is_merged"]["pct"],
        len(bf_wi), arm_summary["1b_Bot_First_WithInline"]["first_rev_cr"]["pct"], arm_summary["1b_Bot_First_WithInline"]["is_merged"]["pct"],
        len(hf), arm_summary["2_Human_First"]["first_rev_cr"]["pct"],
        len(bf_zi_zc), commit_check["zeroinline_x_zerocommit_2x2"]["ZeroInline_ZeroCommit"]["first_rev_cr"]["pct"],
    )

    return {
        "arm_summary": arm_summary,
        "total_inline_sensitivity": total_inline_sensitivity,
        "contrasts": contrasts,
        "multivariable_logistic_regressions": regressions,
        "pre_human_commit_check": commit_check,
        "per_bot_stratification_n_ge_15": per_bot_rows,
    }


# ---------------------------------------------------------------------------
# Test B: Same-Repo Merge Inflation, SZZ & Net Defect Throughput Yield
# ---------------------------------------------------------------------------


def _summarize_szz_arm(u30_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    cold = [r for r in u30_rows if int(r["is_cold_file_30d"]) == 1]
    n_all = len(u30_rows)
    k_all = sum(int(r["szz_bugfix_30d"]) for r in u30_rows)
    rev_all = sum(int(r["szz_reverted_30d"]) for r in u30_rows)
    n_cold = len(cold)
    k_cold = sum(int(r["szz_bugfix_30d"]) for r in cold)
    lo_a, hi_a = wilson_ci(k_all, n_all)
    lo_c, hi_c = wilson_ci(k_cold, n_cold)
    return {
        "n_u30": n_all,
        "szz_30d_k": k_all,
        "szz_30d_pct": round(100.0 * k_all / n_all, 2) if n_all else 0.0,
        "szz_30d_ci95": [round(100.0 * lo_a, 2), round(100.0 * hi_a, 2)],
        "reverted_30d_pct": round(100.0 * rev_all / n_all, 2) if n_all else 0.0,
        "cold_n_u30": n_cold,
        "cold_szz_30d_k": k_cold,
        "cold_szz_30d_pct": round(100.0 * k_cold / n_cold, 2) if n_cold else 0.0,
        "cold_szz_30d_ci95": [round(100.0 * lo_c, 2), round(100.0 * hi_c, 2)],
        "mean_src_files": round(sum(int(r["szz_src_files_count"]) for r in u30_rows) / n_all, 2) if n_all else 0.0,
        "mean_pre_30d_hotspots": round(sum(int(r["pre_pr_30d_hotspot_fixes"]) for r in u30_rows) / n_all, 3) if n_all else 0.0,
    }


def run_test_b_yield_and_reverse_causality(
    rows: List[Dict[str, Any]],
    meta: Dict[str, Any],
    log: Any,
) -> Dict[str, Any]:
    log.info("=== TEST B: Same-Repo Merge Inflation, SZZ Parity & Net Defect Throughput Yield ===")
    by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_repo[r["repo_full_name"]].append(r)

    # B1. Same-Repo Restricted Governance & Merge Checks
    shared_bf_nb_rows = [r for r in rows if int(r["in_shared_bf_nobot_repos"]) == 1 and r["arrival_order"] in ("1_Bot_First", "3_No_Tier1_Bot")]
    shared_zi_nb_rows = [r for r in rows if int(r["in_shared_zi_nobot_repos"]) == 1 and r["zero_inline_arm"] in ("1a_Bot_First_ZeroInline", "3_No_Tier1_Bot")]
    shared_3arm_rows = [r for r in rows if int(r["in_shared_3arm_repos"]) == 1]

    same_repo_governance = {
        "shared_bf_vs_nobot_repos_count": meta["shared_bf_nobot_repos"],
        "shared_bf_vs_nobot_n_prs": len(shared_bf_nb_rows),
        "shared_bf_vs_nobot_first_rev_cr": compare_two_arms(
            "Shared_BF_vs_NoBot_first_rev_cr",
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "1_Bot_First"],
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "3_No_Tier1_Bot"],
            "first_rev_cr", by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "shared_bf_vs_nobot_any_cr": compare_two_arms(
            "Shared_BF_vs_NoBot_any_cr",
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "1_Bot_First"],
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "3_No_Tier1_Bot"],
            "any_cr", by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "shared_bf_vs_nobot_is_merged": compare_two_arms(
            "Shared_BF_vs_NoBot_is_merged",
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "1_Bot_First"],
            [r for r in shared_bf_nb_rows if r["arrival_order"] == "3_No_Tier1_Bot"],
            "is_merged", by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "shared_zi_vs_nobot_repos_count": meta["shared_zi_nobot_repos"],
        "shared_zi_vs_nobot_is_merged": compare_two_arms(
            "Shared_ZI_vs_NoBot_is_merged",
            [r for r in shared_zi_nb_rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"],
            [r for r in shared_zi_nb_rows if r["zero_inline_arm"] == "3_No_Tier1_Bot"],
            "is_merged", by_repo,
            lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
            lambda r: r["zero_inline_arm"] == "3_No_Tier1_Bot",
        ),
        "shared_3arm_repos_count": meta["shared_3arm_repos"],
        "shared_3arm_summary": {
            arm: {
                "n_prs": len([r for r in shared_3arm_rows if r["arrival_order"] == arm]),
                "first_rev_cr": summarize_arm_outcome([r for r in shared_3arm_rows if r["arrival_order"] == arm], "first_rev_cr"),
                "any_cr": summarize_arm_outcome([r for r in shared_3arm_rows if r["arrival_order"] == arm], "any_cr"),
                "is_merged": summarize_arm_outcome([r for r in shared_3arm_rows if r["arrival_order"] == arm], "is_merged"),
            }
            for arm in ("1_Bot_First", "2_Human_First", "3_No_Tier1_Bot")
        },
    }

    # B1b. Selection Confounding & PR-Lifetime Survival Audit on `is_merged`
    def _median_or_none(vals: List[float]) -> Optional[float]:
        if not vals:
            return None
        s = sorted(vals)
        m = len(s)
        return round(s[m // 2] if m % 2 == 1 else 0.5 * (s[m // 2 - 1] + s[m // 2]), 2)

    lifetime_summary: Dict[str, Any] = {}
    for arm_lbl, pred in [
        ("1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"),
        ("1b_Bot_First_WithInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("1_Bot_First_Pooled", lambda r: r["arrival_order"] == "1_Bot_First"),
        ("2_Human_First", lambda r: r["arrival_order"] == "2_Human_First"),
        ("3_No_Tier1_Bot", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]:
        sub = [r for r in rows if pred(r)]
        lt_all = [float(r["lifetime_mins"]) for r in sub if r["lifetime_mins"] is not None]
        lt_unm = [float(r["lifetime_mins"]) for r in sub if int(r["is_merged"]) == 0 and r["lifetime_mins"] is not None]
        lt_mrg = [float(r["lifetime_mins"]) for r in sub if int(r["is_merged"]) == 1 and r["lifetime_mins"] is not None]
        lifetime_summary[arm_lbl] = {
            "n_prs": len(sub),
            "open_unclosed_n": sum(1 for r in sub if r["lifetime_mins"] is None),
            "median_all_mins": _median_or_none(lt_all),
            "median_unmerged_closed_mins": _median_or_none(lt_unm),
            "median_merged_mins": _median_or_none(lt_mrg),
            "closed_or_merged_lt_5m": sum(1 for r in sub if r["lifetime_mins"] is not None and float(r["lifetime_mins"]) < 5.0),
            "closed_or_merged_lt_15m": sum(1 for r in sub if r["lifetime_mins"] is not None and float(r["lifetime_mins"]) < 15.0),
            "closed_or_merged_lt_60m": sum(1 for r in sub if r["lifetime_mins"] is not None and float(r["lifetime_mins"]) < 60.0),
        }

    lifetime_survival_mh: Dict[str, Any] = {}
    for thr_mins in (0, 5, 15, 60):
        filtered_by_repo: Dict[str, List[Dict[str, Any]]] = {
            rn: [r for r in lst if r["lifetime_mins"] is None or float(r["lifetime_mins"]) >= thr_mins]
            for rn, lst in by_repo.items()
        }
        thr_key = f"surviving_ge_{thr_mins}m"
        lifetime_survival_mh[thr_key] = {
            "Bot_First_vs_No_Tier1_Bot": compute_within_repo_mh(
                filtered_by_repo,
                lambda r: r["arrival_order"] == "1_Bot_First",
                lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
                "is_merged",
            ),
            "Bot_First_ZeroInline_vs_No_Tier1_Bot": compute_within_repo_mh(
                filtered_by_repo,
                lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
                lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
                "is_merged",
            ),
            "Human_First_vs_No_Tier1_Bot": compute_within_repo_mh(
                filtered_by_repo,
                lambda r: r["arrival_order"] == "2_Human_First",
                lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
                "is_merged",
            ),
            "Bot_First_ZeroInline_vs_Human_First": compute_within_repo_mh(
                filtered_by_repo,
                lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
                lambda r: r["arrival_order"] == "2_Human_First",
                "is_merged",
            ),
            "Bot_First_ZeroInline_vs_WithInline": compute_within_repo_mh(
                filtered_by_repo,
                lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
                lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline",
                "is_merged",
            ),
        }

    merge_selection_audit = {
        "lifetime_summary_by_arm": lifetime_summary,
        "within_repo_is_merged_by_lifetime_threshold": lifetime_survival_mh,
        "interpretation": (
            "Both Bot_First (OR_MH=1.47) and Human_First (OR_MH=1.50, surviving >=60m OR_MH=1.60, p=0.0195) "
            "merge more often than No_Tier1_Bot in shared repos, proving bot-eligibility/readiness selection "
            "confounds Bot_First vs No_Tier1_Bot merge comparisons. Within Cohort C (100% bot-reviewed), "
            "ZeroInline merges more than WithInline (OR_MH=1.59, p=0.0486; logit OR=1.71, p=0.00112), while "
            "ZeroInline vs Human_First is null within shared repos (OR_MH=1.08, p=0.915) despite Cohort-C logit OR=1.62."
        ),
    }

    # B2. Strictly Pre-Treatment Multivariable Logistic Regression for `is_merged`
    all_specs = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
        ("is_bot_first_withinline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
        ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
    ]
    bf_pooled_specs = [
        ("is_bot_first", lambda r: 1.0 if r["arrival_order"] == "1_Bot_First" else 0.0),
        ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
    ]
    cohort_c_rows = [r for r in rows if r["arrival_order"] in ("1_Bot_First", "2_Human_First")]
    bf_only_rows = [r for r in rows if r["arrival_order"] == "1_Bot_First"]
    cohort_c_specs = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
        ("is_bot_first_withinline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
    ]
    merge_regressions = {
        "all_6004_is_merged_4arm_ref_no_tier1_bot": _run_pretreatment_logit(
            rows, rows, "is_merged", "is_merged", all_specs, include_manual_summon=True
        ),
        "all_6004_is_merged_bf_pooled_ref_no_tier1_bot": _run_pretreatment_logit(
            rows, rows, "is_merged", "is_merged", bf_pooled_specs, include_manual_summon=True
        ),
        "shared_153_repos_is_merged_4arm_ref_no_tier1_bot": _run_pretreatment_logit(
            [r for r in rows if int(r["in_shared_bf_nobot_repos"]) == 1],
            rows, "is_merged", "is_merged", all_specs, include_manual_summon=True,
        ),
        "no_summon_is_merged_4arm_ref_no_tier1_bot": _run_pretreatment_logit(
            [r for r in rows if int(r["has_manual_summon"]) == 0],
            rows, "is_merged", "is_merged", all_specs, include_manual_summon=False,
        ),
        "cohort_c_only_is_merged_ref_human_first": _run_pretreatment_logit(
            cohort_c_rows, rows, "is_merged", "is_merged", cohort_c_specs, include_manual_summon=True
        ),
        "cohort_c_only_no_summon_is_merged_ref_human_first": _run_pretreatment_logit(
            [r for r in cohort_c_rows if int(r["has_manual_summon"]) == 0],
            rows, "is_merged", "is_merged", cohort_c_specs, include_manual_summon=False,
        ),
        "bot_first_only_is_merged_zeroinline_vs_withinline": _run_pretreatment_logit(
            bf_only_rows,
            rows,
            "is_merged",
            "is_merged",
            [("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0)],
            include_manual_summon=True,
        ),
    }

    # B3. Bare-Git 30d SZZ Analysis on Curated Reviewed PRs
    u30_rows = [r for r in rows if int(r["szz_uncensored_30d"]) == 1]
    u30_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in u30_rows:
        u30_by_repo[r["repo_full_name"]].append(r)

    szz_arm_defs = [
        ("1_Bot_First_Pooled", [r for r in u30_rows if r["arrival_order"] == "1_Bot_First"]),
        ("1a_Bot_First_ZeroInline", [r for r in u30_rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"]),
        ("1b_Bot_First_WithInline", [r for r in u30_rows if r["zero_inline_arm"] == "1b_Bot_First_WithInline"]),
        ("2_Human_First", [r for r in u30_rows if r["arrival_order"] == "2_Human_First"]),
        ("3_No_Tier1_Bot", [r for r in u30_rows if r["arrival_order"] == "3_No_Tier1_Bot"]),
    ]
    szz_arms = {nm: _summarize_szz_arm(grp) for nm, grp in szz_arm_defs}

    # Same-repo MH on SZZ 30d (all files & cold files)
    u30_cold_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in u30_rows:
        if int(r["is_cold_file_30d"]) == 1:
            u30_cold_by_repo[r["repo_full_name"]].append(r)

    szz_contrasts = {
        "bf_vs_nobot_all_files": compare_two_arms(
            "SZZ30_BF_vs_NoBot_All",
            szz_arms_grp := [r for r in u30_rows if r["arrival_order"] == "1_Bot_First"],
            nb_szz_grp := [r for r in u30_rows if r["arrival_order"] == "3_No_Tier1_Bot"],
            "szz_bugfix_30d", u30_by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "bf_vs_nobot_cold_files": compare_two_arms(
            "SZZ30_BF_vs_NoBot_Cold",
            [r for r in szz_arms_grp if int(r["is_cold_file_30d"]) == 1],
            [r for r in nb_szz_grp if int(r["is_cold_file_30d"]) == 1],
            "szz_bugfix_30d", u30_cold_by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "zi_vs_nobot_all_files": compare_two_arms(
            "SZZ30_ZI_vs_NoBot_All",
            zi_szz_grp := [r for r in u30_rows if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"],
            nb_szz_grp,
            "szz_bugfix_30d", u30_by_repo,
            lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "zi_vs_nobot_cold_files": compare_two_arms(
            "SZZ30_ZI_vs_NoBot_Cold",
            [r for r in zi_szz_grp if int(r["is_cold_file_30d"]) == 1],
            [r for r in nb_szz_grp if int(r["is_cold_file_30d"]) == 1],
            "szz_bugfix_30d", u30_cold_by_repo,
            lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline",
            lambda r: r["arrival_order"] == "3_No_Tier1_Bot",
        ),
        "bf_vs_hf_all_files": compare_two_arms(
            "SZZ30_BF_vs_HF_All",
            szz_arms_grp,
            hf_szz_grp := [r for r in u30_rows if r["arrival_order"] == "2_Human_First"],
            "szz_bugfix_30d", u30_by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "2_Human_First",
        ),
        "bf_vs_hf_cold_files": compare_two_arms(
            "SZZ30_BF_vs_HF_Cold",
            [r for r in szz_arms_grp if int(r["is_cold_file_30d"]) == 1],
            [r for r in hf_szz_grp if int(r["is_cold_file_30d"]) == 1],
            "szz_bugfix_30d", u30_cold_by_repo,
            lambda r: r["arrival_order"] == "1_Bot_First",
            lambda r: r["arrival_order"] == "2_Human_First",
        ),
    }

    # Multivariable SZZ logistic regression on u30 reviewed PRs (controlling for size, hotspots, tier, repo baseline)
    def _run_szz_logit(sub_u30: List[Dict[str, Any]], include_hotspot: bool = True) -> Dict[str, Any]:
        rk: Dict[str, int] = defaultdict(int)
        rn: Dict[str, int] = defaultdict(int)
        g_rate = sum(int(r["szz_bugfix_30d"]) for r in u30_rows) / max(1, len(u30_rows))
        for r in u30_rows:
            rk[r["repo_full_name"]] += int(r["szz_bugfix_30d"])
            rn[r["repo_full_name"]] += 1
        fnames = [
            "is_bot_first_zeroinline",
            "is_bot_first_withinline",
            "is_human_first",
            "log1p_src_files_count",
        ]
        if include_hotspot:
            fnames.append("log1p_pre_pr_30d_hotspot_fixes")
        fnames.extend(["has_test_files", "iac_boundary_touched", "constraint_tier", "repo_loo_szz30_baseline"])

        X_l, y_l = [], []
        for r in sub_u30:
            rep = r["repo_full_name"]
            loo = (rk[rep] - int(r["szz_bugfix_30d"]) + 5.0 * g_rate) / (rn[rep] - 1 + 5.0)
            vec = [
                1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0,
                1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0,
                1.0 if r["arrival_order"] == "2_Human_First" else 0.0,
                math.log1p(max(0, int(r["szz_src_files_count"]))),
            ]
            if include_hotspot:
                vec.append(math.log1p(max(0, int(r["pre_pr_30d_hotspot_fixes"]))))
            vec.extend([
                1.0 if int(r["szz_test_files_count"]) > 0 else 0.0,
                float(r["szz_iac_boundary_touched"]),
                float(r["szz_constraint_tier"]),
                float(loo),
            ])
            X_l.append(vec)
            y_l.append(int(r["szz_bugfix_30d"]))
        return fit_logistic_regression_mle(np.array(X_l, dtype=np.float64), np.array(y_l), fnames)

    szz_regressions = {
        "u30_all_files_ref_no_tier1_bot": _run_szz_logit(u30_rows, include_hotspot=True),
        "u30_cold_files_ref_no_tier1_bot": _run_szz_logit(
            [r for r in u30_rows if int(r["is_cold_file_30d"]) == 1], include_hotspot=False
        ),
    }

    # B4. Net Escaped Defect Throughput Yield per 100 Submitted PRs (`merge_rate * szz_30d_rate`)
    blame_p = meta["p18_blame_pooled"]
    strict_k, cal_n = int(blame_p["strict_k"]), int(blame_p["verifiable_n"])
    sp_k = int(blame_p["strict_or_prox_k"])

    # Also arm-specific calibration precision from p18 (ProseBot+Human vs HumanOnly)
    prose_cal_ver = int(blame_p["arm_prosebot_human"]["verifiable_n"])
    prose_strict_k = int(blame_p["arm_prosebot_human"]["strict_line_blame_hits"])
    prose_sp_k = prose_strict_k + int(blame_p["arm_prosebot_human"]["proximity_hunk_hits"])
    hum_cal_ver = int(blame_p["arm_human_only"]["verifiable_n"])
    hum_strict_k = int(blame_p["arm_human_only"]["strict_line_blame_hits"])
    hum_sp_k = hum_strict_k + int(blame_p["arm_human_only"]["proximity_hunk_hits"])

    # Identify exact same-repo SZZ-covered repositories hosting BOTH Bot_First & No_Tier1_Bot in u30
    shared_szz_bf_nb_repos = {
        rn for rn, lst in u30_by_repo.items()
        if any(r["arrival_order"] == "1_Bot_First" for r in lst)
        and any(r["arrival_order"] == "3_No_Tier1_Bot" for r in lst)
    }
    shared_szz_cold_bf_nb_repos = {
        rn for rn, lst in u30_cold_by_repo.items()
        if any(r["arrival_order"] == "1_Bot_First" for r in lst)
        and any(r["arrival_order"] == "3_No_Tier1_Bot" for r in lst)
    }
    cloned_szz_repos = set(u30_by_repo.keys())

    def _build_yield_table(
        frame_label: str,
        sub_rows_for_merge: List[Dict[str, Any]],
        sub_rows_for_szz: List[Dict[str, Any]],
        cold_only: bool = False,
    ) -> Dict[str, Any]:
        arms_cfg = [
            ("1_Bot_First_Pooled", lambda r: r["arrival_order"] == "1_Bot_First"),
            ("1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"),
            ("1b_Bot_First_WithInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
            ("2_Human_First", lambda r: r["arrival_order"] == "2_Human_First"),
            ("3_No_Tier1_Bot", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ]
        raw_uncal: Dict[str, Dict[str, Any]] = {}
        raw_strict: Dict[str, Dict[str, Any]] = {}
        raw_sp: Dict[str, Dict[str, Any]] = {}
        out_arms: Dict[str, Any] = {}

        for aname, pred in arms_cfg:
            m_grp = [r for r in sub_rows_for_merge if pred(r)]
            s_grp = [
                r for r in sub_rows_for_szz
                if pred(r) and (not cold_only or int(r["is_cold_file_30d"]) == 1)
            ]
            km = sum(int(r["is_merged"]) for r in m_grp)
            nm = len(m_grp)
            ks = sum(int(r["szz_bugfix_30d"]) for r in s_grp)
            ns = len(s_grp)

            yu = compute_yield_per_100(km, nm, ks, ns, None, None)
            ys = compute_yield_per_100(km, nm, ks, ns, strict_k, cal_n)
            ysp = compute_yield_per_100(km, nm, ks, ns, sp_k, cal_n)

            # Arm-specific blame precision sensitivity (ProseBot+Human for Bot arms vs HumanOnly for NoBot)
            if aname.startswith("1") or aname == "2_Human_First":
                ack, acn, aspk = prose_strict_k, prose_cal_ver, prose_sp_k
            else:
                ack, acn, aspk = hum_strict_k, hum_cal_ver, hum_sp_k
            y_arm_s = compute_yield_per_100(km, nm, ks, ns, ack, acn)
            y_arm_sp = compute_yield_per_100(km, nm, ks, ns, aspk, acn)

            raw_uncal[aname] = yu
            raw_strict[aname] = ys
            raw_sp[aname] = ysp
            out_arms[aname] = {
                "uncalibrated_file_szz": _strip_raw_yield_keys(yu),
                "calibrated_strict_blame_pooled": _strip_raw_yield_keys(ys),
                "calibrated_strict_or_prox_pooled": _strip_raw_yield_keys(ysp),
                "calibrated_strict_arm_specific": _strip_raw_yield_keys(y_arm_s),
                "calibrated_strict_or_prox_arm_specific": _strip_raw_yield_keys(y_arm_sp),
            }

        diffs: Dict[str, Any] = {}
        for cname, t_arm, c_arm in [
            ("BF_vs_NoBot", "1_Bot_First_Pooled", "3_No_Tier1_Bot"),
            ("ZI_vs_NoBot", "1a_Bot_First_ZeroInline", "3_No_Tier1_Bot"),
            ("BF_vs_HF", "1_Bot_First_Pooled", "2_Human_First"),
            ("ZI_vs_HF", "1a_Bot_First_ZeroInline", "2_Human_First"),
        ]:
            diffs[cname] = {
                "uncalibrated_file_szz": compare_yield_per_100(raw_uncal[t_arm], raw_uncal[c_arm]),
                "calibrated_strict_blame_pooled": compare_yield_per_100(raw_strict[t_arm], raw_strict[c_arm], strict_k, cal_n),
                "calibrated_strict_or_prox_pooled": compare_yield_per_100(raw_sp[t_arm], raw_sp[c_arm], sp_k, cal_n),
            }

        return {
            "frame": frame_label,
            "cold_files_only": cold_only,
            "arms": out_arms,
            "differences": diffs,
        }

    shared_szz_merge_rows = [r for r in rows if r["repo_full_name"] in shared_szz_bf_nb_repos]
    shared_szz_u30_rows = [r for r in u30_rows if r["repo_full_name"] in shared_szz_bf_nb_repos]
    shared_szz_cold_merge_rows = [r for r in rows if r["repo_full_name"] in shared_szz_cold_bf_nb_repos]
    shared_szz_cold_u30_rows = [r for r in u30_rows if r["repo_full_name"] in shared_szz_cold_bf_nb_repos]
    cloned_merge_rows = [r for r in rows if r["repo_full_name"] in cloned_szz_repos]

    yield_analysis = {
        "descriptive_method_warning": (
            "Multiplying pooled merge_rate * pooled szz_30d_rate across heterogeneous repositories "
            "is sensitive to repo-weight Simpson's paradox (e.g., the 38-repo crude product +14.01 "
            "overstates within-repo Mantel-Haenszel RD_MH=+6.03 pp). Treat these product tables as "
            "descriptive projections and rely on `simpson_proof_pr_level_y_escaped_30d` for causal inference."
        ),
        "calibration_reference": meta["p18_blame_pooled"],
        "full_curated_all_files": _build_yield_table("Descriptive_Full_Curated_Merge_x_Uncensored30d_SZZ_All", rows, u30_rows, cold_only=False),
        "full_curated_cold_files": _build_yield_table("Descriptive_Full_Curated_Merge_x_Uncensored30d_SZZ_Cold", rows, u30_rows, cold_only=True),
        "cloned_szz_repos_all_files": _build_yield_table(f"Descriptive_Cloned_SZZ_Repos_Only ({len(cloned_szz_repos)} repos)_All", cloned_merge_rows, u30_rows, cold_only=False),
        "same_repo_shared_szz_all_files": _build_yield_table(f"Descriptive_Shared_SZZ_Repos ({len(shared_szz_bf_nb_repos)} repos)_All_SimpsonSensitive", shared_szz_merge_rows, shared_szz_u30_rows, cold_only=False),
        "same_repo_shared_szz_cold_files": _build_yield_table(f"Descriptive_Shared_SZZ_Repos ({len(shared_szz_cold_bf_nb_repos)} repos)_Cold_SimpsonSensitive", shared_szz_cold_merge_rows, shared_szz_cold_u30_rows, cold_only=True),
    }

    # B4b. Primary Simpson-Proof PR-Level Outcome: `Y_escaped_bug_30d = 1` iff `(is_merged==1 AND szz_bugfix_30d==1)`
    # Evaluated strictly on cloned-repo PRs with `open_dt <= repo_max_dt - 30d` that are either unmerged or merged+u30.
    y_elig = [r for r in rows if int(r["y_escaped_eligible_30d"]) == 1]
    y_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in y_elig:
        y_by_repo[r["repo_full_name"]].append(r)

    strict_rate = strict_k / float(cal_n) if cal_n else 0.0
    sp_rate = sp_k / float(cal_n) if cal_n else 0.0

    y_arm_summary: Dict[str, Any] = {}
    for arm_lbl, pred in [
        ("1_Bot_First_Pooled", lambda r: r["arrival_order"] == "1_Bot_First"),
        ("1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"),
        ("1b_Bot_First_WithInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("2_Human_First", lambda r: r["arrival_order"] == "2_Human_First"),
        ("3_No_Tier1_Bot", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]:
        sub = [r for r in y_elig if pred(r)]
        s_all = summarize_arm_outcome(sub, "y_escaped_bug_30d")
        s_cold = summarize_arm_outcome(sub, "y_escaped_cold_bug_30d")
        y_arm_summary[arm_lbl] = {
            "n_eligible": len(sub),
            "y_escaped_all": {
                **s_all,
                "calibrated_strict_per_100": round(s_all["pct"] * strict_rate, 2),
                "calibrated_strict_or_prox_per_100": round(s_all["pct"] * sp_rate, 2),
            },
            "y_escaped_cold": {
                **s_cold,
                "calibrated_strict_per_100": round(s_cold["pct"] * strict_rate, 2),
                "calibrated_strict_or_prox_per_100": round(s_cold["pct"] * sp_rate, 2),
            },
        }

    y_contrast_defs = [
        ("Bot_First_vs_No_Tier1_Bot", lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_ZeroInline_vs_No_Tier1_Bot", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_ZeroInline_vs_Human_First", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "2_Human_First"),
        ("Bot_First_ZeroInline_vs_WithInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("Human_First_vs_No_Tier1_Bot", lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]
    y_mh_contrasts: Dict[str, Dict[str, Any]] = {"y_escaped_bug_30d": {}, "y_escaped_cold_bug_30d": {}}
    for ycol in ("y_escaped_bug_30d", "y_escaped_cold_bug_30d"):
        for cname, t_pred, c_pred in y_contrast_defs:
            t_rows = [r for r in y_elig if t_pred(r)]
            c_rows = [r for r in y_elig if c_pred(r)]
            y_mh_contrasts[ycol][cname] = compare_two_arms(
                f"{cname}_{ycol}", t_rows, c_rows, ycol, y_by_repo, t_pred, c_pred
            )

    y_cohort_c = [r for r in y_elig if r["arrival_order"] in ("1_Bot_First", "2_Human_First")]
    y_regressions = {
        "y_escaped_all_4arm_ref_no_tier1_bot": _run_pretreatment_logit(
            y_elig, y_elig, "y_escaped_bug_30d", "y_escaped_bug_30d", all_specs,
            include_manual_summon=True, include_open_to_human=False,
        ),
        "y_escaped_all_bf_pooled_ref_no_tier1_bot": _run_pretreatment_logit(
            y_elig, y_elig, "y_escaped_bug_30d", "y_escaped_bug_30d", bf_pooled_specs,
            include_manual_summon=True, include_open_to_human=False,
        ),
        "y_escaped_all_with_open_to_human_sensitivity": _run_pretreatment_logit(
            y_elig, y_elig, "y_escaped_bug_30d", "y_escaped_bug_30d", all_specs,
            include_manual_summon=True, include_open_to_human=True,
        ),
        "y_escaped_all_cohort_c_ref_human_first": _run_pretreatment_logit(
            y_cohort_c, y_elig, "y_escaped_bug_30d", "y_escaped_bug_30d", cohort_c_specs,
            include_manual_summon=True, include_open_to_human=False,
        ),
        "y_escaped_cold_4arm_ref_no_tier1_bot": _run_pretreatment_logit(
            y_elig, y_elig, "y_escaped_cold_bug_30d", "y_escaped_cold_bug_30d", all_specs,
            include_manual_summon=True, include_open_to_human=False,
        ),
        "y_escaped_cold_bf_pooled_ref_no_tier1_bot": _run_pretreatment_logit(
            y_elig, y_elig, "y_escaped_cold_bug_30d", "y_escaped_cold_bug_30d", bf_pooled_specs,
            include_manual_summon=True, include_open_to_human=False,
        ),
    }

    simpson_proof_y = {
        "cloned_repos_resolved": meta["cloned_aidev_repos_resolved"],
        "eligible_prs_total": len(y_elig),
        "eligibility_audit_by_arm": meta["y_escaped_eligibility_audit"],
        "arms": y_arm_summary,
        "within_repo_mh_contrasts": y_mh_contrasts,
        "pretreatment_logistic_regressions": y_regressions,
    }

    bf_nb_y_all = y_mh_contrasts["y_escaped_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]
    zi_nb_y_all = y_mh_contrasts["y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]
    bf_nb_y_cold = y_mh_contrasts["y_escaped_cold_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]
    log.info(
        "Test B summary: Same-repo BF vs NoBot (%d repos) is_merged OR_MH=%.4f (p=%.3e) | "
        "Cohort-C Logit ZeroInline is_merged OR=%.4f (p=%.3e) | "
        "Simpson-Proof Y_escaped_30d (N=%d eligible): BF vs NoBot All OR_MH=%.4f (RD=%+.2f pp, p=%.4f), "
        "ZI vs NoBot All OR_MH=%.4f (RD=%+.2f pp, p=%.4f), BF vs NoBot Cold OR_MH=%.4f (RD=%+.2f pp, p=%.4f)",
        meta["shared_bf_nobot_repos"],
        same_repo_governance["shared_bf_vs_nobot_is_merged"]["within_repo_mh"]["or_mh"] or 0.0,
        same_repo_governance["shared_bf_vs_nobot_is_merged"]["within_repo_mh"]["p_value"],
        _find_coef(merge_regressions["cohort_c_only_is_merged_ref_human_first"], "is_bot_first_zeroinline")["odds_ratio"],
        _find_coef(merge_regressions["cohort_c_only_is_merged_ref_human_first"], "is_bot_first_zeroinline")["p_value"],
        len(y_elig),
        bf_nb_y_all["or_mh"] or 0.0,
        bf_nb_y_all["rd_mh_pp"] or 0.0,
        bf_nb_y_all["p_value"],
        zi_nb_y_all["or_mh"] or 0.0,
        zi_nb_y_all["rd_mh_pp"] or 0.0,
        zi_nb_y_all["p_value"],
        bf_nb_y_cold["or_mh"] or 0.0,
        bf_nb_y_cold["rd_mh_pp"] or 0.0,
        bf_nb_y_cold["p_value"],
    )

    return {
        "same_repo_governance": same_repo_governance,
        "merge_selection_and_lifetime_audit": merge_selection_audit,
        "merge_logistic_regressions": merge_regressions,
        "szz_30d_by_arrival_arm": szz_arms,
        "szz_30d_contrasts": szz_contrasts,
        "szz_logistic_regressions": szz_regressions,
        "simpson_proof_pr_level_y_escaped_30d": simpson_proof_y,
        "net_defect_yield_per_100_submitted": yield_analysis,
    }


# ---------------------------------------------------------------------------
# Report Generator & Master Entrypoint
# ---------------------------------------------------------------------------


def _find_coef(mdl: Dict[str, Any], feat: str) -> Dict[str, Any]:
    return next((c for c in mdl["coefficients"] if c["feature"] == feat), {})


def _render_markdown_report(res: Dict[str, Any]) -> str:
    fm = yaml_frontmatter(
        title="Track 1 Causal Mechanism (ZeroInline / ZeroCommit) and Same-Repo Defect Throughput Yield Report",
        intent="Reports the evidence-first empirical refutation of benign pre-merge bot absorption and reverse causality on all 6,004 curated human-reviewed AIDev PRs, plus same-repo defect throughput yield per 100 submitted PRs.",
        doc_type="study-protocol",
        status="active",
        skills=["empirical-methodologist", "skeptic-architect"],
    )
    ta = res["test_a_zeroinline_and_commits"]
    tb = res["test_b_yield_and_reverse_causality"]
    arms = ta["arm_summary"]

    lines = [
        fm,
        "# Track 1 — Causal Mechanism Decomposition & Same-Repo Defect Throughput Yield",
        "",
        f"**Generated UTC:** `{res['generated_at_utc']}`  ",
        "**Script:** `src/pipelines/p18b_track1_causal_mechanism_and_yield.py` (Zero GitHub/LLM API keys; deterministic statistics only)",
        "",
        "---",
        "",
        "## 1. Test A — Refuting Benign Pre-Merge Bot Absorption (`ZeroInline` Decomposition)",
        "",
        f"- **Corpus:** `N = {res['dataset_summary']['total_curated_reviewed_prs']:,}` curated human-reviewed AIDev PRs (`Cohort C = {res['dataset_summary']['cohort_c_prs']:,}`; `Bot_First = {arms['1_Bot_First_Pooled']['n_prs']:,}` [`ZeroInline = {arms['1a_Bot_First_ZeroInline']['n_prs']:,}`, `WithInline = {arms['1b_Bot_First_WithInline']['n_prs']:,}`]; `Human_First = {arms['2_Human_First']['n_prs']:,}`; `No_Tier1_Bot = {arms['3_No_Tier1_Bot']['n_prs']:,}`).",
        "- **Inline Attribution Precision Fix:** Inline comments in `pr_review_comments_v2.parquet` posted by `copilot-pull-request-reviewer[bot]` record `rc.user = 'Copilot'` with `r.user = 'copilot-pull-request-reviewer[bot]'` and `rc.user_type = 'Bot'`. Both direct `rc.user` matches and parent-review `r.user` bot matches (excluding `copilot-swe-agent[bot]`) are counted.",
        "",
        "| Arm | `N` | `first_rev_cr` (`k/n`, `%` `[95% CI]`) | `any_cr` (`k/n`, `%` `[95% CI]`) | `merge_rate` (`k/n`, `%` `[95% CI]`) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for k in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "1_Bot_First_Pooled", "2_Human_First", "3_No_Tier1_Bot"):
        d = arms[k]
        f1 = d["first_rev_cr"]
        ac = d["any_cr"]
        mg = d["is_merged"]
        lines.append(
            f"| `{k}` | `{d['n_prs']:,}` | `{f1['k']}/{f1['n']}` (**{f1['pct']}%** `{f1['ci95']}`) "
            f"| `{ac['k']}/{ac['n']}` (**{ac['pct']}%** `{ac['ci95']}`) "
            f"| `{mg['k']}/{mg['n']}` (**{mg['pct']}%** `{mg['ci95']}`) |"
        )

    lines.extend([
        "",
        "### Within-Repo Mantel-Haenszel & Fisher Exact Contrasts (`first_rev_cr`, `any_cr`, `is_merged`)",
        "",
        "| Contrast | Outcome | Treat `%` | Ctrl `%` | Fisher $p$ | Within-Repo `OR_MH` `[95% CI]` (Repos, CMH $p$) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ])
    for c in ta["contrasts"]:
        mh = c["within_repo_mh"]
        mh_s = (
            f"`{mh['or_mh']}` `[{mh['ci95_low']}, {mh['ci95_high']}]` (`{mh['matched_strata']}`r, `p={mh['p_value']:.2e}`)"
            if mh["or_mh"] is not None else "N/A"
        )
        lines.append(
            f"| `{c['contrast']}` | `{c['outcome']}` | `{c['treat_pct']}%` (`{c['treat_k']}/{c['treat_n']}`) "
            f"| `{c['ctrl_pct']}%` (`{c['ctrl_k']}/{c['ctrl_n']}`) | `{c['fisher_p']:.2e}` | {mh_s} |"
        )

    lines.extend([
        "",
        "### Strictly Pre-Treatment Multivariable Logistic Regressions (`first_rev_cr`)",
        "",
        "| Model | `N` | `Bot_First_ZeroInline` `OR` `[95% CI]` ($p$) | `Bot_First_WithInline` `OR` `[95% CI]` ($p$) | `Human_First` `OR` `[95% CI]` ($p$) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for mlabel, mkey in [
        ("Cohort C (`ref=Human_First`)", "cohort_c_first_rev_cr_ref_human_first"),
        ("Cohort C No-Summon (`ref=Human_First`)", "cohort_c_first_rev_cr_no_summon_ref_human_first"),
        ("All `6,004` (`ref=No_Tier1_Bot`)", "all_6004_first_rev_cr_ref_no_tier1_bot"),
        ("All No-Summon (`ref=No_Tier1_Bot`)", "all_6004_first_rev_cr_no_summon_ref_no_tier1_bot"),
    ]:
        mdl = ta["multivariable_logistic_regressions"][mkey]
        cz = _find_coef(mdl, "is_bot_first_zeroinline")
        cw = _find_coef(mdl, "is_bot_first_withinline")
        ch = _find_coef(mdl, "is_human_first")
        ch_s = f"`{ch['odds_ratio']}` `[{ch['or_ci95_low']}, {ch['or_ci95_high']}]` (`p={ch['p_value']:.3f}`)" if ch else "ref"
        lines.append(
            f"| {mlabel} | `{mdl['n_obs']:,}` | **`{cz['odds_ratio']}`** `[{cz['or_ci95_low']}, {cz['or_ci95_high']}]` (`p={cz['p_value']:.2e}`) "
            f"| **`{cw['odds_ratio']}`** `[{cw['or_ci95_low']}, {cw['or_ci95_high']}]` (`p={cw['p_value']:.2e}`) | {ch_s} |"
        )

    cc = ta["pre_human_commit_check"]
    hyb = cc["hybrid_exact_plus_tight"]
    z2 = cc["zeroinline_x_zerocommit_2x2"]
    lines.extend([
        "",
        "### Pre-Human Bot-Fix Commit Check (`pr_timeline.parquet`) & `ZeroInline x ZeroCommit` Core",
        f"- **Schema Note:** `pr_commits.parquet` omits commit timestamps (`{res['meta']['pr_commits_schema_cols']}`), so commit sequencing uses `pr_timeline.parquet` (`exact` matched review positions where `n_tl_rev == n_pr_reviews` [`N = {cc['sensitivity_views']['exact_review_parity_subset_n']}`] and tight timestamped brackets otherwise).",
        f"- **`Zero_Commit_Between_Bot_And_Human` (`N = {hyb['Zero_Commit_Between_Bot_And_Human']['n_prs']}`):** `first_rev_cr = {hyb['Zero_Commit_Between_Bot_And_Human']['first_rev_cr']['pct']}%` (`{hyb['Zero_Commit_Between_Bot_And_Human']['first_rev_cr']['k']}/{hyb['Zero_Commit_Between_Bot_And_Human']['first_rev_cr']['n']}`); **`Has_Commit_Between_Bot_And_Human` (`N = {hyb['Has_Commit_Between_Bot_And_Human']['n_prs']}`):** `first_rev_cr = {hyb['Has_Commit_Between_Bot_And_Human']['first_rev_cr']['pct']}%` (`{hyb['Has_Commit_Between_Bot_And_Human']['first_rev_cr']['k']}/{hyb['Has_Commit_Between_Bot_And_Human']['first_rev_cr']['n']}`).",
        f"- **Purest Null-Information Core (`Bot_First_ZeroInline & Zero_Commit`, `N = {z2['ZeroInline_ZeroCommit']['n_prs']}`):** `first_rev_cr = {z2['ZeroInline_ZeroCommit']['first_rev_cr']['pct']}%` (`{z2['ZeroInline_ZeroCommit']['first_rev_cr']['k']}/{z2['ZeroInline_ZeroCommit']['first_rev_cr']['n']}`), `merge_rate = {z2['ZeroInline_ZeroCommit']['is_merged']['pct']}%`; within-repo `OR_MH` vs `Human_First` = **`{z2['pure_zero_zi_zc_vs_human_first']['within_repo_mh']['or_mh']}`** (`p = {z2['pure_zero_zi_zc_vs_human_first']['within_repo_mh']['p_value']:.4f}`), vs `No_Tier1_Bot` = **`{z2['pure_zero_zi_zc_vs_no_tier1_bot']['within_repo_mh']['or_mh']}`** (`p = {z2['pure_zero_zi_zc_vs_no_tier1_bot']['within_repo_mh']['p_value']:.4e}`).",
        "",
        "### Per-Bot Stratification (`N >= 15` in `Cohort C`)",
        "",
        "| Bot Login | `N` | `BF` (`ZI`) | `BF` `first_rev_cr` | `BF` `merge` | `HF` (`N`, `f1_cr`) | Same-Repo `NoBot` (`N`, `f1_cr`) | `OR_MH` (`BF` vs `NoBot` `f1_cr`) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for pb in ta["per_bot_stratification_n_ge_15"]:
        mh = pb["mh_bf_vs_nb_f1"]
        mh_s = f"`{mh['or_mh']}` (`p={mh['p_value']:.3f}`, `{mh['matched_strata']}`r)" if mh["or_mh"] is not None else "N/A"
        lines.append(
            f"| `{pb['bot_login']}` | `{pb['n_cohort_c']}` | `{pb['n_bot_first']}` (`{pb['n_bf_zero_inline']}`) "
            f"| `{pb['bf_first_rev_cr']['pct']}%` | `{pb['bf_is_merged']['pct']}%` "
            f"| `{pb['n_human_first']}`, `{pb['hf_first_rev_cr']['pct']}%` "
            f"| `{pb['same_repo_no_bot_n']}`, `{pb['same_repo_no_bot_first_rev_cr']['pct']}%` | {mh_s} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Test B — Same-Repo Merge Selection Audit, SZZ Parity & Simpson-Proof Yield",
        "",
        f"- **Same-Repo `153` Shared Repos (`Bot_First` vs `No_Tier1_Bot`):** `is_merged` `OR_MH = {tb['same_repo_governance']['shared_bf_vs_nobot_is_merged']['within_repo_mh']['or_mh']}` (`p = {tb['same_repo_governance']['shared_bf_vs_nobot_is_merged']['within_repo_mh']['p_value']:.3e}`); `first_rev_cr` `OR_MH = {tb['same_repo_governance']['shared_bf_vs_nobot_first_rev_cr']['within_repo_mh']['or_mh']}` (`p = {tb['same_repo_governance']['shared_bf_vs_nobot_first_rev_cr']['within_repo_mh']['p_value']:.3e}`).",
        "",
        "### Merge Selection & PR-Lifetime Survival Audit (`#10` Vulnerability 2)",
        f"- **Selection Diagnosis:** {tb['merge_selection_and_lifetime_audit']['interpretation']}",
        f"- **Cohort-C-Only (`N = 1,676`, 100% Bot-Reviewed) `is_merged` Logit (`ref=Human_First`):** `Bot_First_ZeroInline` **`OR = {_find_coef(tb['merge_logistic_regressions']['cohort_c_only_is_merged_ref_human_first'], 'is_bot_first_zeroinline')['odds_ratio']}`** (`p = {_find_coef(tb['merge_logistic_regressions']['cohort_c_only_is_merged_ref_human_first'], 'is_bot_first_zeroinline')['p_value']:.2e}`), `Bot_First_WithInline` **`OR = {_find_coef(tb['merge_logistic_regressions']['cohort_c_only_is_merged_ref_human_first'], 'is_bot_first_withinline')['odds_ratio']}`** (`p = {_find_coef(tb['merge_logistic_regressions']['cohort_c_only_is_merged_ref_human_first'], 'is_bot_first_withinline')['p_value']:.3f}`); `Bot_First`-only (`ZeroInline` vs `WithInline`, `N = 1,284`): **`OR = {_find_coef(tb['merge_logistic_regressions']['bot_first_only_is_merged_zeroinline_vs_withinline'], 'is_bot_first_zeroinline')['odds_ratio']}`** (`p = {_find_coef(tb['merge_logistic_regressions']['bot_first_only_is_merged_zeroinline_vs_withinline'], 'is_bot_first_zeroinline')['p_value']:.2e}`).",
        "",
        "| Survival Threshold | `BF vs NoBot` `OR_MH` ($p$) | `ZeroInline vs NoBot` `OR_MH` ($p$) | `Human_First vs NoBot` `OR_MH` ($p$) | `ZeroInline vs HF` `OR_MH` ($p$) | `ZeroInline vs WithInline` `OR_MH` ($p$) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for thr_k, thr_obj in tb["merge_selection_and_lifetime_audit"]["within_repo_is_merged_by_lifetime_threshold"].items():
        cells = []
        for ck in ("Bot_First_vs_No_Tier1_Bot", "Bot_First_ZeroInline_vs_No_Tier1_Bot", "Human_First_vs_No_Tier1_Bot", "Bot_First_ZeroInline_vs_Human_First", "Bot_First_ZeroInline_vs_WithInline"):
            m = thr_obj[ck]
            cells.append(f"`{m['or_mh']}` (`p={m['p_value']:.2e}`)" if m["or_mh"] is not None else "N/A")
        lines.append(f"| `{thr_k}` | " + " | ".join(cells) + " |")

    sy = tb["simpson_proof_pr_level_y_escaped_30d"]
    lines.extend([
        "",
        f"### Primary Simpson-Proof PR-Level Outcome: `Y_escaped_bug_30d` (`N = {sy['eligible_prs_total']:,}` Calendar-Eligible PRs Across `{sy['cloned_repos_resolved']}` Cloned Repos)",
        "- **Definition:** Binary PR-level indicator `Y_escaped_bug_30d = 1` iff `(is_merged == 1 AND szz_bugfix_30d == 1)` among cloned-repo PRs with `open_dt <= repo_max_dt - 30d` that are either unmerged (`Y=0`) or linked uncensored-30d merges.",
        "",
        "| Arm | Eligible `N` | `Y_escaped_all` (`k/n`, `%` `[95% CI]`) | Calibrated Strict / `+-5L` (per 100) | `Y_escaped_cold` (`k/n`, `%` `[95% CI]`) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for k in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "1_Bot_First_Pooled", "2_Human_First", "3_No_Tier1_Bot"):
        a = sy["arms"][k]
        ya = a["y_escaped_all"]
        yc = a["y_escaped_cold"]
        lines.append(
            f"| `{k}` | `{a['n_eligible']}` | `{ya['k']}/{ya['n']}` (**{ya['pct']}%** `{ya['ci95']}`) "
            f"| `{ya['calibrated_strict_per_100']}` / `{ya['calibrated_strict_or_prox_per_100']}` "
            f"| `{yc['k']}/{yc['n']}` (**{yc['pct']}%** `{yc['ci95']}`) |"
        )

    lines.extend([
        "",
        "| Contrast (`Y_escaped_30d`) | Outcome | Treat `%` | Ctrl `%` | Within-Repo `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` (Repos, CMH $p$) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ])
    for ycol in ("y_escaped_bug_30d", "y_escaped_cold_bug_30d"):
        for cname, cobj in sy["within_repo_mh_contrasts"][ycol].items():
            mh = cobj["within_repo_mh"]
            or_s = f"`{mh['or_mh']}` `[{mh['ci95_low']}, {mh['ci95_high']}]`" if mh["or_mh"] is not None else "N/A"
            rd_s = f"`{mh['rd_mh_pp']:+.2f} pp` `[{mh['rd_ci95_low_pp']:+.2f}, {mh['rd_ci95_high_pp']:+.2f}]` (`{mh['matched_strata']}`r, `p={mh['p_value']:.4f}`)" if mh["rd_mh_pp"] is not None else "N/A"
            lines.append(
                f"| `{cname}` | `{ycol}` | `{mh['treat_pct']}%` (`{mh['treat_k']}/{mh['treat_n']}`) "
                f"| `{mh['ctrl_pct']}%` (`{mh['ctrl_k']}/{mh['ctrl_n']}`) | {or_s} | {rd_s} |"
            )

    y_reg_all = sy["pretreatment_logistic_regressions"]["y_escaped_all_4arm_ref_no_tier1_bot"]
    y_reg_cold = sy["pretreatment_logistic_regressions"]["y_escaped_cold_4arm_ref_no_tier1_bot"]
    lines.extend([
        "",
        f"- **Simpson-Proof Logit `y_escaped_bug_30d` (`N = {y_reg_all['n_obs']}`, `ref=No_Tier1_Bot`):** `ZeroInline` `OR = {_find_coef(y_reg_all, 'is_bot_first_zeroinline')['odds_ratio']}` (`p = {_find_coef(y_reg_all, 'is_bot_first_zeroinline')['p_value']:.3f}`), `WithInline` `OR = {_find_coef(y_reg_all, 'is_bot_first_withinline')['odds_ratio']}` (`p = {_find_coef(y_reg_all, 'is_bot_first_withinline')['p_value']:.3f}`), `Human_First` `OR = {_find_coef(y_reg_all, 'is_human_first')['odds_ratio']}` (`p = {_find_coef(y_reg_all, 'is_human_first')['p_value']:.3f}`).",
        f"- **Simpson-Proof Logit `y_escaped_cold_bug_30d` (`N = {y_reg_cold['n_obs']}`, `ref=No_Tier1_Bot`):** `ZeroInline` `OR = {_find_coef(y_reg_cold, 'is_bot_first_zeroinline')['odds_ratio']}` (`p = {_find_coef(y_reg_cold, 'is_bot_first_zeroinline')['p_value']:.3f}`), `WithInline` `OR = {_find_coef(y_reg_cold, 'is_bot_first_withinline')['odds_ratio']}` (`p = {_find_coef(y_reg_cold, 'is_bot_first_withinline')['p_value']:.3f}`).",
        "",
        "### Bare-Git 30d SZZ by Arrival Arm (`uncensored_30d == 1` Merged PRs)",
        "",
        "| Arm | `u30 N` | 30d SZZ (`k/n`, `%` `[95% CI]`) | Cold-File `u30 N` | Cold-File 30d SZZ (`k/n`, `%` `[95% CI]`) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for k in ("1_Bot_First_Pooled", "1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "2_Human_First", "3_No_Tier1_Bot"):
        s = tb["szz_30d_by_arrival_arm"][k]
        lines.append(
            f"| `{k}` | `{s['n_u30']}` | `{s['szz_30d_k']}/{s['n_u30']}` (**{s['szz_30d_pct']}%** `{s['szz_30d_ci95']}`) "
            f"| `{s['cold_n_u30']}` | `{s['cold_szz_30d_k']}/{s['cold_n_u30']}` (**{s['cold_szz_30d_pct']}%** `{s['cold_szz_30d_ci95']}`) |"
        )

    lines.extend([
        "",
        "### Descriptive Product Projections: `merge_rate * szz_30d_rate` per 100 Submitted PRs (Simpson-Sensitive)",
        f"> **Caveat:** {tb['net_defect_yield_per_100_submitted']['descriptive_method_warning']}",
        "",
        "| Frame & Arm | Merge % | SZZ-30d % | Uncalibrated Yield / 100 `[95% CI]` | Strict `git blame` (`21.89%`) / 100 | Strict+`+-5L` (`48.50%`) / 100 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    ym = tb["net_defect_yield_per_100_submitted"]
    for fkey, flbl in [
        ("full_curated_all_files", "Descriptive Full All-Files"),
        ("full_curated_cold_files", "Descriptive Full Cold-Files"),
        ("same_repo_shared_szz_all_files", "Descriptive Shared-38r All"),
        ("same_repo_shared_szz_cold_files", "Descriptive Shared-27r Cold"),
    ]:
        fobj = ym[fkey]
        for aname in ("1a_Bot_First_ZeroInline", "1_Bot_First_Pooled", "2_Human_First", "3_No_Tier1_Bot"):
            u = fobj["arms"][aname]["uncalibrated_file_szz"]
            st = fobj["arms"][aname]["calibrated_strict_blame_pooled"]
            sp = fobj["arms"][aname]["calibrated_strict_or_prox_pooled"]
            lines.append(
                f"| {flbl} · `{aname}` | `{u['merge_pct']}%` | `{u['szz_pct']}%` | **`{u['yield_per_100']}`** `{u['ci95_log_delta']}` "
                f"| `{st['yield_per_100']}` `{st['ci95_log_delta']}` | `{sp['yield_per_100']}` `{sp['ci95_log_delta']}` |"
            )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Benjamini-Hochberg FDR Adjusted Primary Hypotheses",
        "",
        "| Hypothesis Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for item in res["bh_fdr_adjusted_tests"]:
        lines.append(
            f"| `{item['test']}` | `{item['raw_p']:.3e}` | `{item['bh_q']:.3e}` | `{item['significant_q_lt_0_05']}` |"
        )

    return "\n".join(lines) + "\n"


def run_p18b(paths: Optional[PathConfig] = None) -> Dict[str, Any]:
    paths = paths or get_paths()
    paths.ensure_dirs()
    log, ts_log = setup_verbose_logger(
        "p18b_track1_causal_mechanism_and_yield",
        paths.logs_dir,
        cumulative_filename="pr_analysis_execution.log",
    )
    log.info("Starting Pipeline 18B (Track 1 Causal Mechanism & Yield Proof) (log=%s)", ts_log)
    con = duckdb.connect()

    rows, meta = load_curated_prs_and_mechanisms(con, paths, log)
    test_a = run_test_a_zeroinline_and_commits(rows, log)
    test_b = run_test_b_yield_and_reverse_causality(rows, meta, log)

    # Export PR-level ledger CSV
    csv_cols = [
        "pr_id", "pr_number", "repo_full_name", "agent", "arrival_order", "zero_inline_arm",
        "first_bot_login", "is_merged", "lifetime_mins", "first_rev_cr", "any_cr", "rubber_stamp_only",
        "has_manual_summon", "has_linked_issue", "pr_body_chars", "open_to_bot_m",
        "open_to_human_m", "total_bot_inline_comments", "pre_human_bot_inline_comments",
        "pre_human_bot_inline_strict_rc_user", "bot_pre_human_cr", "rev_parity",
        "commits_or_fp_between_bot_human", "commits_or_fp_between_tight", "fp_between_ts_only",
        "in_shared_bf_hf_repos", "in_shared_bf_nobot_repos", "in_shared_zi_nobot_repos",
        "in_shared_3arm_repos", "szz_linked", "szz_uncensored_30d", "szz_bugfix_30d",
        "szz_reverted_30d", "pre_pr_30d_hotspot_fixes", "is_cold_file_30d",
        "szz_src_files_count", "szz_constraint_tier",
        "calendar_eligible_30d", "y_escaped_eligible_30d", "y_escaped_bug_30d", "y_escaped_cold_bug_30d",
    ]
    csv_rows: List[Dict[str, Any]] = []
    for r in rows:
        out_r = {c: r.get(c, "") for c in csv_cols}
        for k in ("open_to_bot_m", "open_to_human_m", "lifetime_mins"):
            v = out_r[k]
            if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
                out_r[k] = ""
            else:
                out_r[k] = round(float(v), 3)
        csv_rows.append(out_r)
    out_csv = paths.tables_dir / "track1_bot_first_zeroinline_and_yield_ledger.csv"
    _write_csv(out_csv, csv_cols, csv_rows)
    log.info("Wrote PR-level ledger CSV: %s (%d rows)", out_csv, len(csv_rows))

    # Helper to pull contrast by name+outcome
    def _get_contrast(cname: str, outcome: str) -> Dict[str, Any]:
        return next(c for c in test_a["contrasts"] if c["contrast"] == cname and c["outcome"] == outcome)

    regs_a = test_a["multivariable_logistic_regressions"]
    regs_b = test_b["merge_logistic_regressions"]
    sy_mh = test_b["simpson_proof_pr_level_y_escaped_30d"]["within_repo_mh_contrasts"]
    ym = test_b["net_defect_yield_per_100_submitted"]

    p_entries = [
        ("A1_ZeroInline_vs_HumanFirst_first_rev_cr_CMH", _get_contrast("Bot_First_ZeroInline_vs_Human_First", "first_rev_cr")["within_repo_mh"]["p_value"]),
        ("A2_ZeroInline_vs_NoBot_first_rev_cr_CMH", _get_contrast("Bot_First_ZeroInline_vs_No_Tier1_Bot", "first_rev_cr")["within_repo_mh"]["p_value"]),
        ("A3_WithInline_vs_HumanFirst_first_rev_cr_CMH", _get_contrast("Bot_First_WithInline_vs_Human_First", "first_rev_cr")["within_repo_mh"]["p_value"]),
        ("A4_Placebo_HumanFirst_vs_NoBot_first_rev_cr_CMH", _get_contrast("Human_First_vs_No_Tier1_Bot_Placebo", "first_rev_cr")["within_repo_mh"]["p_value"]),
        ("A5_Logit_CohortC_ZeroInline_first_rev_cr", _find_coef(regs_a["cohort_c_first_rev_cr_ref_human_first"], "is_bot_first_zeroinline")["p_value"]),
        ("A6_Logit_6004_ZeroInline_first_rev_cr", _find_coef(regs_a["all_6004_first_rev_cr_ref_no_tier1_bot"], "is_bot_first_zeroinline")["p_value"]),
        ("A7_Logit_NoSummon_6004_ZeroInline_first_rev_cr", _find_coef(regs_a["all_6004_first_rev_cr_no_summon_ref_no_tier1_bot"], "is_bot_first_zeroinline")["p_value"]),
        ("A8_ZeroInline_ZeroCommit_vs_NoBot_first_rev_cr_CMH", test_a["pre_human_commit_check"]["zeroinline_x_zerocommit_2x2"]["pure_zero_zi_zc_vs_no_tier1_bot"]["within_repo_mh"]["p_value"]),
        ("B1_SameRepo_BF_vs_NoBot_is_merged_CMH", test_b["same_repo_governance"]["shared_bf_vs_nobot_is_merged"]["within_repo_mh"]["p_value"]),
        ("B2_SameRepo_ZI_vs_NoBot_is_merged_CMH", test_b["same_repo_governance"]["shared_zi_vs_nobot_is_merged"]["within_repo_mh"]["p_value"]),
        ("B3_CohortC_Logit_ZeroInline_vs_HF_is_merged", _find_coef(regs_b["cohort_c_only_is_merged_ref_human_first"], "is_bot_first_zeroinline")["p_value"]),
        ("B4_SameRepo_ZI_vs_WI_is_merged_CMH", test_b["merge_selection_and_lifetime_audit"]["within_repo_is_merged_by_lifetime_threshold"]["surviving_ge_0m"]["Bot_First_ZeroInline_vs_WithInline"]["p_value"]),
        ("B5_SimpsonProof_Y_escaped_All_BF_vs_NoBot_CMH", sy_mh["y_escaped_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("B6_SimpsonProof_Y_escaped_All_ZI_vs_NoBot_CMH", sy_mh["y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("B7_SimpsonProof_Y_escaped_Cold_BF_vs_NoBot_CMH", sy_mh["y_escaped_cold_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("B8_Descriptive_Yield100_Full_All_BF_vs_NoBot", ym["full_curated_all_files"]["differences"]["BF_vs_NoBot"]["uncalibrated_file_szz"]["p_value"]),
    ]
    q_vals = bh_fdr([float(p) for _, p in p_entries])
    fdr_table = [
        {"test": nm, "raw_p": float(pv), "bh_q": float(qv), "significant_q_lt_0_05": bool(qv < 0.05)}
        for (nm, pv), qv in zip(p_entries, q_vals)
    ]

    result = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_contract": "Track 1 ONLY — Evidence-First Causal Mechanism (ZeroInline / ZeroCommit / Per-Bot) & Same-Repo Defect Throughput Yield Proof",
        "log_file": ts_log.name,
        "dataset_summary": {
            "total_curated_reviewed_prs": len(rows),
            "cohort_c_prs": sum(1 for r in rows if r["arrival_order"] in ("1_Bot_First", "2_Human_First")),
            "no_tier1_bot_prs": sum(1 for r in rows if r["arrival_order"] == "3_No_Tier1_Bot"),
            "szz_linked_prs": sum(1 for r in rows if int(r["szz_linked"]) == 1),
            "szz_uncensored_30d_prs": sum(1 for r in rows if int(r["szz_uncensored_30d"]) == 1),
            "szz_cold_uncensored_30d_prs": sum(1 for r in rows if int(r["is_cold_file_30d"]) == 1),
        },
        "meta": meta,
        "test_a_zeroinline_and_commits": test_a,
        "test_b_yield_and_reverse_causality": test_b,
        "bh_fdr_adjusted_tests": fdr_table,
    }

    out_json = paths.results_dir / "track1_causal_mechanism_yield_results.json"
    out_md = paths.results_dir / "TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(_render_markdown_report(result))

    log.info("Saved %s, %s, and %s", out_json.name, out_md.name, out_csv.name)
    return result


if __name__ == "__main__":
    run_p18b()
