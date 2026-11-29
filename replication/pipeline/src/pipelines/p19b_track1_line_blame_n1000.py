#!/usr/bin/env python3
r"""
Pipeline 19B (Track 1 Additive): N=1,000 Deterministic Line-Level `git blame` SZZ Audit
& Arrival-Order Precision Parity (Option 1 IEEE TSE)
========================================================================================
Strictly additive, zero-fabrication Track-1 validation pipeline grounded 100% in observable
bare-git commit histories and `p19a` census SZZ outputs (zero GitHub/LLM API keys, zero RNG):

  1. Deterministic SHA-256 Stratified Sampling (`N = 1,000` target, `250`/arm):
       - Reads `results/data_tables/track1_p19a_1171_reviewed_repos_szz_ledger.csv`.
       - Samples up to `250` uncensored-30d file-level SZZ-flagged PRs from each of the 4
         review arms (`Agent+SilentOrSelfMerge`, `Agent+HumanOnly`, `Agent+ProseBot+Human`,
         `Human_Baseline`), ordered deterministically by `SHA-256(f"{repo}:{pr_number}")`.
       - Also builds a dedicated arrival-order audit sample (`1_Bot_First`, `2_Human_First`,
         `3_No_Tier1_Bot`, plus `1a_Bot_First_ZeroInline` / `1b_Bot_First_WithInline`) up to
         `250` per arm (all available `2_Human_First` and `1_Bot_First` hits if `< 250`).
  2. Strictly Bounded & Read-Only-Safe `git blame --first-parent --since=<merged_dt - 14d>`:
       - Resolves `scratch/git_clones/` read-only via ephemeral local `-s` (`alternates`)
         overlays inside `scratch/git_clones_track1_expansion/_ro_blame_overlays/` so ZERO
         lazy-fetched packfiles or bytes are ever written inside `scratch/git_clones/`.
       - Always bounds `git blame` with `--first-parent --since=<merged_dt - 14d>` and 15s
         per-call timeout (zero unbounded partial-clone history walks).
  3. Line-Level Verdicts, Parity Tests, TOST Equivalence & Difference Power:
       - Classifies every verifiable PR as `STRICT_LINE_BLAME_HIT`, `PROXIMITY_HUNK_HIT` (`±5L`),
         or `FILE_ONLY_FALSE_POSITIVE`.
       - Computes Wilson 95% CIs, arm precision parity Fisher/chi2 p-values, exact Fisher
         difference power & 80%-MDE, TOST equivalence p-values & power (`±10 pp` / `±15 pp`),
         and calibrated strict / `±5L` line-level 30d SZZ rates with deterministic delta CIs.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy import stats

PR_ANALYSIS_ROOT = Path(__file__).resolve().parents[2]
if str(PR_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(PR_ANALYSIS_ROOT))

from config.paths import PathConfig, get_paths  # noqa: E402
from src.pipelines.p00b_build_szz_constraints import (  # noqa: E402
    TEST_PATH_RE,
    _anonymous_git_env,
    parse_iso_ts,
)
from src.pipelines.p18_track1_tse_hardening import (  # noqa: E402
    _parse_u0_added_ranges,
    _parse_u0_old_hunks,
)
from src.pipelines.p18c_track1_rii_and_corpus_ablation import (  # noqa: E402
    _asymptotic_mde_80,
)
from src.utils.logging_utils import setup_verbose_logger  # noqa: E402
from src.utils.stats_utils import (  # noqa: E402
    bh_fdr,
    fisher_exact_2x2,
    two_prop_z_test,
    wilson_ci,
    yaml_frontmatter,
)

_Z_95 = 1.6448536269514722
_Z_975 = 1.959963984540054


# ---------------------------------------------------------------------------
# IO, Deterministic Ordering & Validation Helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_pr_key(repo_full_name: str, pr_number: int) -> str:
    return hashlib.sha256(f"{repo_full_name}:{pr_number}".encode("utf-8")).hexdigest()


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _assert_no_nan_inf(obj: Any, trail: str = "root") -> None:
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise ValueError(f"Non-finite float detected at {trail}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nan_inf(v, f"{trail}.{k}")
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            _assert_no_nan_inf(v, f"{trail}[{idx}]")


# ---------------------------------------------------------------------------
# Read-Only-Safe Bare Clone Overlay Management for `git blame`
# ---------------------------------------------------------------------------


def _prepare_safe_git_dirs(
    needed_repos: Set[str],
    ro_clones_dir: Path,
    expansion_clones_dir: Path,
    overlay_root: Path,
    log: Any,
) -> Dict[str, Path]:
    """
    Resolve bare-git paths safely without ever writing inside `ro_clones_dir`.
    For clones living in `ro_clones_dir`, build ephemeral `-s` (`alternates`) bare
    overlays in `overlay_root` so lazy-fetched blame blobs go strictly into `overlay_root`.
    """
    if overlay_root.exists():
        shutil.rmtree(overlay_root, ignore_errors=True)
    overlay_root.mkdir(parents=True, exist_ok=True)

    env = _anonymous_git_env()
    resolved: Dict[str, Path] = {}
    ro_overlays_built = 0
    exp_direct = 0

    def _build_one(rname: str) -> Tuple[str, Optional[Path], str]:
        slug = f"{rname.replace('/', '__')}.git"
        exp_dir = expansion_clones_dir / slug
        if (exp_dir / "HEAD").exists():
            return rname, exp_dir, "expansion"
        ro_dir = ro_clones_dir / slug
        if not (ro_dir / "HEAD").exists():
            return rname, None, "missing"

        ov_dir = overlay_root / slug
        p_cl = subprocess.run(
            ["git", "clone", "--bare", "-s", "--quiet", str(ro_dir), str(ov_dir)],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
            check=False,
        )
        if p_cl.returncode != 0 or not (ov_dir / "HEAD").exists():
            shutil.rmtree(ov_dir, ignore_errors=True)
            return rname, None, "overlay_failed"

        p_url = subprocess.run(
            ["git", "-C", str(ro_dir), "config", "--get", "remote.origin.url"],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        remote_url = p_url.stdout.strip() or f"https://github.com/{rname}.git"
        for cfg_cmd in (
            ["git", "-C", str(ov_dir), "remote", "set-url", "origin", remote_url],
            ["git", "-C", str(ov_dir), "config", "remote.origin.promisor", "true"],
            ["git", "-C", str(ov_dir), "config", "remote.origin.partialclonefilter", "blob:none"],
            ["git", "-C", str(ov_dir), "config", "credential.helper", ""],
        ):
            subprocess.run(cfg_cmd, capture_output=True, text=True, timeout=10, env=env, check=False)
        return rname, ov_dir, "ro_overlay"

    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(_build_one, rn) for rn in sorted(needed_repos)]):
            rn, gdir, kind = fut.result()
            if gdir is not None:
                resolved[rn] = gdir
            if kind == "expansion":
                exp_direct += 1
            elif kind == "ro_overlay":
                ro_overlays_built += 1

    log.info(
        "Prepared read-only-safe blame git dirs: total=%d/%d (expansion_direct=%d, ro_shared_overlays=%d)",
        len(resolved),
        len(needed_repos),
        exp_direct,
        ro_overlays_built,
    )
    return resolved


# ---------------------------------------------------------------------------
# Bounded Line-Level `git blame` Classifier
# ---------------------------------------------------------------------------


def _run_git_pg_safe(
    cmd: Sequence[str],
    timeout_s: int,
    env: Dict[str, str],
) -> Tuple[int, str, str]:
    """Run git command in its own process group and SIGKILL group on timeout (zero pipe deadlock)."""
    proc = subprocess.Popen(
        list(cmd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
        env=env,
    )
    try:
        out, err = proc.communicate(timeout=timeout_s)
        return int(proc.returncode or 0), out or "", err or ""
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            out, err = proc.communicate(timeout=5)
        except Exception:
            out, err = "", ""
        return -9, out or "", err or ""


def _audit_single_pr_blame_safe(
    row: Dict[str, Any],
    git_dir_map: Dict[str, Path],
) -> Dict[str, Any]:
    """
    Execute bounded `git blame --first-parent --since=<merged_dt - 14d> -p -L`
    verification on one SZZ-flagged PR.
    """
    repo = row["repo_full_name"]
    pnum = int(row["pr_number"])
    merge_sha = row["merge_commit_sha"]
    fshas = [
        s.strip()
        for s in (row.get("fixing_commit_shas") or "").replace(",", ";").split(";")
        if len(s.strip()) >= 7
    ][:3]
    gdir = git_dir_map.get(repo)
    env = _anonymous_git_env()

    out = {
        "pr_url": row["pr_url"],
        "repo_full_name": repo,
        "pr_number": pnum,
        "review_arm": row["review_arm"],
        "in_curated_6004": int(row["in_curated_6004"]),
        "arrival_order": row["arrival_order"],
        "zero_inline_arm": row["zero_inline_arm"],
        "in_n1000_review_arm_sample": int(row.get("in_n1000_review_arm_sample", 0)),
        "in_arrival_order_sample": int(row.get("in_arrival_order_sample", 0)),
        "sha256_sample_rank_key": row["sha256_sample_rank_key"],
        "merge_commit_sha": merge_sha,
        "merged_at": row["merged_at"],
        "fixing_shas_checked": ";".join(fshas),
        "pr_branch_commits_count": 1,
        "shared_src_files_checked": 0,
        "blame_lines_checked": 0,
        "blame_verdict": "UNVERIFIABLE_GIT_ERROR",
        "matched_file": "",
        "matched_fix_sha": "",
        "matched_blamed_sha": "",
    }
    if gdir is None or not (gdir / "HEAD").exists() or not merge_sha or not fshas:
        return out

    try:
        pr_shas: Set[str] = {merge_sha}
        _, par_out, _ = _run_git_pg_safe(
            ["git", "--git-dir", str(gdir), "rev-list", "--parents", "-n", "1", merge_sha],
            15,
            env,
        )
        parents = par_out.strip().split()
        if len(parents) >= 3:
            _, br_out, _ = _run_git_pg_safe(
                ["git", "--git-dir", str(gdir), "rev-list", "-n", "200", f"{parents[1]}..{parents[2]}"],
                20,
                env,
            )
            for ln in br_out.splitlines():
                s = ln.strip()
                if len(s) == 40:
                    pr_shas.add(s)
        out["pr_branch_commits_count"] = len(pr_shas)

        rc_md, md_out, _ = _run_git_pg_safe(
            ["git", "--git-dir", str(gdir), "show", "--first-parent", "-U0", "--format=", merge_sha],
            20,
            env,
        )
        if rc_md != 0:
            return out

        pr_added = {
            f: rngs
            for f, rngs in _parse_u0_added_ranges(md_out).items()
            if not TEST_PATH_RE.search(f)
        }
        if not pr_added:
            out["blame_verdict"] = "PR_DELETION_OR_NONSRC_ONLY"
            return out

        merged_dt = parse_iso_ts(str(row.get("merged_at") or ""))
        if merged_dt is None:
            _, dt_out, _ = _run_git_pg_safe(
                ["git", "--git-dir", str(gdir), "show", "-s", "--format=%aI", merge_sha],
                10,
                env,
            )
            merged_dt = parse_iso_ts(dt_out.strip())
        if merged_dt is None:
            return out

        # Mandatory bounded `--since=<merged_dt - 14d>` (never unbounded on blobless clones)
        since_dt = merged_dt - datetime.timedelta(days=14)
        since_flag = f"--since={since_dt.strftime('%Y-%m-%d')}"

        proximity_hit: Optional[Tuple[str, str]] = None
        shared_files_cnt = 0
        blame_lines_total = 0

        for fsha in fshas:
            rc_fd, fd_out, _ = _run_git_pg_safe(
                ["git", "--git-dir", str(gdir), "show", "--first-parent", "-U0", "--format=", fsha],
                20,
                env,
            )
            if rc_fd != 0:
                continue
            fix_hunks = _parse_u0_old_hunks(fd_out)
            shared_files = [f for f in fix_hunks if f in pr_added][:4]
            shared_files_cnt += len(shared_files)

            for sf in shared_files:
                pr_rngs = pr_added[sf]
                for start, end, del_cnt in fix_hunks[sf][:3]:
                    if proximity_hit is None:
                        for p_lo, p_hi in pr_rngs:
                            if start <= p_hi + 5 and end >= p_lo - 5:
                                proximity_hit = (sf, fsha)
                                break
                    b_lo = max(1, start)
                    b_hi = min(b_lo + 15, end if del_cnt > 0 else start + 1)
                    blame_lines_total += max(1, b_hi - b_lo + 1)
                    rc_bl, bl_out, _ = _run_git_pg_safe(
                        [
                            "git",
                            "--git-dir",
                            str(gdir),
                            "blame",
                            "--first-parent",
                            since_flag,
                            "-p",
                            "-L",
                            f"{b_lo},{b_hi}",
                            f"{fsha}^1",
                            "--",
                            sf,
                        ],
                        15,
                        env,
                    )
                    if rc_bl != 0:
                        continue
                    for bl_ln in bl_out.splitlines():
                        if len(bl_ln) >= 40 and bl_ln[40:41] == " ":
                            bsha = bl_ln[:40]
                            if bsha in pr_shas:
                                out["shared_src_files_checked"] = shared_files_cnt
                                out["blame_lines_checked"] = blame_lines_total
                                out["blame_verdict"] = "STRICT_LINE_BLAME_HIT"
                                out["matched_file"] = sf
                                out["matched_fix_sha"] = fsha
                                out["matched_blamed_sha"] = bsha
                                return out

        out["shared_src_files_checked"] = shared_files_cnt
        out["blame_lines_checked"] = blame_lines_total
        if proximity_hit is not None:
            out["blame_verdict"] = "PROXIMITY_HUNK_HIT"
            out["matched_file"] = proximity_hit[0]
            out["matched_fix_sha"] = proximity_hit[1]
        else:
            out["blame_verdict"] = "FILE_ONLY_FALSE_POSITIVE"
        return out
    except Exception:
        return out


# ---------------------------------------------------------------------------
# Precision Summaries, Calibrated SZZ Rates, Parity & Power / TOST Equivalence
# ---------------------------------------------------------------------------


def _summarize_arm_blame(
    arm_name: str,
    sampled_rows: List[Dict[str, Any]],
    file_k: int,
    file_n: int,
) -> Dict[str, Any]:
    ver = [
        r
        for r in sampled_rows
        if r["blame_verdict"] not in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY")
    ]
    n_ver = len(ver)
    strict = sum(1 for r in ver if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
    prox = sum(1 for r in ver if r["blame_verdict"] == "PROXIMITY_HUNK_HIT")
    sp = strict + prox
    fp = sum(1 for r in ver if r["blame_verdict"] == "FILE_ONLY_FALSE_POSITIVE")
    unver_err = sum(1 for r in sampled_rows if r["blame_verdict"] == "UNVERIFIABLE_GIT_ERROR")
    del_only = sum(1 for r in sampled_rows if r["blame_verdict"] == "PR_DELETION_OR_NONSRC_ONLY")

    s_lo, s_hi = wilson_ci(strict, n_ver)
    sp_lo, sp_hi = wilson_ci(sp, n_ver)

    p_file = (file_k / float(file_n)) if file_n > 0 else 0.0
    v_file = (p_file * (1.0 - p_file)) / float(file_n) if file_n > 0 else 0.0
    f_lo, f_hi = wilson_ci(file_k, file_n)

    p_strict = (strict / float(n_ver)) if n_ver > 0 else 0.0
    v_strict = (p_strict * (1.0 - p_strict)) / float(n_ver) if n_ver > 0 else 0.0
    p_sp = (sp / float(n_ver)) if n_ver > 0 else 0.0
    v_sp = (p_sp * (1.0 - p_sp)) / float(n_ver) if n_ver > 0 else 0.0

    # Deterministic delta-method 95% CIs for implied calibrated 30d SZZ rates
    cal_strict = 100.0 * p_file * p_strict
    se_cal_strict = 100.0 * math.sqrt(max(0.0, (p_strict ** 2) * v_file + (p_file ** 2) * v_strict))
    cal_sp = 100.0 * p_file * p_sp
    se_cal_sp = 100.0 * math.sqrt(max(0.0, (p_sp ** 2) * v_file + (p_file ** 2) * v_sp))

    return {
        "arm": arm_name,
        "sampled_n": len(sampled_rows),
        "verifiable_n": n_ver,
        "unverifiable_git_error_n": unver_err,
        "pr_deletion_or_nonsrc_n": del_only,
        "strict_line_blame_hits": strict,
        "proximity_hunk_hits": prox,
        "strict_or_proximity_hits": sp,
        "file_only_false_positives": fp,
        "strict_line_precision_pct": round(100.0 * p_strict, 2),
        "strict_line_precision_ci95": [round(100.0 * s_lo, 2), round(100.0 * s_hi, 2)],
        "strict_or_proximity_precision_pct": round(100.0 * p_sp, 2),
        "strict_or_proximity_ci95": [round(100.0 * sp_lo, 2), round(100.0 * sp_hi, 2)],
        "file_level_szz_30d_k": file_k,
        "file_level_szz_30d_n": file_n,
        "file_level_szz_30d_pct": round(100.0 * p_file, 2),
        "file_level_szz_30d_ci95": [round(100.0 * f_lo, 2), round(100.0 * f_hi, 2)],
        "implied_strict_line_szz_30d_pct": round(cal_strict, 2),
        "implied_strict_line_szz_30d_ci95": [
            round(max(0.0, cal_strict - _Z_975 * se_cal_strict), 2),
            round(min(100.0, cal_strict + _Z_975 * se_cal_strict), 2),
        ],
        "implied_strict_or_prox_szz_30d_pct": round(cal_sp, 2),
        "implied_strict_or_prox_szz_30d_ci95": [
            round(max(0.0, cal_sp - _Z_975 * se_cal_sp), 2),
            round(min(100.0, cal_sp + _Z_975 * se_cal_sp), 2),
        ],
    }


def _build_fisher_reject_matrix(n1: int, n2: int, alpha: float = 0.05) -> np.ndarray:
    """
    Exact vectorized hypergeometric rejection indicator matrix `R[k1, k2]` matching
    `scipy.stats.fisher_exact(..., alternative='two-sided') < alpha` for fixed `(n1, n2)`.
    """
    n_tot = n1 + n2
    reject = np.zeros((n1 + 1, n2 + 1), dtype=np.float64)
    for m in range(n_tot + 1):
        lo = max(0, m - n2)
        hi = min(n1, m)
        ks = np.arange(lo, hi + 1)
        probs = stats.hypergeom.pmf(ks, n_tot, n1, m)
        pvals = np.array([probs[probs <= p * (1.0 + 1e-7)].sum() for p in probs])
        for idx, k1 in enumerate(ks):
            if pvals[idx] < alpha:
                reject[int(k1), m - int(k1)] = 1.0
    return reject


def _fast_exact_fisher_power(reject_mat: np.ndarray, p1: float, n1: int, p2: float, n2: int) -> float:
    pmf1 = stats.binom.pmf(np.arange(n1 + 1), n1, min(1.0, max(0.0, p1)))
    pmf2 = stats.binom.pmf(np.arange(n2 + 1), n2, min(1.0, max(0.0, p2)))
    return min(1.0, float(pmf1 @ reject_mat @ pmf2))


def _fast_exact_fisher_mde_80(
    reject_mat: np.ndarray,
    p1: float,
    n1: int,
    n2: int,
    direction: str,
) -> Optional[float]:
    if n1 <= 0 or n2 <= 0:
        return None
    target = 0.80
    if direction == "down":
        if p1 <= 0.0 or _fast_exact_fisher_power(reject_mat, p1, n1, 0.0, n2) < target:
            return None
        lo, hi = 0.0, p1
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if _fast_exact_fisher_power(reject_mat, p1, n1, mid, n2) >= target:
                lo = mid
            else:
                hi = mid
        return round((lo - p1) * 100.0, 2)
    if p1 >= 1.0 or _fast_exact_fisher_power(reject_mat, p1, n1, 1.0, n2) < target:
        return None
    lo, hi = p1, 1.0
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        if _fast_exact_fisher_power(reject_mat, p1, n1, mid, n2) >= target:
            hi = mid
        else:
            lo = mid
    return round((hi - p1) * 100.0, 2)


def _parity_and_power_test(
    label: str,
    k1: int,
    n1: int,
    k2: int,
    n2: int,
) -> Dict[str, Any]:
    """
    Compute two-sided Fisher exact p, Z-test, achieved difference power (Z & exact Fisher),
    80%-power MDE, and deterministic TOST equivalence test + equivalence power at +-10 pp / +-15 pp.
    """
    if n1 <= 0 or n2 <= 0:
        return {
            "contrast": label,
            "n1": n1,
            "k1": k1,
            "p1_pct": 0.0,
            "n2": n2,
            "k2": k2,
            "p2_pct": 0.0,
            "diff_pp_2_minus_1": 0.0,
            "fisher_p": 1.0,
            "z_p_value": 1.0,
            "achieved_diff_z_power_pct": 0.0,
            "achieved_diff_exact_fisher_power_pct": 0.0,
            "mde_80_exact_fisher_down_pp": None,
            "mde_80_exact_fisher_up_pp": None,
            "tost_margin_10pp_p": 1.0,
            "tost_margin_10pp_equiv_power_pct": 0.0,
            "tost_margin_15pp_p": 1.0,
            "tost_margin_15pp_equiv_power_pct": 0.0,
        }

    p1 = k1 / float(n1)
    p2 = k2 / float(n2)
    zt = two_prop_z_test(k1, n1, k2, n2)
    fp = fisher_exact_2x2(k1, n1, k2, n2)
    reject_mat = _build_fisher_reject_matrix(n1, n2, alpha=0.05)
    exact_pwr = round(100.0 * _fast_exact_fisher_power(reject_mat, p1, n1, p2, n2), 2)
    _, asym_dn, asym_up = _asymptotic_mde_80(p1, n1, n2)
    fish_dn = _fast_exact_fisher_mde_80(reject_mat, p1, n1, n2, "down")
    fish_up = _fast_exact_fisher_mde_80(reject_mat, p1, n1, n2, "up")

    se_unpooled = math.sqrt(max(1e-12, (p1 * (1.0 - p1)) / n1 + (p2 * (1.0 - p2)) / n2))
    p_pool = (k1 + k2) / float(n1 + n2)
    se_null_eq = math.sqrt(max(1e-12, p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2)))
    diff = p2 - p1

    def _tost(delta: float) -> Tuple[float, float]:
        z_lo = (diff + delta) / se_unpooled
        z_hi = (delta - diff) / se_unpooled
        p_tost = max(1.0 - _norm_cdf(z_lo), 1.0 - _norm_cdf(z_hi))
        # Exact TOST equivalence power under delta_true = 0 (at alpha = 0.05)
        crit = (delta / se_null_eq) - _Z_95
        eq_pwr = max(0.0, 2.0 * _norm_cdf(crit) - 1.0)
        return float(p_tost), round(100.0 * eq_pwr, 2)

    tost10_p, tost10_pwr = _tost(0.10)
    tost15_p, tost15_pwr = _tost(0.15)

    return {
        "contrast": label,
        "k1": k1,
        "n1": n1,
        "p1_pct": round(100.0 * p1, 2),
        "k2": k2,
        "n2": n2,
        "p2_pct": round(100.0 * p2, 2),
        "diff_pp_2_minus_1": zt["diff_pp"],
        "fisher_p": fp,
        "z_stat": zt["z_stat"],
        "z_p_value": zt["p_value"],
        "achieved_diff_z_power_pct": zt["achieved_power_pct"],
        "achieved_diff_exact_fisher_power_pct": exact_pwr,
        "mde_80_asymptotic_down_pp": asym_dn,
        "mde_80_asymptotic_up_pp": asym_up,
        "mde_80_exact_fisher_down_pp": fish_dn,
        "mde_80_exact_fisher_up_pp": fish_up,
        "tost_margin_10pp_p": tost10_p,
        "tost_margin_10pp_equivalent_p_lt_0_05": bool(tost10_p < 0.05),
        "tost_margin_10pp_equiv_power_pct": tost10_pwr,
        "tost_margin_15pp_p": tost15_p,
        "tost_margin_15pp_equivalent_p_lt_0_05": bool(tost15_p < 0.05),
        "tost_margin_15pp_equiv_power_pct": tost15_pwr,
    }


def _omnibus_chi2_test(arm_summaries: List[Dict[str, Any]], hit_key: str) -> Dict[str, Any]:
    """Run Rx2 Pearson chi-square homogeneity test across verifiable arm counts."""
    valid = [a for a in arm_summaries if a["verifiable_n"] > 0]
    if len(valid) < 2:
        return {"df": 0, "chi2": 0.0, "p_value": 1.0}
    table = [[a[hit_key], a["verifiable_n"] - a[hit_key]] for a in valid]
    if any(sum(col) == 0 for col in zip(*table)):
        return {"df": len(valid) - 1, "chi2": 0.0, "p_value": 1.0}
    chi2, pval, dof, _ = stats.chi2_contingency(table)
    return {
        "df": int(dof),
        "chi2": round(float(chi2), 4),
        "p_value": float(pval),
    }


# ---------------------------------------------------------------------------
# Report Generator & Master Entrypoint
# ---------------------------------------------------------------------------


def _render_report(res: Dict[str, Any]) -> str:
    fm = yaml_frontmatter(
        title="Track 1 Pipeline 19B N=1,000 Line-Level git blame SZZ Validation & Precision Parity Report",
        intent="Reports the deterministic SHA-256 stratified N=1,000 (250/arm) line-level git blame SZZ precision audit and dedicated arrival-order audit across the 1,171-repo census, with Wilson 95% CIs, Fisher/chi2 parity, TOST equivalence power, and calibrated 30d SZZ rates.",
        doc_type="study-protocol",
        status="active",
        skills=["empirical-methodologist", "skeptic-architect"],
    )
    ra = res["review_arm_n1000_audit"]
    ao = res["arrival_order_audit"]

    lines = [
        fm,
        "# Track 1 — `N = 1,000` Line-Level `git blame` SZZ Validation & Parity Report (`p19b`)",
        "",
        f"**Generated UTC:** `{res['generated_at_utc']}`  ",
        "**Script:** `src/pipelines/p19b_track1_line_blame_n1000.py` (Zero Fabrication · Zero RNG · Bounded `--first-parent --since=<merged_dt - 14d>` · Zero Writes to `scratch/git_clones/`)",
        "",
        "---",
        "",
        "## 1. Review-Arm Line-Level `git blame` Audit (`N = {:,}` Sampled, `{:,}` Verifiable)".format(
            ra["total_sampled"], ra["total_verifiable"]
        ),
        f"- **Pooled File-to-Line Precision:** Strict `git blame` = **`{ra['pooled_strict_precision_pct']}%`** `{ra['pooled_strict_ci95']}` | Strict + Proximity (`±5L`) = **`{ra['pooled_strict_or_prox_precision_pct']}%`** `{ra['pooled_strict_or_prox_ci95']}`.",
        f"- **4-Arm Omnibus $\\chi^2$ Homogeneity:** Strict $\\chi^2 = {ra['omnibus_chi2_strict']['chi2']}$ ($p = {ra['omnibus_chi2_strict']['p_value']:.4f}$); Strict+`±5L` $\\chi^2 = {ra['omnibus_chi2_strict_or_prox']['chi2']}$ ($p = {ra['omnibus_chi2_strict_or_prox']['p_value']:.4f}$).",
        "",
        "| Review Arm | Sampled (`Verifiable`) | Strict `git blame` (`k/n`, `%` `[95% CI]`) | Strict+`±5L` (`k/n`, `%` `[95% CI]`) | File 30d SZZ | Calibrated Strict 30d SZZ `[95% CI]` | Calibrated `±5L` 30d SZZ `[95% CI]` |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for arm in ("Agent+SilentOrSelfMerge", "Agent+HumanOnly", "Agent+ProseBot+Human", "Human_Baseline"):
        a = ra["by_arm"][arm]
        lines.append(
            f"| `{arm}` | `{a['sampled_n']}` (`{a['verifiable_n']}`) "
            f"| `{a['strict_line_blame_hits']}/{a['verifiable_n']}` (**{a['strict_line_precision_pct']}%** `{a['strict_line_precision_ci95']}`) "
            f"| `{a['strict_or_proximity_hits']}/{a['verifiable_n']}` (**{a['strict_or_proximity_precision_pct']}%** `{a['strict_or_proximity_ci95']}`) "
            f"| `{a['file_level_szz_30d_pct']}%` "
            f"| **`{a['implied_strict_line_szz_30d_pct']}%`** `{a['implied_strict_line_szz_30d_ci95']}` "
            f"| **`{a['implied_strict_or_prox_szz_30d_pct']}%`** `{a['implied_strict_or_prox_szz_30d_ci95']}` |"
        )

    lines.extend([
        "",
        "### Review-Arm Precision Parity, Achieved Power & TOST Equivalence Tests",
        "",
        "| Contrast | Metric | Diff (`pp`) | Fisher $p$ | Exact Diff Power (80% MDE) | TOST `±10pp` $p$ (Equiv Power) | TOST `±15pp` $p$ (Equiv Power) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for pt in ra["parity_tests"]:
        lines.append(
            f"| `{pt['contrast']}` | `{pt['metric']}` | `{pt['diff_pp_2_minus_1']:+.2f}` | `{pt['fisher_p']:.4f}` "
            f"| `{pt['achieved_diff_exact_fisher_power_pct']}%` (`{pt['mde_80_exact_fisher_down_pp']}/{pt['mde_80_exact_fisher_up_pp']} pp`) "
            f"| `{pt['tost_margin_10pp_p']:.4f}` (`{pt['tost_margin_10pp_equiv_power_pct']}%`) "
            f"| `{pt['tost_margin_15pp_p']:.4f}` (`{pt['tost_margin_15pp_equiv_power_pct']}%`) |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Dedicated Arrival-Order Line-Level `git blame` Breakdown (`N = {:,}` Sampled, `{:,}` Verifiable)".format(
            ao["total_sampled"], ao["total_verifiable"]
        ),
        "",
        "| Arrival / ZeroInline Arm | Sampled (`Verifiable`) | Strict `git blame` (`k/n`, `%` `[95% CI]`) | Strict+`±5L` (`k/n`, `%` `[95% CI]`) | File 30d SZZ | Calibrated Strict 30d SZZ | Calibrated `±5L` 30d SZZ |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for arm in ("1_Bot_First", "1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "2_Human_First", "3_No_Tier1_Bot"):
        a = ao["by_arm"][arm]
        lines.append(
            f"| `{arm}` | `{a['sampled_n']}` (`{a['verifiable_n']}`) "
            f"| `{a['strict_line_blame_hits']}/{a['verifiable_n']}` (**{a['strict_line_precision_pct']}%** `{a['strict_line_precision_ci95']}`) "
            f"| `{a['strict_or_proximity_hits']}/{a['verifiable_n']}` (**{a['strict_or_proximity_precision_pct']}%** `{a['strict_or_proximity_ci95']}`) "
            f"| `{a['file_level_szz_30d_pct']}%` "
            f"| **`{a['implied_strict_line_szz_30d_pct']}%`** `{a['implied_strict_line_szz_30d_ci95']}` "
            f"| **`{a['implied_strict_or_prox_szz_30d_pct']}%`** `{a['implied_strict_or_prox_szz_30d_ci95']}` |"
        )

    lines.extend([
        "",
        "| Arrival Contrast | Metric | Diff (`pp`) | Fisher $p$ | Exact Diff Power | TOST `±10pp` $p$ (`±15pp` $p$) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for pt in ao["parity_tests"]:
        lines.append(
            f"| `{pt['contrast']}` | `{pt['metric']}` | `{pt['diff_pp_2_minus_1']:+.2f}` | `{pt['fisher_p']:.4f}` "
            f"| `{pt['achieved_diff_exact_fisher_power_pct']}%` "
            f"| `{pt['tost_margin_10pp_p']:.4f}` (`{pt['tost_margin_15pp_p']:.4f}`) |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Benjamini-Hochberg FDR Adjusted Parity Tests",
        "",
        "| Parity Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for item in res["bh_fdr_adjusted_parity_tests"]:
        lines.append(f"| `{item['test']}` | `{item['raw_p']:.4f}` | `{item['bh_q']:.4f}` | `{item['significant_q_lt_0_05']}` |")

    return "\n".join(lines) + "\n"


def run_p19b(paths: Optional[PathConfig] = None, sample_per_arm: int = 250) -> Dict[str, Any]:
    paths = paths or get_paths()
    paths.ensure_dirs()
    log, ts_log = setup_verbose_logger(
        "p19b_track1_line_blame_n1000",
        paths.logs_dir,
        cumulative_filename="pr_analysis_execution.log",
    )
    log.info("Starting Pipeline 19B (Track 1 N=1,000 Line-Level git blame Validation) (log=%s)", ts_log)

    p19a_csv = paths.tables_dir / "track1_p19a_1171_reviewed_repos_szz_ledger.csv"
    if not p19a_csv.exists():
        raise FileNotFoundError(f"Required Pipeline 19A ledger missing: {p19a_csv}")
    log.info("Input ledger verified: %s | bytes=%d | sha256=%s", p19a_csv.name, p19a_csv.stat().st_size, _sha256_file(p19a_csv)[:16])

    ro_clones_dir = paths.clones_dir
    expansion_clones_dir = paths.scratch_dir / "git_clones_track1_expansion"
    overlay_root = expansion_clones_dir / "_ro_blame_overlays"

    with open(p19a_csv, "r", encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    def _has_clone(rname: str) -> bool:
        slug = f"{rname.replace('/', '__')}.git"
        return (ro_clones_dir / slug / "HEAD").exists() or (expansion_clones_dir / slug / "HEAD").exists()

    # Compute full-census file-level 30d SZZ rates across all uncensored_30d == 1 rows
    review_arms = ("Agent+SilentOrSelfMerge", "Agent+HumanOnly", "Agent+ProseBot+Human", "Human_Baseline")
    arrival_arms = ("1_Bot_First", "2_Human_First", "3_No_Tier1_Bot")

    u30_rows = [r for r in all_rows if r["uncensored_30d"] == "1"]
    rev_file_rates: Dict[str, Tuple[int, int]] = {}
    rev_pos_pool: Dict[str, List[Dict[str, Any]]] = {}
    for arm in review_arms:
        arm_u30 = [r for r in u30_rows if r["review_arm"] == arm]
        rev_file_rates[arm] = (sum(int(r["szz_bugfix_30d"]) for r in arm_u30), len(arm_u30))
        pos = [
            r for r in arm_u30
            if r["szz_bugfix_30d"] == "1"
            and len((r.get("fixing_commit_shas") or "").strip()) >= 7
            and bool(r.get("merge_commit_sha"))
            and _has_clone(r["repo_full_name"])
        ]
        for r in pos:
            r["sha256_sample_rank_key"] = _sha256_pr_key(r["repo_full_name"], int(r["pr_number"]))
        pos.sort(key=lambda r: (r["sha256_sample_rank_key"], r["repo_full_name"], int(r["pr_number"])))
        rev_pos_pool[arm] = pos

    arr_u30 = [r for r in u30_rows if r["in_curated_6004"] == "1"]
    arr_file_rates: Dict[str, Tuple[int, int]] = {}
    arr_pos_pool: Dict[str, List[Dict[str, Any]]] = {}
    for arm in arrival_arms:
        arm_u30 = [r for r in arr_u30 if r["arrival_order"] == arm]
        arr_file_rates[arm] = (sum(int(r["szz_bugfix_30d"]) for r in arm_u30), len(arm_u30))
        pos = [
            r for r in arm_u30
            if r["szz_bugfix_30d"] == "1"
            and len((r.get("fixing_commit_shas") or "").strip()) >= 7
            and bool(r.get("merge_commit_sha"))
            and _has_clone(r["repo_full_name"])
        ]
        for r in pos:
            r["sha256_sample_rank_key"] = _sha256_pr_key(r["repo_full_name"], int(r["pr_number"]))
        pos.sort(key=lambda r: (r["sha256_sample_rank_key"], r["repo_full_name"], int(r["pr_number"])))
        arr_pos_pool[arm] = pos

    for zi_arm in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline"):
        zi_u30 = [r for r in arr_u30 if r["zero_inline_arm"] == zi_arm]
        arr_file_rates[zi_arm] = (sum(int(r["szz_bugfix_30d"]) for r in zi_u30), len(zi_u30))

    # Build deduplicated execution queue combining Sample 1 (N=1,000 review arms) and Sample 2 (arrival arms)
    sample_map: Dict[Tuple[str, int, str], Dict[str, Any]] = {}

    for arm in review_arms:
        picked = rev_pos_pool[arm][:sample_per_arm]
        log.info("Review-arm pool %-25s: available_pos=%4d | sampled=%3d", arm, len(rev_pos_pool[arm]), len(picked))
        for r in picked:
            k = (r["repo_full_name"], int(r["pr_number"]), r["merge_commit_sha"])
            rec = sample_map.setdefault(k, dict(r))
            rec["in_n1000_review_arm_sample"] = 1

    for arm in arrival_arms:
        # Take up to `sample_per_arm` for Bot_First / No_Tier1_Bot, and ALL available for Human_First
        cap = len(arr_pos_pool[arm]) if arm == "2_Human_First" else sample_per_arm
        picked = arr_pos_pool[arm][:cap]
        log.info("Arrival-order pool %-22s: available_pos=%4d | sampled=%3d", arm, len(arr_pos_pool[arm]), len(picked))
        for r in picked:
            k = (r["repo_full_name"], int(r["pr_number"]), r["merge_commit_sha"])
            rec = sample_map.setdefault(k, dict(r))
            rec["in_arrival_order_sample"] = 1

    for rec in sample_map.values():
        rec.setdefault("in_n1000_review_arm_sample", 0)
        rec.setdefault("in_arrival_order_sample", 0)

    queue = sorted(sample_map.values(), key=lambda r: (r["repo_full_name"], int(r["pr_number"])))
    needed_repos = {r["repo_full_name"] for r in queue}
    log.info("Combined deduplicated git-blame audit queue: %d unique PRs across %d repos", len(queue), len(needed_repos))

    blame_rows: List[Dict[str, Any]] = []
    try:
        git_dir_map = _prepare_safe_git_dirs(
            needed_repos=needed_repos,
            ro_clones_dir=ro_clones_dir,
            expansion_clones_dir=expansion_clones_dir,
            overlay_root=overlay_root,
            log=log,
        )
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(_audit_single_pr_blame_safe, r, git_dir_map) for r in queue]
            for idx, fut in enumerate(as_completed(futs), 1):
                blame_rows.append(fut.result())
                if idx % 100 == 0 or idx == len(queue):
                    log.info("  git blame audit progress: %d/%d unique PRs complete", idx, len(queue))
    finally:
        if overlay_root.exists():
            shutil.rmtree(overlay_root, ignore_errors=True)
            log.info("Cleaned ephemeral read-only blame overlays at %s", overlay_root)

    blame_rows.sort(key=lambda r: (r["review_arm"], r["repo_full_name"], int(r["pr_number"])))
    out_csv = paths.tables_dir / "track1_p19b_line_level_git_blame_n1000_ledger.csv"
    if blame_rows:
        _write_csv(out_csv, list(blame_rows[0].keys()), blame_rows)
    log.info("Wrote line-level git blame ledger: %s (%d rows)", out_csv, len(blame_rows))

    # Aggregate Audit 1: N=1,000 4 Review Arms
    rev_sampled = [r for r in blame_rows if int(r["in_n1000_review_arm_sample"]) == 1]
    rev_by_arm: Dict[str, Any] = {}
    for arm in review_arms:
        fk, fn = rev_file_rates[arm]
        rev_by_arm[arm] = _summarize_arm_blame(arm, [r for r in rev_sampled if r["review_arm"] == arm], fk, fn)

    rev_ver_all = [
        r for r in rev_sampled if r["blame_verdict"] not in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY")
    ]
    n_rev_ver = len(rev_ver_all)
    k_rev_strict = sum(1 for r in rev_ver_all if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
    k_rev_sp = sum(1 for r in rev_ver_all if r["blame_verdict"] in ("STRICT_LINE_BLAME_HIT", "PROXIMITY_HUNK_HIT"))

    rev_parity_tests: List[Dict[str, Any]] = []
    hum_a = rev_by_arm["Agent+HumanOnly"]
    for t_arm in ("Agent+SilentOrSelfMerge", "Agent+ProseBot+Human", "Human_Baseline"):
        ta = rev_by_arm[t_arm]
        p_st = _parity_and_power_test(
            f"{t_arm}_vs_Agent+HumanOnly",
            hum_a["strict_line_blame_hits"],
            hum_a["verifiable_n"],
            ta["strict_line_blame_hits"],
            ta["verifiable_n"],
        )
        p_st["metric"] = "strict_line_precision"
        rev_parity_tests.append(p_st)

        p_sp = _parity_and_power_test(
            f"{t_arm}_vs_Agent+HumanOnly",
            hum_a["strict_or_proximity_hits"],
            hum_a["verifiable_n"],
            ta["strict_or_proximity_hits"],
            ta["verifiable_n"],
        )
        p_sp["metric"] = "strict_or_proximity_precision"
        rev_parity_tests.append(p_sp)

    rev_arm_list = [rev_by_arm[a] for a in review_arms]
    review_arm_audit = {
        "target_per_arm": sample_per_arm,
        "available_positives_by_arm": {a: len(rev_pos_pool[a]) for a in review_arms},
        "total_sampled": len(rev_sampled),
        "total_verifiable": n_rev_ver,
        "pooled_strict_hits": k_rev_strict,
        "pooled_strict_precision_pct": round(100.0 * k_rev_strict / max(1, n_rev_ver), 2),
        "pooled_strict_ci95": [round(100.0 * x, 2) for x in wilson_ci(k_rev_strict, n_rev_ver)],
        "pooled_strict_or_prox_hits": k_rev_sp,
        "pooled_strict_or_prox_precision_pct": round(100.0 * k_rev_sp / max(1, n_rev_ver), 2),
        "pooled_strict_or_prox_ci95": [round(100.0 * x, 2) for x in wilson_ci(k_rev_sp, n_rev_ver)],
        "omnibus_chi2_strict": _omnibus_chi2_test(rev_arm_list, "strict_line_blame_hits"),
        "omnibus_chi2_strict_or_prox": _omnibus_chi2_test(rev_arm_list, "strict_or_proximity_hits"),
        "by_arm": rev_by_arm,
        "parity_tests": rev_parity_tests,
    }

    # Aggregate Audit 2: Dedicated Arrival-Order Breakdown
    arr_sampled = [r for r in blame_rows if int(r["in_arrival_order_sample"]) == 1]
    arr_by_arm: Dict[str, Any] = {}
    for arm in arrival_arms:
        fk, fn = arr_file_rates[arm]
        arr_by_arm[arm] = _summarize_arm_blame(arm, [r for r in arr_sampled if r["arrival_order"] == arm], fk, fn)
    for zi_arm in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline"):
        fk, fn = arr_file_rates[zi_arm]
        arr_by_arm[zi_arm] = _summarize_arm_blame(zi_arm, [r for r in arr_sampled if r["zero_inline_arm"] == zi_arm], fk, fn)

    arr_ver_all = [
        r for r in arr_sampled if r["blame_verdict"] not in ("UNVERIFIABLE_GIT_ERROR", "PR_DELETION_OR_NONSRC_ONLY")
    ]
    n_arr_ver = len(arr_ver_all)
    k_arr_st = sum(1 for r in arr_ver_all if r["blame_verdict"] == "STRICT_LINE_BLAME_HIT")
    k_arr_sp = sum(1 for r in arr_ver_all if r["blame_verdict"] in ("STRICT_LINE_BLAME_HIT", "PROXIMITY_HUNK_HIT"))

    arr_parity_tests: List[Dict[str, Any]] = []
    nb_a = arr_by_arm["3_No_Tier1_Bot"]
    hf_a = arr_by_arm["2_Human_First"]
    for label, a_ctrl, a_treat in [
        ("1_Bot_First_vs_3_No_Tier1_Bot", nb_a, arr_by_arm["1_Bot_First"]),
        ("1a_Bot_First_ZeroInline_vs_3_No_Tier1_Bot", nb_a, arr_by_arm["1a_Bot_First_ZeroInline"]),
        ("1_Bot_First_vs_2_Human_First", hf_a, arr_by_arm["1_Bot_First"]),
    ]:
        p_st = _parity_and_power_test(
            label,
            a_ctrl["strict_line_blame_hits"],
            a_ctrl["verifiable_n"],
            a_treat["strict_line_blame_hits"],
            a_treat["verifiable_n"],
        )
        p_st["metric"] = "strict_line_precision"
        arr_parity_tests.append(p_st)

        p_sp = _parity_and_power_test(
            label,
            a_ctrl["strict_or_proximity_hits"],
            a_ctrl["verifiable_n"],
            a_treat["strict_or_proximity_hits"],
            a_treat["verifiable_n"],
        )
        p_sp["metric"] = "strict_or_proximity_precision"
        arr_parity_tests.append(p_sp)

    arrival_order_audit = {
        "available_positives_by_arm": {a: len(arr_pos_pool[a]) for a in arrival_arms},
        "total_sampled": len(arr_sampled),
        "total_verifiable": n_arr_ver,
        "pooled_strict_hits": k_arr_st,
        "pooled_strict_precision_pct": round(100.0 * k_arr_st / max(1, n_arr_ver), 2),
        "pooled_strict_or_prox_hits": k_arr_sp,
        "pooled_strict_or_prox_precision_pct": round(100.0 * k_arr_sp / max(1, n_arr_ver), 2),
        "omnibus_chi2_strict": _omnibus_chi2_test([arr_by_arm[a] for a in arrival_arms], "strict_line_blame_hits"),
        "omnibus_chi2_strict_or_prox": _omnibus_chi2_test([arr_by_arm[a] for a in arrival_arms], "strict_or_proximity_hits"),
        "by_arm": arr_by_arm,
        "parity_tests": arr_parity_tests,
    }

    # BH-FDR across all precision parity tests
    p_entries = [
        ("ReviewArm_Omnibus_Chi2_Strict", review_arm_audit["omnibus_chi2_strict"]["p_value"]),
        ("ReviewArm_Omnibus_Chi2_StrictOrProx", review_arm_audit["omnibus_chi2_strict_or_prox"]["p_value"]),
    ]
    for pt in rev_parity_tests:
        p_entries.append((f"ReviewArm_{pt['contrast']}_{pt['metric']}", pt["fisher_p"]))
    for pt in arr_parity_tests:
        p_entries.append((f"Arrival_{pt['contrast']}_{pt['metric']}", pt["fisher_p"]))

    q_vals = bh_fdr([float(p) for _, p in p_entries])
    fdr_table = [
        {"test": nm, "raw_p": float(pv), "bh_q": float(qv), "significant_q_lt_0_05": bool(qv < 0.05)}
        for (nm, pv), qv in zip(p_entries, q_vals)
    ]

    result = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_contract": "Track 1 ONLY — N=1,000 Line-Level git blame Validation & Arrival-Order Precision Parity",
        "log_file": ts_log.name,
        "deduplicated_prs_executed": len(blame_rows),
        "review_arm_n1000_audit": review_arm_audit,
        "arrival_order_audit": arrival_order_audit,
        "bh_fdr_adjusted_parity_tests": fdr_table,
    }
    _assert_no_nan_inf(result)

    out_json = paths.results_dir / "track1_p19b_line_blame_n1000_results.json"
    out_md = paths.results_dir / "TRACK1_P19B_LINE_BLAME_N1000_REPORT.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(_render_report(result))

    log.info(
        "Pipeline 19B Complete: Review-arm N=%d verifiable=%d (strict=%.2f%%, strict+prox=%.2f%%, omnibus_p=%.4f) | "
        "Arrival N=%d verifiable=%d (strict=%.2f%%, strict+prox=%.2f%%)",
        review_arm_audit["total_sampled"],
        n_rev_ver,
        review_arm_audit["pooled_strict_precision_pct"],
        review_arm_audit["pooled_strict_or_prox_precision_pct"],
        review_arm_audit["omnibus_chi2_strict"]["p_value"],
        arrival_order_audit["total_sampled"],
        n_arr_ver,
        arrival_order_audit["pooled_strict_precision_pct"],
        arrival_order_audit["pooled_strict_or_prox_precision_pct"],
    )
    return result


if __name__ == "__main__":
    run_p19b()
