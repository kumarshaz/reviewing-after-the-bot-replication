#!/usr/bin/env python3
r"""
Pipeline 19A (Track 1 Additive): Full-Census Bare-Git SZZ & Causal Escape Verification
Across ALL 1,171 Reviewed AIDev Repositories (Option 1 IEEE TSE)
========================================================================================
Strictly additive, zero-fabrication Track-1 pipeline grounded 100% in observable AIDev
parquet telemetry and isolated bare-git repositories (zero GitHub/LLM API keys, zero RNG):

  1. Step 1 — Isolated Bare-Git Census Clone (`1,171` target reviewed AIDev repos):
       - Reads all `1,171` unique `repo_full_name` values from
         `results/data_tables/track1_bot_first_zeroinline_and_yield_ledger.csv`.
       - Resolves existing read-only clones in `scratch/git_clones/` first (never mutating
         a single file inside `scratch/git_clones/`), then clones all missing repos
         (sorting the `129` missing shared-contrast repos first) into the isolated folder
         `scratch/git_clones_track1_expansion/<owner>__<repo>.git` via anonymous HTTPS
         `git clone --bare --filter=blob:none --no-tags` (`GIT_TERMINAL_PROMPT=0`, 90s timeout).
  2. Step 2 — Revert-Safe 14d/30d Bare-Git SZZ Across ALL Accessible `1,171` Repos:
       - Loads all merged coding-agent PRs (`pull_request.parquet`, up to `8,683`) and
         deduplicated human baseline PRs (`human_pull_request.parquet`, up to `4,246` raw /
         `4,229` non-overlapping) inside those `1,171` repos, plus carries forward all
         `6,004` curated human-reviewed PRs (merged + unmerged).
       - Executes `extract_repo_commit_history` + `resolve_commit_index_for_pr` (from `p00b`)
         across every accessible clone to compute `szz_bugfix_14d`, `szz_bugfix_30d`,
         `pre_pr_30d_hotspot_fixes`, `uncensored_30d`, `days_to_first_szz_fix`,
         `src_files_count`, `has_test_files`, `iac_boundary_touched`, `merge_commit_sha`,
         chronological 30d `fixing_commit_shas`, and `repo_max_commit_utc`.
  3. Step 3 — Full-Census Pillar 1 & Pillar 2 Analyses (BH-FDR Adjusted):
       - Pillar 1: Full-census Simpson-proof `Y_escaped_bug_30d` (All & Cold-Files) and
         per-merged-PR `szz_bugfix_30d` across all accessible curated PRs (`N = 6,004` base),
         with within-repo `OR_MH`, `RD_MH`, CMH p, strictly pre-treatment logistic regressions,
         and BH-FDR.
       - Pillar 2: Full-census Double Simpson's Paradox replication across all uncensored-30d
         merged PRs in the `1,171` repos (`szz_bugfix_30d` All & Cold MLE logistic regression,
         Breslow Cox PH survival, within-repo `OR_MH`/`RD_MH`, and size-stratified `1-2`,
         `3-5`, `6+` files Mantel-Haenszel).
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
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import duckdb
import numpy as np

PR_ANALYSIS_ROOT = Path(__file__).resolve().parents[2]
if str(PR_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(PR_ANALYSIS_ROOT))

from config.bot_catalog import (  # noqa: E402
    DETERMINISTIC_SAST_BOTS,
    EXCLUDED_AUTHOR_BOT_ACTORS,
    TIER1_PR_COMMENTS_BOTS,
    TIER1_REVIEW_BOTS,
    sql_in_list,
)
from config.paths import PathConfig, get_paths  # noqa: E402
from src.pipelines.p00b_build_szz_constraints import (  # noqa: E402
    _anonymous_git_env,
    extract_repo_commit_history,
    parse_iso_ts,
    resolve_commit_index_for_pr,
)
from src.pipelines.p18_track1_tse_hardening import (  # noqa: E402
    fit_cox_ph_mle,
    fit_logistic_regression_mle,
    mantel_haenszel_2x2,
)
from src.pipelines.p18b_track1_causal_mechanism_and_yield import (  # noqa: E402
    compare_two_arms,
    compute_within_repo_mh,
    summarize_arm_outcome,
)
from src.utils.logging_utils import setup_verbose_logger  # noqa: E402
from src.utils.stats_utils import (  # noqa: E402
    bh_fdr,
    wilson_ci,
    yaml_frontmatter,
)


# ---------------------------------------------------------------------------
# IO, Hashing & Validation Helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _find_coef(mdl: Dict[str, Any], feat: str) -> Dict[str, Any]:
    return next((c for c in mdl.get("coefficients", []) if c.get("feature") == feat), {})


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


def _clean_float_cell(val: Any, ndigits: int = 3) -> str | float:
    if val is None or val == "":
        return ""
    fval = float(val)
    if math.isnan(fval) or math.isinf(fval):
        return ""
    return round(fval, ndigits)


def _resolve_clone_dir(
    repo_full_name: str,
    ro_clones_dir: Path,
    expansion_clones_dir: Path,
) -> Optional[Path]:
    """Resolve bare git directory: read-only `git_clones/` first, then Track-1 expansion dir."""
    slug = f"{repo_full_name.replace('/', '__')}.git"
    ro_cand = ro_clones_dir / slug
    if (ro_cand / "HEAD").exists():
        return ro_cand
    exp_cand = expansion_clones_dir / slug
    if (exp_cand / "HEAD").exists():
        return exp_cand
    return None


# ---------------------------------------------------------------------------
# Step 1: Isolated Bare-Git Census Clone of Missing Reviewed AIDev Repos
# ---------------------------------------------------------------------------


def _classify_clone_error(msg: str) -> str:
    low = (msg or "").lower()
    if "timed out" in low or "timeout" in low:
        return "timeout"
    if "not found" in low or "404" in low or "does not appear to be a git repository" in low:
        return "not_found_404"
    if "could not read username" in low or "terminal prompts disabled" in low or "authentication" in low or "403" in low:
        return "private_or_auth_required"
    return "git_clone_error"


def _run_cmd_pg_safe(
    cmd: Sequence[str],
    timeout_s: int,
    env: Dict[str, str],
) -> Tuple[int, str, str, bool]:
    """Run subprocess in its own session and kill entire process group on timeout (no pipe deadlock)."""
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
        return int(proc.returncode or 0), out or "", err or "", False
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
        return -9, out or "", err or "", True


def _clone_single_missing_repo(
    repo_full_name: str,
    is_shared_contrast: bool,
    expansion_clones_dir: Path,
    timeout_s: int = 90,
) -> Dict[str, Any]:
    """Anonymously bare-clone a single GitHub repository into `expansion_clones_dir` atomically."""
    slug = f"{repo_full_name.replace('/', '__')}.git"
    dest = expansion_clones_dir / slug
    tmp_dest = expansion_clones_dir / f".tmp_{slug}"
    env = _anonymous_git_env()

    if (dest / "HEAD").exists():
        rc_v, _, _, _ = _run_cmd_pg_safe(["git", "-C", str(dest), "rev-parse", "--verify", "--quiet", "HEAD"], 10, env)
        if rc_v == 0:
            return {
                "repo_full_name": repo_full_name,
                "is_shared_contrast": is_shared_contrast,
                "status": "already_in_expansion",
                "reason": "",
                "elapsed_sec": 0.0,
            }
        shutil.rmtree(dest, ignore_errors=True)
    elif dest.exists():
        shutil.rmtree(dest, ignore_errors=True)

    if tmp_dest.exists():
        shutil.rmtree(tmp_dest, ignore_errors=True)

    url = f"https://github.com/{repo_full_name}.git"
    t0 = time.time()
    try:
        rc, out, err, timed_out = _run_cmd_pg_safe(
            [
                "git",
                "-c",
                "credential.helper=",
                "clone",
                "--bare",
                "--filter=blob:none",
                "--no-tags",
                "--quiet",
                url,
                str(tmp_dest),
            ],
            timeout_s=timeout_s,
            env=env,
        )
        elapsed = round(time.time() - t0, 2)
        if timed_out:
            shutil.rmtree(tmp_dest, ignore_errors=True)
            return {
                "repo_full_name": repo_full_name,
                "is_shared_contrast": is_shared_contrast,
                "status": "clone_failed_inaccessible",
                "error_category": "timeout",
                "reason": f"timeout after {timeout_s}s",
                "elapsed_sec": float(timeout_s),
            }
        if rc != 0 or not (tmp_dest / "HEAD").exists():
            err_msg = (err or out or f"exit={rc}").strip()[:240]
            shutil.rmtree(tmp_dest, ignore_errors=True)
            return {
                "repo_full_name": repo_full_name,
                "is_shared_contrast": is_shared_contrast,
                "status": "clone_failed_inaccessible",
                "error_category": _classify_clone_error(err_msg),
                "reason": err_msg,
                "elapsed_sec": elapsed,
            }
        rc_h, _, err_h, _ = _run_cmd_pg_safe(
            ["git", "-C", str(tmp_dest), "rev-parse", "--verify", "--quiet", "HEAD"], 10, env
        )
        if rc_h != 0:
            err_msg = (err_h or "unborn or invalid HEAD").strip()[:240]
            shutil.rmtree(tmp_dest, ignore_errors=True)
            return {
                "repo_full_name": repo_full_name,
                "is_shared_contrast": is_shared_contrast,
                "status": "clone_failed_inaccessible",
                "error_category": _classify_clone_error(err_msg),
                "reason": err_msg,
                "elapsed_sec": elapsed,
            }
        tmp_dest.rename(dest)
        return {
            "repo_full_name": repo_full_name,
            "is_shared_contrast": is_shared_contrast,
            "status": "newly_cloned_ok",
            "reason": "",
            "elapsed_sec": elapsed,
        }
    except Exception as exc:
        shutil.rmtree(tmp_dest, ignore_errors=True)
        shutil.rmtree(dest, ignore_errors=True)
        err_msg = str(exc)[:240]
        return {
            "repo_full_name": repo_full_name,
            "is_shared_contrast": is_shared_contrast,
            "status": "clone_failed_inaccessible",
            "error_category": _classify_clone_error(err_msg),
            "reason": err_msg,
            "elapsed_sec": round(time.time() - t0, 2),
        }


def run_step1_isolated_census_clones(
    target_repos: List[str],
    shared_contrast_repos: Set[str],
    ro_clones_dir: Path,
    expansion_clones_dir: Path,
    log: Any,
    max_workers: int = 12,
    timeout_s: int = 90,
) -> Dict[str, Any]:
    """Clone all missing target repositories strictly into `expansion_clones_dir`."""
    log.info("=== STEP 1: Isolated Bare-Git Census Clone (%d Target Reviewed AIDev Repos) ===", len(target_repos))
    expansion_clones_dir.mkdir(parents=True, exist_ok=True)
    for stale in expansion_clones_dir.glob(".tmp_*"):
        if stale.is_dir():
            shutil.rmtree(stale, ignore_errors=True)

    already_cached_ro: List[str] = []
    already_in_expansion: List[str] = []
    to_clone: List[str] = []
    env = _anonymous_git_env()

    for rname in sorted(target_repos):
        slug = f"{rname.replace('/', '__')}.git"
        if (ro_clones_dir / slug / "HEAD").exists():
            already_cached_ro.append(rname)
        elif (expansion_clones_dir / slug / "HEAD").exists():
            rc_v, _, _, _ = _run_cmd_pg_safe(
                ["git", "-C", str(expansion_clones_dir / slug), "rev-parse", "--verify", "--quiet", "HEAD"], 10, env
            )
            if rc_v == 0:
                already_in_expansion.append(rname)
            else:
                shutil.rmtree(expansion_clones_dir / slug, ignore_errors=True)
                to_clone.append(rname)
        else:
            to_clone.append(rname)

    # Sort missing shared-contrast repos FIRST, then remaining missing repos deterministically
    to_clone.sort(key=lambda r: (0 if r in shared_contrast_repos else 1, r))
    missing_shared_n = sum(1 for r in to_clone if r in shared_contrast_repos)
    log.info(
        "Clone triage: target=%d | already_cached_ro=%d | already_in_expansion=%d | "
        "missing_to_clone=%d (shared_contrast_first=%d)",
        len(target_repos),
        len(already_cached_ro),
        len(already_in_expansion),
        len(to_clone),
        missing_shared_n,
    )

    newly_cloned_ok: List[str] = []
    clone_failures: List[Dict[str, Any]] = []
    failure_categories: Counter = Counter()

    if to_clone:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            futs = [
                ex.submit(
                    _clone_single_missing_repo,
                    rname,
                    rname in shared_contrast_repos,
                    expansion_clones_dir,
                    timeout_s,
                )
                for rname in to_clone
            ]
            for idx, fut in enumerate(as_completed(futs), 1):
                res = fut.result()
                st = res["status"]
                if st == "newly_cloned_ok":
                    newly_cloned_ok.append(res["repo_full_name"])
                elif st == "already_in_expansion":
                    already_in_expansion.append(res["repo_full_name"])
                else:
                    clone_failures.append({
                        "repo_full_name": res["repo_full_name"],
                        "is_shared_contrast": res["is_shared_contrast"],
                        "error_category": res.get("error_category", "git_clone_error"),
                        "reason": res["reason"],
                        "elapsed_sec": res["elapsed_sec"],
                    })
                    failure_categories[res.get("error_category", "git_clone_error")] += 1
                if idx % 25 == 0 or idx == len(to_clone):
                    log.info(
                        "  Clone progress: %d/%d | newly_cloned_ok=%d | failed_inaccessible=%d",
                        idx,
                        len(to_clone),
                        len(newly_cloned_ok),
                        len(clone_failures),
                    )
                    sys.stdout.flush()

    clone_failures.sort(key=lambda x: (0 if x["is_shared_contrast"] else 1, x["repo_full_name"]))
    accessible_set = set(already_cached_ro) | set(already_in_expansion) | set(newly_cloned_ok)
    shared_accessible_n = sum(1 for r in shared_contrast_repos if r in accessible_set)
    shared_ro_n = sum(1 for r in shared_contrast_repos if r in set(already_cached_ro))

    summary = {
        "target_repos_total": len(target_repos),
        "ro_clones_dir": str(ro_clones_dir),
        "expansion_clones_dir": str(expansion_clones_dir),
        "already_cached_ro": len(already_cached_ro),
        "already_in_expansion": len(already_in_expansion),
        "newly_cloned_ok": len(newly_cloned_ok),
        "clone_failed_inaccessible": len(clone_failures),
        "total_accessible_clones": len(accessible_set),
        "accessible_coverage_pct": round(100.0 * len(accessible_set) / max(1, len(target_repos)), 2),
        "shared_contrast_repos_target": len(shared_contrast_repos),
        "shared_contrast_repos_already_cached_ro": shared_ro_n,
        "shared_contrast_repos_missing_target": len(shared_contrast_repos) - shared_ro_n,
        "shared_contrast_repos_accessible": shared_accessible_n,
        "shared_contrast_coverage_pct": round(100.0 * shared_accessible_n / max(1, len(shared_contrast_repos)), 2),
        "failure_categories": dict(sorted(failure_categories.items())),
        "clone_failures": clone_failures,
    }
    log.info(
        "Step 1 Complete: accessible=%d/%d (%.2f%%) | ro_cached=%d | newly_cloned_ok=%d | "
        "already_exp=%d | failed=%d | shared_contrast_accessible=%d/%d (%.2f%%)",
        summary["total_accessible_clones"],
        summary["target_repos_total"],
        summary["accessible_coverage_pct"],
        summary["already_cached_ro"],
        summary["newly_cloned_ok"],
        summary["already_in_expansion"],
        summary["clone_failed_inaccessible"],
        summary["shared_contrast_repos_accessible"],
        summary["shared_contrast_repos_target"],
        summary["shared_contrast_coverage_pct"],
    )
    return summary


# ---------------------------------------------------------------------------
# Step 2: Load Full 1,171-Repo PR Universe & Execute Revert-Safe Bare-Git SZZ
# ---------------------------------------------------------------------------


def _load_curated_ledger_and_repos(
    paths: PathConfig,
    log: Any,
) -> Tuple[List[Dict[str, Any]], List[str], Set[str]]:
    ledger_path = paths.tables_dir / "track1_bot_first_zeroinline_and_yield_ledger.csv"
    if not ledger_path.exists():
        raise FileNotFoundError(f"Missing curated ledger: {ledger_path}")
    log.info(
        "Curated ledger verified: %s | bytes=%d | sha256=%s",
        ledger_path.name,
        ledger_path.stat().st_size,
        _sha256_file(ledger_path)[:16],
    )
    with open(ledger_path, "r", encoding="utf-8") as f:
        curated_rows = list(csv.DictReader(f))

    by_repo_arms: Dict[str, Set[str]] = defaultdict(set)
    for r in curated_rows:
        by_repo_arms[r["repo_full_name"]].add(r["arrival_order"])

    target_repos = sorted(by_repo_arms.keys())
    shared_contrast_repos = {rn for rn, arms in by_repo_arms.items() if len(arms) >= 2}
    return curated_rows, target_repos, shared_contrast_repos


def _load_1171_pr_universe(
    con: duckdb.DuckDBPyConnection,
    paths: PathConfig,
    curated_rows: List[Dict[str, Any]],
    target_repos: List[str],
    log: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Build the complete PR universe across the 1,171 target repositories:
      - All 6,004 curated human-reviewed PRs (merged + unmerged)
      - All remaining merged coding-agent PRs in the 1,171 repos
      - All deduplicated merged human-baseline PRs in the 1,171 repos
    """
    aidev_dir = paths.scratch_dir / "aidev"
    for fn in (
        "pull_request.parquet",
        "human_pull_request.parquet",
        "pr_reviews.parquet",
        "pr_comments.parquet",
        "pr_review_comments_v2.parquet",
        "pr_commits.parquet",
        "repository.parquet",
    ):
        fp = aidev_dir / fn
        if not fp.exists():
            raise FileNotFoundError(f"Missing AIDev file: {fp}")
        log.info("AIDev input verified: %s | bytes=%d | sha256=%s", fn, fp.stat().st_size, _sha256_file(fp)[:16])

    f_pr = (aidev_dir / "pull_request.parquet").as_posix()
    f_hpr = (aidev_dir / "human_pull_request.parquet").as_posix()
    f_rev = (aidev_dir / "pr_reviews.parquet").as_posix()
    f_comm = (aidev_dir / "pr_comments.parquet").as_posix()
    f_rc2 = (aidev_dir / "pr_review_comments_v2.parquet").as_posix()
    f_commits = (aidev_dir / "pr_commits.parquet").as_posix()
    f_repo = (aidev_dir / "repository.parquet").as_posix()

    all_bot_sql = sql_in_list(TIER1_REVIEW_BOTS)
    comm_bot_sql = sql_in_list(TIER1_PR_COMMENTS_BOTS)
    sast_bot_sql = sql_in_list(DETERMINISTIC_SAST_BOTS)
    excl_sql = sql_in_list(EXCLUDED_AUTHOR_BOT_ACTORS)

    curated_by_id: Dict[int, Dict[str, Any]] = {int(r["pr_id"]): r for r in curated_rows}

    q_agent = f"""
    WITH target_repos AS (
        SELECT id, full_name FROM read_parquet('{f_repo}')
        WHERE full_name IN (SELECT UNNEST(?))
    ),
    bot_events AS (
        SELECT pr_id, "user" AS bot_user
        FROM read_parquet('{f_rev}')
        WHERE "user" IN ({all_bot_sql}) AND "user" NOT IN ({excl_sql})
        UNION
        SELECT pr_id, "user" AS bot_user
        FROM read_parquet('{f_comm}')
        WHERE "user" IN ({comm_bot_sql})
        UNION
        SELECT
            rv.pr_id,
            CASE WHEN rc."user" IN ({all_bot_sql}) THEN rc."user" ELSE rv."user" END AS bot_user
        FROM read_parquet('{f_rc2}') rc
        JOIN read_parquet('{f_rev}') rv ON rc.pull_request_review_id = rv.id
        WHERE (rc."user" IN ({all_bot_sql}) OR (rv."user" IN ({all_bot_sql}) AND rc.user_type = 'Bot'))
          AND COALESCE(rv."user", '') != 'copilot-swe-agent[bot]'
    ),
    bot_agg AS (
        SELECT
            pr_id,
            COUNT(DISTINCT bot_user) AS total_bots,
            MAX(CASE WHEN bot_user IN ({sast_bot_sql}) THEN 1 ELSE 0 END) AS has_sast_bot,
            MAX(CASE WHEN bot_user NOT IN ({sast_bot_sql}) THEN 1 ELSE 0 END) AS has_prose_bot
        FROM bot_events
        GROUP BY pr_id
    ),
    human_agg AS (
        SELECT pr_id, COUNT(*) AS h_revs
        FROM read_parquet('{f_rev}')
        WHERE user_type = 'User'
          AND LOWER(COALESCE("user", '')) NOT IN ('loopway-bot', 'all-hands-bot', 'copilot', 'github-actions')
          AND LOWER(COALESCE("user", '')) NOT LIKE '%[bot]'
          AND LOWER(COALESCE("user", '')) NOT LIKE '%-bot'
          AND "user" NOT IN ({excl_sql})
          AND submitted_at IS NOT NULL
        GROUP BY pr_id
    ),
    pr_commit_shas AS (
        SELECT pr_id, LIST(sha) AS shas
        FROM read_parquet('{f_commits}')
        WHERE sha IS NOT NULL
        GROUP BY pr_id
    )
    SELECT
        p.id AS pr_id,
        p.number AS pr_number,
        tr.full_name AS repo_full_name,
        COALESCE(p.agent, 'unknown') AS agent,
        CAST(p.created_at AS VARCHAR) AS pr_created_at,
        CAST(p.merged_at AS VARCHAR) AS merged_at,
        CASE WHEN p.merged_at IS NOT NULL THEN 1 ELSE 0 END AS is_merged,
        CASE
            WHEN COALESCE(ba.has_sast_bot, 0) = 1 AND COALESCE(ba.has_prose_bot, 0) = 0 THEN 'Agent+DeterministicSAST'
            WHEN COALESCE(ha.h_revs, 0) > 0 AND COALESCE(ba.total_bots, 0) > 0 THEN 'Agent+ProseBot+Human'
            WHEN COALESCE(ha.h_revs, 0) > 0 AND COALESCE(ba.total_bots, 0) = 0 THEN 'Agent+HumanOnly'
            WHEN COALESCE(ha.h_revs, 0) = 0 AND COALESCE(ba.total_bots, 0) > 0 THEN 'Agent+BotOnly'
            ELSE 'Agent+SilentOrSelfMerge'
        END AS review_arm,
        COALESCE(pcs.shas, []) AS pr_shas
    FROM read_parquet('{f_pr}') p
    JOIN target_repos tr ON p.repo_id = tr.id
    LEFT JOIN human_agg ha ON p.id = ha.pr_id
    LEFT JOIN bot_agg ba ON p.id = ba.pr_id
    LEFT JOIN pr_commit_shas pcs ON p.id = pcs.pr_id
    WHERE p.merged_at IS NOT NULL OR p.id IN (SELECT UNNEST(?))
    """
    curated_ids = sorted(curated_by_id.keys())
    agent_rows_raw = con.execute(q_agent, [target_repos, curated_ids]).fetchall()

    pr_records: List[Dict[str, Any]] = []
    seen_repo_pr: Set[Tuple[str, int]] = set()
    agent_merged_cnt = 0
    curated_carried_cnt = 0

    for row in agent_rows_raw:
        pid = int(row[0])
        pnum = int(row[1])
        rname = str(row[2])
        agent = str(row[3])
        created_at = str(row[4] or "")
        merged_at = str(row[5] or "")
        is_merged = int(row[6])
        review_arm = str(row[7])
        pr_shas = [str(s) for s in (row[8] or []) if s]

        cur = curated_by_id.get(pid)
        in_curated = 1 if cur is not None else 0
        if in_curated:
            curated_carried_cnt += 1
        if is_merged == 1:
            agent_merged_cnt += 1
        seen_repo_pr.add((rname, pnum))

        rec: Dict[str, Any] = {
            "pr_url": f"https://github.com/{rname}/pull/{pnum}",
            "pr_id": str(pid),
            "repo_full_name": rname,
            "pr_number": pnum,
            "author_type": "Coding_Agent",
            "agent": cur["agent"] if cur else agent,
            "review_arm": review_arm,
            "in_curated_6004": in_curated,
            "arrival_order": cur["arrival_order"] if cur else "Unreviewed_Agent_Merged",
            "zero_inline_arm": cur["zero_inline_arm"] if cur else "Unreviewed_Agent_Merged",
            "first_bot_login": cur["first_bot_login"] if cur else "NONE",
            "is_merged": is_merged,
            "pr_created_at": created_at,
            "merged_at": merged_at,
            "pr_shas": pr_shas,
            # Curated pre-treatment covariates (populated when in_curated_6004 == 1)
            "first_rev_cr": int(cur["first_rev_cr"]) if cur else "",
            "any_cr": int(cur["any_cr"]) if cur else "",
            "has_manual_summon": int(cur["has_manual_summon"]) if cur else "",
            "has_linked_issue": int(cur["has_linked_issue"]) if cur else "",
            "pr_body_chars": int(cur["pr_body_chars"]) if cur else "",
            "open_to_human_m": cur["open_to_human_m"] if cur else "",
            "in_shared_bf_hf_repos": int(cur["in_shared_bf_hf_repos"]) if cur else 0,
            "in_shared_bf_nobot_repos": int(cur["in_shared_bf_nobot_repos"]) if cur else 0,
            "in_shared_zi_nobot_repos": int(cur["in_shared_zi_nobot_repos"]) if cur else 0,
            "in_shared_3arm_repos": int(cur["in_shared_3arm_repos"]) if cur else 0,
        }
        pr_records.append(rec)

    # Load Human Baseline merged PRs inside the 1,171 repos, deduplicating exact (repo, pr) overlaps
    q_human = f"""
    SELECT
        r.full_name AS repo_full_name,
        h.number AS pr_number,
        h.id AS pr_id,
        COALESCE(h."user", 'human') AS author_login,
        CAST(h.created_at AS VARCHAR) AS pr_created_at,
        CAST(h.merged_at AS VARCHAR) AS merged_at
    FROM read_parquet('{f_hpr}') h
    JOIN read_parquet('{f_repo}') r ON h.repo_url = r.url
    WHERE h.merged_at IS NOT NULL
      AND r.full_name IN (SELECT UNNEST(?))
    """
    h_rows_raw = con.execute(q_human, [target_repos]).fetchall()
    human_raw_cnt = len(h_rows_raw)
    human_overlap_excluded = 0
    human_dedup_cnt = 0
    seen_human_keys: Set[Tuple[str, int]] = set()

    for hr in h_rows_raw:
        rname = str(hr[0])
        pnum = int(hr[1])
        key = (rname, pnum)
        if key in seen_repo_pr or key in seen_human_keys:
            human_overlap_excluded += 1
            continue
        seen_human_keys.add(key)
        human_dedup_cnt += 1
        pr_records.append({
            "pr_url": f"https://github.com/{rname}/pull/{pnum}",
            "pr_id": f"human_{hr[2]}",
            "repo_full_name": rname,
            "pr_number": pnum,
            "author_type": "Human_Engineer",
            "agent": str(hr[3] or "human"),
            "review_arm": "Human_Baseline",
            "in_curated_6004": 0,
            "arrival_order": "Human_Baseline",
            "zero_inline_arm": "Human_Baseline",
            "first_bot_login": "NONE",
            "is_merged": 1,
            "pr_created_at": str(hr[4] or ""),
            "merged_at": str(hr[5] or ""),
            "pr_shas": [],
            "first_rev_cr": "",
            "any_cr": "",
            "has_manual_summon": "",
            "has_linked_issue": "",
            "pr_body_chars": "",
            "open_to_human_m": "",
            "in_shared_bf_hf_repos": 0,
            "in_shared_bf_nobot_repos": 0,
            "in_shared_zi_nobot_repos": 0,
            "in_shared_3arm_repos": 0,
        })

    meta = {
        "curated_6004_carried": curated_carried_cnt,
        "agent_merged_in_1171_repos": agent_merged_cnt,
        "agent_unmerged_curated_in_1171_repos": sum(1 for r in pr_records if r["author_type"] == "Coding_Agent" and r["is_merged"] == 0),
        "human_merged_raw_in_1171_repos": human_raw_cnt,
        "human_ai_overlap_excluded": human_overlap_excluded,
        "human_merged_dedup_in_1171_repos": human_dedup_cnt,
        "total_dedup_merged_prs_in_1171_repos": agent_merged_cnt + human_dedup_cnt,
        "total_pr_records_in_ledger": len(pr_records),
    }
    log.info(
        "PR Universe loaded: curated=%d | agent_merged=%d | human_raw=%d (overlap_excluded=%d, dedup=%d) | total_rows=%d",
        curated_carried_cnt,
        agent_merged_cnt,
        human_raw_cnt,
        human_overlap_excluded,
        human_dedup_cnt,
        len(pr_records),
    )
    return pr_records, meta


def _score_single_repo_szz(
    repo_full_name: str,
    bare_dir: Path,
    repo_prs: List[Dict[str, Any]],
) -> Tuple[str, Optional[str], Dict[Tuple[str, int, str], Dict[str, Any]], Dict[str, int]]:
    """
    Execute revert-safe 14d/30d bare-git SZZ across all merged PRs in one repository.
    Returns `(repo_full_name, repo_max_commit_utc, szz_results_by_pr_key, repo_diag)`.
    """
    commits = extract_repo_commit_history(bare_dir, max_commits=25000)
    if not commits:
        return repo_full_name, None, {}, {"empty_history": 1, "merged_total": 0, "merged_linked": 0}

    max_repo_dt = commits[-1]["dt"]
    max_iso = max_repo_dt.isoformat()

    pr_num_to_candidates: Dict[int, List[int]] = defaultdict(list)
    sha_to_idx: Dict[str, int] = {}
    for idx, cm in enumerate(commits):
        sha_to_idx[cm["sha"]] = idx
        if not cm["is_revert"]:
            for pnum in cm["pr_nums"]:
                pr_num_to_candidates[pnum].append(idx)

    szz_out: Dict[Tuple[str, int, str], Dict[str, Any]] = {}
    merged_total = 0
    merged_linked = 0
    disambiguated = 0

    for pr in repo_prs:
        if int(pr["is_merged"]) != 1:
            continue
        merged_total += 1
        pnum = int(pr["pr_number"])
        c_idx, was_dis = resolve_commit_index_for_pr(
            pr=pr,
            commits=commits,
            pr_num_to_candidates=pr_num_to_candidates,
            sha_to_idx=sha_to_idx,
        )
        if was_dis:
            disambiguated += 1
        if c_idx is None:
            continue
        merged_linked += 1

        target_cm = commits[c_idx]
        merged_dt = parse_iso_ts(str(pr.get("merged_at") or "")) or target_cm["dt"]
        src_files = target_cm["src_files"]
        src_cnt = len(src_files)

        uncensored_14d = int((max_repo_dt - merged_dt).total_seconds() >= 14 * 86400)
        uncensored_30d = int((max_repo_dt - merged_dt).total_seconds() >= 30 * 86400)

        pre_pr_14d_hotspot_fixes = 0
        pre_pr_30d_hotspot_fixes = 0
        pre_pr_30d_hotspot_commits = 0
        if src_files:
            for pre_cm in reversed(commits[:c_idx]):
                pre_delta_days = (pre_cm["dt"] - merged_dt).total_seconds() / 86400.0
                if pre_delta_days >= 0.0:
                    continue
                if pre_delta_days < -30.0:
                    break
                if src_files & pre_cm["src_files"]:
                    pre_pr_30d_hotspot_commits += 1
                    if pre_cm["is_bugfix"]:
                        pre_pr_30d_hotspot_fixes += 1
                        if pre_delta_days >= -14.0:
                            pre_pr_14d_hotspot_fixes += 1

        rev_14d = rev_30d = 0
        szz_14d = szz_30d = 0
        days_to_first_revert: Optional[float] = None
        days_to_first_szz_fix: Optional[float] = None
        fixing_shas_30d: List[str] = []
        fixing_shas_seen: Set[str] = set()

        for sub_cm in commits[c_idx + 1 :]:
            delta_days = (sub_cm["dt"] - merged_dt).total_seconds() / 86400.0
            if delta_days < 0.0:
                continue
            if delta_days > 30.0:
                break

            is_pr_revert = sub_cm["is_revert"] and (
                pnum in sub_cm["reverted_prs"]
                or any(target_cm["sha"].startswith(s) for s in sub_cm["reverted_shas"])
            )
            if is_pr_revert:
                if days_to_first_revert is None:
                    days_to_first_revert = round(delta_days, 3)
                if delta_days <= 14.0:
                    rev_14d = 1
                rev_30d = 1
                if sub_cm["sha"] not in fixing_shas_seen and len(fixing_shas_30d) < 8:
                    fixing_shas_seen.add(sub_cm["sha"])
                    fixing_shas_30d.append(sub_cm["sha"])

            overlap = (src_files & sub_cm["src_files"]) if (sub_cm["is_bugfix"] and src_files) else set()
            if overlap:
                if days_to_first_szz_fix is None:
                    days_to_first_szz_fix = round(delta_days, 3)
                if delta_days <= 14.0:
                    szz_14d = 1
                szz_30d = 1
                if sub_cm["sha"] not in fixing_shas_seen and len(fixing_shas_30d) < 8:
                    fixing_shas_seen.add(sub_cm["sha"])
                    fixing_shas_30d.append(sub_cm["sha"])

        key = (repo_full_name, pnum, str(pr["pr_id"]))
        szz_out[key] = {
            "szz_linked": 1,
            "merge_commit_sha": target_cm["sha"],
            "effective_merged_at": merged_dt.isoformat(),
            "src_files_count": src_cnt,
            "has_test_files": int(len(target_cm["test_files"]) > 0),
            "test_files_count": len(target_cm["test_files"]),
            "iac_boundary_touched": int(len(target_cm["iac_files"]) > 0),
            "pre_pr_14d_hotspot_fixes": pre_pr_14d_hotspot_fixes,
            "pre_pr_30d_hotspot_fixes": pre_pr_30d_hotspot_fixes,
            "pre_pr_30d_hotspot_commits": pre_pr_30d_hotspot_commits,
            "is_cold_file_30d": 1 if (uncensored_30d == 1 and pre_pr_30d_hotspot_fixes == 0) else 0,
            "uncensored_14d": uncensored_14d,
            "uncensored_30d": uncensored_30d,
            "reverted_14d": rev_14d,
            "reverted_30d": rev_30d,
            "szz_bugfix_14d": szz_14d,
            "szz_bugfix_30d": szz_30d,
            "days_to_first_revert": days_to_first_revert,
            "days_to_first_szz_fix": days_to_first_szz_fix,
            "fixing_commit_shas": ";".join(fixing_shas_30d),
        }

    return repo_full_name, max_iso, szz_out, {
        "empty_history": 0,
        "merged_total": merged_total,
        "merged_linked": merged_linked,
        "disambiguated": disambiguated,
    }


def run_step2_census_szz(
    pr_records: List[Dict[str, Any]],
    target_repos: List[str],
    ro_clones_dir: Path,
    expansion_clones_dir: Path,
    log: Any,
    max_workers: int = 8,
) -> Dict[str, Any]:
    """Run revert-safe 14d/30d bare-git SZZ across all accessible target repositories."""
    log.info("=== STEP 2: Revert-Safe Bare-Git SZZ Across Accessible 1,171 Repos ===")
    by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in pr_records:
        by_repo[r["repo_full_name"]].append(r)

    accessible_dirs: Dict[str, Path] = {}
    for rname in sorted(target_repos):
        bdir = _resolve_clone_dir(rname, ro_clones_dir, expansion_clones_dir)
        if bdir is not None:
            accessible_dirs[rname] = bdir

    repo_max_iso_map: Dict[str, str] = {}
    all_szz_map: Dict[Tuple[str, int, str], Dict[str, Any]] = {}
    repos_empty_history = 0
    total_merged_in_accessible = 0
    total_merged_linked = 0
    total_disambiguated = 0

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = [
            ex.submit(_score_single_repo_szz, rn, bdir, by_repo.get(rn, []))
            for rn, bdir in sorted(accessible_dirs.items())
        ]
        for idx, fut in enumerate(as_completed(futs), 1):
            rn, max_iso, szz_map, diag = fut.result()
            if max_iso is not None:
                repo_max_iso_map[rn] = max_iso
            repos_empty_history += diag.get("empty_history", 0)
            total_merged_in_accessible += diag.get("merged_total", 0)
            total_merged_linked += diag.get("merged_linked", 0)
            total_disambiguated += diag.get("disambiguated", 0)
            all_szz_map.update(szz_map)
            if idx % 150 == 0 or idx == len(accessible_dirs):
                log.info(
                    "  SZZ progress: %d/%d accessible repos | linked_merged=%d/%d",
                    idx,
                    len(accessible_dirs),
                    total_merged_linked,
                    total_merged_in_accessible,
                )

    y_audit_counts: Dict[str, Counter] = defaultdict(Counter)
    for r in pr_records:
        rn = r["repo_full_name"]
        pnum = int(r["pr_number"])
        key = (rn, pnum, str(r["pr_id"]))
        max_iso = repo_max_iso_map.get(rn, "")
        r["repo_max_commit_utc"] = max_iso

        szz = all_szz_map.get(key)
        if szz is not None:
            r.update(szz)
        else:
            r["szz_linked"] = 0
            r["merge_commit_sha"] = ""
            r["effective_merged_at"] = r["merged_at"]
            r["src_files_count"] = 0
            r["has_test_files"] = 0
            r["test_files_count"] = 0
            r["iac_boundary_touched"] = 0
            r["pre_pr_14d_hotspot_fixes"] = 0
            r["pre_pr_30d_hotspot_fixes"] = 0
            r["pre_pr_30d_hotspot_commits"] = 0
            r["is_cold_file_30d"] = 0
            r["uncensored_14d"] = 0
            r["uncensored_30d"] = 0
            r["reverted_14d"] = 0
            r["reverted_30d"] = 0
            r["szz_bugfix_14d"] = 0
            r["szz_bugfix_30d"] = 0
            r["days_to_first_revert"] = None
            r["days_to_first_szz_fix"] = None
            r["fixing_commit_shas"] = ""

        # Calendar eligibility & Simpson-proof Y_escaped_bug_30d
        if not max_iso:
            r["calendar_eligible_30d"] = 0
            r["y_escaped_eligible_30d"] = 0
            r["Y_escaped_bug_30d"] = 0
            r["Y_escaped_cold_bug_30d"] = 0
            if int(r["in_curated_6004"]) == 1:
                y_audit_counts[r["zero_inline_arm"]]["excluded_repo_inaccessible"] += 1
            continue

        max_dt = parse_iso_ts(max_iso)
        open_dt = parse_iso_ts(str(r.get("pr_created_at") or ""))
        cal_ok = max_dt is not None and open_dt is not None and (max_dt - open_dt).total_seconds() >= 30 * 86400
        r["calendar_eligible_30d"] = 1 if cal_ok else 0

        if not cal_ok:
            r["y_escaped_eligible_30d"] = 0
            r["Y_escaped_bug_30d"] = 0
            r["Y_escaped_cold_bug_30d"] = 0
            if int(r["in_curated_6004"]) == 1:
                y_audit_counts[r["zero_inline_arm"]]["excluded_calendar_lt_30d"] += 1
            continue

        if int(r["is_merged"]) == 0:
            r["y_escaped_eligible_30d"] = 1
            r["Y_escaped_bug_30d"] = 0
            r["Y_escaped_cold_bug_30d"] = 0
            if int(r["in_curated_6004"]) == 1:
                y_audit_counts[r["zero_inline_arm"]]["eligible_unmerged"] += 1
        elif int(r["uncensored_30d"]) == 1:
            bug = int(r["szz_bugfix_30d"])
            cold = int(r["is_cold_file_30d"])
            r["y_escaped_eligible_30d"] = 1
            r["Y_escaped_bug_30d"] = bug
            r["Y_escaped_cold_bug_30d"] = 1 if (bug == 1 and cold == 1) else 0
            if int(r["in_curated_6004"]) == 1:
                y_audit_counts[r["zero_inline_arm"]]["eligible_merged_u30"] += 1
        else:
            r["y_escaped_eligible_30d"] = 0
            r["Y_escaped_bug_30d"] = 0
            r["Y_escaped_cold_bug_30d"] = 0
            if int(r["in_curated_6004"]) == 1:
                y_audit_counts[r["zero_inline_arm"]]["excluded_merged_unlinked_or_censored"] += 1

    diag_summary = {
        "accessible_clones_checked": len(accessible_dirs),
        "repos_with_nonempty_git_history": len(repo_max_iso_map),
        "repos_empty_git_history": repos_empty_history,
        "merged_prs_in_accessible_repos": total_merged_in_accessible,
        "merged_prs_szz_linked": total_merged_linked,
        "merged_prs_link_rate_pct": round(100.0 * total_merged_linked / max(1, total_merged_in_accessible), 2),
        "multi_candidate_disambiguated": total_disambiguated,
        "total_uncensored_30d_merged_prs": sum(1 for r in pr_records if int(r["uncensored_30d"]) == 1),
        "total_uncensored_30d_cold_merged_prs": sum(1 for r in pr_records if int(r["is_cold_file_30d"]) == 1),
        "curated_6004_szz_linked": sum(1 for r in pr_records if int(r["in_curated_6004"]) == 1 and int(r["szz_linked"]) == 1),
        "curated_6004_szz_u30": sum(1 for r in pr_records if int(r["in_curated_6004"]) == 1 and int(r["uncensored_30d"]) == 1),
        "curated_6004_y_escaped_eligible": sum(1 for r in pr_records if int(r["in_curated_6004"]) == 1 and int(r["y_escaped_eligible_30d"]) == 1),
        "curated_6004_y_escaped_repos": len({r["repo_full_name"] for r in pr_records if int(r["in_curated_6004"]) == 1 and int(r["y_escaped_eligible_30d"]) == 1}),
        "curated_y_eligibility_audit_by_arm": {k: dict(v) for k, v in sorted(y_audit_counts.items())},
    }
    log.info(
        "Step 2 Complete: history_repos=%d | szz_linked=%d/%d (%.2f%%) | total_u30=%d (cold=%d) | "
        "curated_y_eligible=%d across %d repos",
        diag_summary["repos_with_nonempty_git_history"],
        diag_summary["merged_prs_szz_linked"],
        diag_summary["merged_prs_in_accessible_repos"],
        diag_summary["merged_prs_link_rate_pct"],
        diag_summary["total_uncensored_30d_merged_prs"],
        diag_summary["total_uncensored_30d_cold_merged_prs"],
        diag_summary["curated_6004_y_escaped_eligible"],
        diag_summary["curated_6004_y_escaped_repos"],
    )
    return diag_summary


# ---------------------------------------------------------------------------
# Step 3: Pillar 1 (Curated Y_escaped_30d & Per-PR SZZ) & Pillar 2 (1,171 Census)
# ---------------------------------------------------------------------------


def _run_curated_pretreatment_logit(
    subset: List[Dict[str, Any]],
    all_rows_for_baseline: List[Dict[str, Any]],
    baseline_col: str,
    outcome_col: str,
    treatment_specs: List[Tuple[str, Callable[[Dict[str, Any]], float]]],
    include_open_to_human: bool = False,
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
        if not include_open_to_human or (r["open_to_human_m"] not in ("", None) and float(r["open_to_human_m"]) >= 0.0)
    ]
    if len(valid) < 20:
        return {"n_obs": len(valid), "n_events": 0, "converged": False, "coefficients": []}

    agent_counts = Counter(r["agent"] for r in valid)
    top_agents = [a for a, cnt in agent_counts.most_common(5) if cnt >= 10]
    if not top_agents:
        top_agents = [a for a, _ in agent_counts.most_common(1)]
    ref_agent = top_agents[0]
    agent_dummies = top_agents[1:]

    feat_names = [nm for nm, _ in treatment_specs] + [
        "repo_loo_baseline",
        "log1p_pr_body_chars",
        "has_linked_issue",
        "has_manual_summon",
    ]
    if include_open_to_human:
        feat_names.append("log1p_open_to_human_mins")
    feat_names.extend([f"agent_{a}" for a in agent_dummies])

    X_rows: List[List[float]] = []
    y_vals: List[int] = []
    for r in valid:
        rn = r["repo_full_name"]
        n_other = repo_n[rn] - 1
        k_other = repo_sum[rn] - int(r[baseline_col])
        loo_rate = (k_other + 5.0 * glob_prior) / (n_other + 5.0)
        vec = [float(fn(r)) for _, fn in treatment_specs] + [
            float(loo_rate),
            math.log1p(max(0.0, float(r["pr_body_chars"] or 0))),
            float(r["has_linked_issue"] or 0),
            float(r["has_manual_summon"] or 0),
        ]
        if include_open_to_human:
            vec.append(math.log1p(max(0.0, float(r["open_to_human_m"]))))
        vec.extend([1.0 if r["agent"] == a else 0.0 for a in agent_dummies])
        X_rows.append(vec)
        y_vals.append(int(r[outcome_col]))

    res = fit_logistic_regression_mle(np.array(X_rows, dtype=np.float64), np.array(y_vals), feat_names)
    res["reference_agent"] = ref_agent
    res["baseline_col"] = baseline_col
    return res


def _run_curated_structural_szz_logit(
    sub_u30: List[Dict[str, Any]],
    all_u30: List[Dict[str, Any]],
    include_hotspot: bool,
) -> Dict[str, Any]:
    """Structural SZZ logistic regression on curated uncensored-30d merged PRs."""
    rk: Dict[str, int] = defaultdict(int)
    rn: Dict[str, int] = defaultdict(int)
    g_rate = sum(int(r["szz_bugfix_30d"]) for r in all_u30) / max(1, len(all_u30))
    for r in all_u30:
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
    fnames.extend(["has_test_files", "iac_boundary_touched", "repo_loo_szz30_baseline"])

    X_l: List[List[float]] = []
    y_l: List[int] = []
    for r in sub_u30:
        rep = r["repo_full_name"]
        loo = (rk[rep] - int(r["szz_bugfix_30d"]) + 5.0 * g_rate) / (rn[rep] - 1 + 5.0)
        vec = [
            1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0,
            1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0,
            1.0 if r["arrival_order"] == "2_Human_First" else 0.0,
            math.log1p(max(0, int(r["src_files_count"]))),
        ]
        if include_hotspot:
            vec.append(math.log1p(max(0, int(r["pre_pr_30d_hotspot_fixes"]))))
        vec.extend([
            float(r["has_test_files"]),
            float(r["iac_boundary_touched"]),
            float(loo),
        ])
        X_l.append(vec)
        y_l.append(int(r["szz_bugfix_30d"]))
    return fit_logistic_regression_mle(np.array(X_l, dtype=np.float64), np.array(y_l), fnames)


def run_pillar1_full_census_y_escaped(
    pr_records: List[Dict[str, Any]],
    log: Any,
) -> Dict[str, Any]:
    """Pillar 1: Full-census Simpson-proof Y_escaped_bug_30d & per-PR 30d SZZ across curated PRs."""
    log.info("=== PILLAR 1: Full-Census Simpson-Proof Y_escaped_bug_30d & Per-PR SZZ ===")
    curated = [r for r in pr_records if int(r["in_curated_6004"]) == 1]
    y_elig = [r for r in curated if int(r["y_escaped_eligible_30d"]) == 1]
    y_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in y_elig:
        y_by_repo[r["repo_full_name"]].append(r)

    arm_preds = [
        ("1_Bot_First_Pooled", lambda r: r["arrival_order"] == "1_Bot_First"),
        ("1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline"),
        ("1b_Bot_First_WithInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("2_Human_First", lambda r: r["arrival_order"] == "2_Human_First"),
        ("3_No_Tier1_Bot", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]
    y_arms: Dict[str, Any] = {}
    for arm_lbl, pred in arm_preds:
        sub = [r for r in y_elig if pred(r)]
        y_arms[arm_lbl] = {
            "n_eligible": len(sub),
            "y_escaped_all": summarize_arm_outcome(sub, "Y_escaped_bug_30d"),
            "y_escaped_cold": summarize_arm_outcome(sub, "Y_escaped_cold_bug_30d"),
        }

    contrast_defs = [
        ("Bot_First_vs_No_Tier1_Bot", lambda r: r["arrival_order"] == "1_Bot_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_ZeroInline_vs_No_Tier1_Bot", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
        ("Bot_First_ZeroInline_vs_Human_First", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["arrival_order"] == "2_Human_First"),
        ("Bot_First_ZeroInline_vs_Bot_First_WithInline", lambda r: r["zero_inline_arm"] == "1a_Bot_First_ZeroInline", lambda r: r["zero_inline_arm"] == "1b_Bot_First_WithInline"),
        ("Human_First_vs_No_Tier1_Bot", lambda r: r["arrival_order"] == "2_Human_First", lambda r: r["arrival_order"] == "3_No_Tier1_Bot"),
    ]
    y_contrasts: Dict[str, Dict[str, Any]] = {"Y_escaped_bug_30d": {}, "Y_escaped_cold_bug_30d": {}}
    for ycol in ("Y_escaped_bug_30d", "Y_escaped_cold_bug_30d"):
        for cname, t_pred, c_pred in contrast_defs:
            t_rows = [r for r in y_elig if t_pred(r)]
            c_rows = [r for r in y_elig if c_pred(r)]
            y_contrasts[ycol][cname] = compare_two_arms(
                f"{cname}_{ycol}", t_rows, c_rows, ycol, y_by_repo, t_pred, c_pred
            )

    specs_4arm = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
        ("is_bot_first_withinline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
        ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
    ]
    specs_bf_pooled = [
        ("is_bot_first", lambda r: 1.0 if r["arrival_order"] == "1_Bot_First" else 0.0),
        ("is_human_first", lambda r: 1.0 if r["arrival_order"] == "2_Human_First" else 0.0),
    ]
    specs_cohort_c = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
        ("is_bot_first_withinline", lambda r: 1.0 if r["zero_inline_arm"] == "1b_Bot_First_WithInline" else 0.0),
    ]
    specs_zi_vs_wi = [
        ("is_bot_first_zeroinline", lambda r: 1.0 if r["zero_inline_arm"] == "1a_Bot_First_ZeroInline" else 0.0),
    ]

    y_cohort_c = [r for r in y_elig if r["arrival_order"] in ("1_Bot_First", "2_Human_First")]
    y_bf_only = [r for r in y_elig if r["arrival_order"] == "1_Bot_First"]

    y_regressions = {
        "y_escaped_all_4arm_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            y_elig, y_elig, "Y_escaped_bug_30d", "Y_escaped_bug_30d", specs_4arm, include_open_to_human=False
        ),
        "y_escaped_all_bf_pooled_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            y_elig, y_elig, "Y_escaped_bug_30d", "Y_escaped_bug_30d", specs_bf_pooled, include_open_to_human=False
        ),
        "y_escaped_all_cohort_c_ref_human_first": _run_curated_pretreatment_logit(
            y_cohort_c, y_elig, "Y_escaped_bug_30d", "Y_escaped_bug_30d", specs_cohort_c, include_open_to_human=False
        ),
        "y_escaped_all_bf_only_zeroinline_vs_withinline": _run_curated_pretreatment_logit(
            y_bf_only, y_elig, "Y_escaped_bug_30d", "Y_escaped_bug_30d", specs_zi_vs_wi, include_open_to_human=False
        ),
        "y_escaped_all_4arm_with_open_to_human_sensitivity": _run_curated_pretreatment_logit(
            y_elig, y_elig, "Y_escaped_bug_30d", "Y_escaped_bug_30d", specs_4arm, include_open_to_human=True
        ),
        "y_escaped_cold_4arm_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            y_elig, y_elig, "Y_escaped_cold_bug_30d", "Y_escaped_cold_bug_30d", specs_4arm, include_open_to_human=False
        ),
        "y_escaped_cold_bf_pooled_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            y_elig, y_elig, "Y_escaped_cold_bug_30d", "Y_escaped_cold_bug_30d", specs_bf_pooled, include_open_to_human=False
        ),
        "y_escaped_cold_cohort_c_ref_human_first": _run_curated_pretreatment_logit(
            y_cohort_c, y_elig, "Y_escaped_cold_bug_30d", "Y_escaped_cold_bug_30d", specs_cohort_c, include_open_to_human=False
        ),
        "y_escaped_cold_bf_only_zeroinline_vs_withinline": _run_curated_pretreatment_logit(
            y_bf_only, y_elig, "Y_escaped_cold_bug_30d", "Y_escaped_cold_bug_30d", specs_zi_vs_wi, include_open_to_human=False
        ),
    }

    # Per-merged-PR 30d SZZ by arrival arm (uncensored_30d == 1 curated PRs)
    cur_u30 = [r for r in curated if int(r["is_merged"]) == 1 and int(r["uncensored_30d"]) == 1]
    cur_u30_cold = [r for r in cur_u30 if int(r["is_cold_file_30d"]) == 1]
    u30_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    u30_cold_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in cur_u30:
        u30_by_repo[r["repo_full_name"]].append(r)
        if int(r["is_cold_file_30d"]) == 1:
            u30_cold_by_repo[r["repo_full_name"]].append(r)

    szz_arms: Dict[str, Any] = {}
    for arm_lbl, pred in arm_preds:
        grp_all = [r for r in cur_u30 if pred(r)]
        grp_cold = [r for r in grp_all if int(r["is_cold_file_30d"]) == 1]
        szz_arms[arm_lbl] = {
            "n_u30": len(grp_all),
            "all_files": summarize_arm_outcome(grp_all, "szz_bugfix_30d"),
            "cold_n_u30": len(grp_cold),
            "cold_files": summarize_arm_outcome(grp_cold, "szz_bugfix_30d"),
            "reverted_30d": summarize_arm_outcome(grp_all, "reverted_30d"),
        }

    szz_contrasts: Dict[str, Dict[str, Any]] = {"all_files": {}, "cold_files": {}}
    for cname, t_pred, c_pred in contrast_defs:
        szz_contrasts["all_files"][cname] = compare_two_arms(
            f"SZZ30_{cname}_All",
            [r for r in cur_u30 if t_pred(r)],
            [r for r in cur_u30 if c_pred(r)],
            "szz_bugfix_30d",
            u30_by_repo,
            t_pred,
            c_pred,
        )
        szz_contrasts["cold_files"][cname] = compare_two_arms(
            f"SZZ30_{cname}_Cold",
            [r for r in cur_u30_cold if t_pred(r)],
            [r for r in cur_u30_cold if c_pred(r)],
            "szz_bugfix_30d",
            u30_cold_by_repo,
            t_pred,
            c_pred,
        )

    szz_regressions = {
        "pretreatment_all_files_4arm_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            cur_u30, cur_u30, "szz_bugfix_30d", "szz_bugfix_30d", specs_4arm, include_open_to_human=False
        ),
        "pretreatment_all_files_bf_pooled_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            cur_u30, cur_u30, "szz_bugfix_30d", "szz_bugfix_30d", specs_bf_pooled, include_open_to_human=False
        ),
        "pretreatment_cold_files_4arm_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            cur_u30_cold, cur_u30_cold, "szz_bugfix_30d", "szz_bugfix_30d", specs_4arm, include_open_to_human=False
        ),
        "pretreatment_cold_files_bf_pooled_ref_no_tier1_bot": _run_curated_pretreatment_logit(
            cur_u30_cold, cur_u30_cold, "szz_bugfix_30d", "szz_bugfix_30d", specs_bf_pooled, include_open_to_human=False
        ),
        "structural_all_files_4arm_ref_no_tier1_bot": _run_curated_structural_szz_logit(cur_u30, cur_u30, include_hotspot=True),
        "structural_cold_files_4arm_ref_no_tier1_bot": _run_curated_structural_szz_logit(cur_u30_cold, cur_u30_cold, include_hotspot=False),
    }

    bf_nb = y_contrasts["Y_escaped_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]
    zi_nb = y_contrasts["Y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]
    bf_nb_c = y_contrasts["Y_escaped_cold_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]
    log.info(
        "Pillar 1 Complete: Y_escaped_30d eligible=%d (%d repos) | BF vs NoBot All OR_MH=%.4f (RD=%+.2f pp, p=%.3e) | "
        "ZI vs NoBot All OR_MH=%.4f (RD=%+.2f pp, p=%.3e) | BF vs NoBot Cold OR_MH=%.4f (RD=%+.2f pp, p=%.3e) | Curated SZZ u30=%d",
        len(y_elig),
        len(y_by_repo),
        bf_nb["or_mh"] or 0.0, bf_nb["rd_mh_pp"] or 0.0, bf_nb["p_value"],
        zi_nb["or_mh"] or 0.0, zi_nb["rd_mh_pp"] or 0.0, zi_nb["p_value"],
        bf_nb_c["or_mh"] or 0.0, bf_nb_c["rd_mh_pp"] or 0.0, bf_nb_c["p_value"],
        len(cur_u30),
    )

    return {
        "curated_total_prs": len(curated),
        "y_escaped_eligible_prs": len(y_elig),
        "y_escaped_eligible_repos": len(y_by_repo),
        "y_escaped_arms": y_arms,
        "y_escaped_within_repo_contrasts": y_contrasts,
        "y_escaped_pretreatment_regressions": y_regressions,
        "per_merged_pr_szz30_u30_n": len(cur_u30),
        "per_merged_pr_szz30_cold_u30_n": len(cur_u30_cold),
        "per_merged_pr_szz30_arms": szz_arms,
        "per_merged_pr_szz30_contrasts": szz_contrasts,
        "per_merged_pr_szz30_regressions": szz_regressions,
    }


def run_pillar2_double_simpson_replication(
    pr_records: List[Dict[str, Any]],
    log: Any,
) -> Dict[str, Any]:
    """
    Pillar 2: Full-census Double Simpson's Paradox replication across all uncensored-30d
    merged PRs in the 1,171 reviewed AIDev repositories.
    """
    log.info("=== PILLAR 2: Full-Census Double Simpson's Paradox Replication (All 1,171 Repos) ===")
    target_arms = (
        "Agent+HumanOnly",
        "Agent+SilentOrSelfMerge",
        "Agent+ProseBot+Human",
        "Agent+BotOnly",
        "Human_Baseline",
    )
    all_u30_raw = [r for r in pr_records if int(r["is_merged"]) == 1 and int(r["uncensored_30d"]) == 1]
    sast_u30 = [r for r in all_u30_raw if r["review_arm"] == "Agent+DeterministicSAST"]
    u30 = [r for r in all_u30_raw if r["review_arm"] in target_arms]
    u30_cold = [r for r in u30 if int(r["pre_pr_30d_hotspot_fixes"]) == 0]

    def _summarize_p2_arm(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        cold = [x for x in items if int(x["pre_pr_30d_hotspot_fixes"]) == 0]
        n = len(items)
        k30 = sum(int(x["szz_bugfix_30d"]) for x in items)
        k14 = sum(int(x["szz_bugfix_14d"]) for x in items)
        r30 = sum(int(x["reverted_30d"]) for x in items)
        nc = len(cold)
        kc30 = sum(int(x["szz_bugfix_30d"]) for x in cold)
        lo_a, hi_a = wilson_ci(k30, n)
        lo_c, hi_c = wilson_ci(kc30, nc)
        return {
            "n_u30": n,
            "n_repos": len({x["repo_full_name"] for x in items}),
            "szz_14d_k": k14,
            "szz_14d_pct": round(100.0 * k14 / n, 2) if n else 0.0,
            "szz_30d_k": k30,
            "szz_30d_pct": round(100.0 * k30 / n, 2) if n else 0.0,
            "szz_30d_ci95": [round(100.0 * lo_a, 2), round(100.0 * hi_a, 2)],
            "reverted_30d_k": r30,
            "reverted_30d_pct": round(100.0 * r30 / n, 2) if n else 0.0,
            "cold_n_u30": nc,
            "cold_szz_30d_k": kc30,
            "cold_szz_30d_pct": round(100.0 * kc30 / nc, 2) if nc else 0.0,
            "cold_szz_30d_ci95": [round(100.0 * lo_c, 2), round(100.0 * hi_c, 2)],
            "mean_src_files": round(sum(int(x["src_files_count"]) for x in items) / n, 2) if n else 0.0,
            "mean_pre_30d_hotspots": round(sum(int(x["pre_pr_30d_hotspot_fixes"]) for x in items) / n, 3) if n else 0.0,
        }

    arm_summaries = {arm: _summarize_p2_arm([x for x in u30 if x["review_arm"] == arm]) for arm in target_arms}
    if sast_u30:
        arm_summaries["Agent+DeterministicSAST_excluded_from_5arm"] = _summarize_p2_arm(sast_u30)

    # Leave-one-out repo baseline SZZ rate across u30
    repo_k: Dict[str, int] = defaultdict(int)
    repo_n: Dict[str, int] = defaultdict(int)
    glob_rate = sum(int(x["szz_bugfix_30d"]) for x in u30) / max(1, len(u30))
    for x in u30:
        repo_k[x["repo_full_name"]] += int(x["szz_bugfix_30d"])
        repo_n[x["repo_full_name"]] += 1

    # Reference arm = Agent+HumanOnly
    feat_names = [
        "arm_Agent_SilentOrSelfMerge",
        "arm_Agent_ProseBot_Human",
        "arm_Agent_BotOnly",
        "arm_Human_Baseline",
        "repo_loo_szz30_baseline",
        "log1p_src_files_count",
        "log1p_pre_pr_30d_hotspot_fixes",
        "has_test_files",
        "iac_boundary_touched",
    ]
    X_list: List[List[float]] = []
    y_szz: List[int] = []
    t_cox: List[float] = []
    e_cox: List[int] = []
    cold_indices: List[int] = []

    for idx, x in enumerate(u30):
        rn = x["repo_full_name"]
        loo = (repo_k[rn] - int(x["szz_bugfix_30d"]) + 5.0 * glob_rate) / (repo_n[rn] - 1 + 5.0)
        X_list.append([
            1.0 if x["review_arm"] == "Agent+SilentOrSelfMerge" else 0.0,
            1.0 if x["review_arm"] == "Agent+ProseBot+Human" else 0.0,
            1.0 if x["review_arm"] == "Agent+BotOnly" else 0.0,
            1.0 if x["review_arm"] == "Human_Baseline" else 0.0,
            float(loo),
            math.log1p(max(0, int(x["src_files_count"]))),
            math.log1p(max(0, int(x["pre_pr_30d_hotspot_fixes"]))),
            float(x["has_test_files"]),
            float(x["iac_boundary_touched"]),
        ])
        szz_val = int(x["szz_bugfix_30d"])
        y_szz.append(szz_val)
        d_fix = x["days_to_first_szz_fix"]
        if szz_val == 1 and d_fix not in (None, "") and 0.0 <= float(d_fix) <= 30.0:
            t_cox.append(max(0.01, float(d_fix)))
            e_cox.append(1)
        else:
            t_cox.append(30.0)
            e_cox.append(0)
        if int(x["pre_pr_30d_hotspot_fixes"]) == 0:
            cold_indices.append(idx)

    X_arr = np.array(X_list, dtype=np.float64)
    y_arr = np.array(y_szz, dtype=np.int64)
    logit_all = fit_logistic_regression_mle(X_arr, y_arr, feat_names)
    cox_all = fit_cox_ph_mle(np.array(t_cox, dtype=np.float64), np.array(e_cox, dtype=np.float64), X_arr, feat_names)

    # Cold-file regression (recomputing cold-file LOO baseline across u30_cold for clean separation)
    cold_rk: Dict[str, int] = defaultdict(int)
    cold_rn: Dict[str, int] = defaultdict(int)
    cold_glob = sum(int(x["szz_bugfix_30d"]) for x in u30_cold) / max(1, len(u30_cold))
    for x in u30_cold:
        cold_rk[x["repo_full_name"]] += int(x["szz_bugfix_30d"])
        cold_rn[x["repo_full_name"]] += 1

    cold_feat_names = [fn for fn in feat_names if fn != "log1p_pre_pr_30d_hotspot_fixes"]
    X_cold_list: List[List[float]] = []
    y_cold_list: List[int] = []
    t_cold_cox: List[float] = []
    e_cold_cox: List[int] = []
    for x in u30_cold:
        rn = x["repo_full_name"]
        loo_c = (cold_rk[rn] - int(x["szz_bugfix_30d"]) + 5.0 * cold_glob) / (cold_rn[rn] - 1 + 5.0)
        X_cold_list.append([
            1.0 if x["review_arm"] == "Agent+SilentOrSelfMerge" else 0.0,
            1.0 if x["review_arm"] == "Agent+ProseBot+Human" else 0.0,
            1.0 if x["review_arm"] == "Agent+BotOnly" else 0.0,
            1.0 if x["review_arm"] == "Human_Baseline" else 0.0,
            float(loo_c),
            math.log1p(max(0, int(x["src_files_count"]))),
            float(x["has_test_files"]),
            float(x["iac_boundary_touched"]),
        ])
        sv = int(x["szz_bugfix_30d"])
        y_cold_list.append(sv)
        d_fix = x["days_to_first_szz_fix"]
        if sv == 1 and d_fix not in (None, "") and 0.0 <= float(d_fix) <= 30.0:
            t_cold_cox.append(max(0.01, float(d_fix)))
            e_cold_cox.append(1)
        else:
            t_cold_cox.append(30.0)
            e_cold_cox.append(0)

    X_cold_arr = np.array(X_cold_list, dtype=np.float64)
    logit_cold = fit_logistic_regression_mle(X_cold_arr, np.array(y_cold_list, dtype=np.int64), cold_feat_names)
    cox_cold = fit_cox_ph_mle(np.array(t_cold_cox, dtype=np.float64), np.array(e_cold_cox, dtype=np.float64), X_cold_arr, cold_feat_names)

    # Within-repo Mantel-Haenszel contrasts (OR_MH, RD_MH, CMH p)
    u30_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    u30_cold_by_repo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for x in u30:
        u30_by_repo[x["repo_full_name"]].append(x)
        if int(x["pre_pr_30d_hotspot_fixes"]) == 0:
            u30_cold_by_repo[x["repo_full_name"]].append(x)

    mh_contrasts_all: Dict[str, Any] = {}
    mh_contrasts_cold: Dict[str, Any] = {}
    for cname, t_arm, c_arm in [
        ("SilentOrSelfMerge_vs_HumanOnly", "Agent+SilentOrSelfMerge", "Agent+HumanOnly"),
        ("ProseBot_Human_vs_HumanOnly", "Agent+ProseBot+Human", "Agent+HumanOnly"),
        ("Human_Baseline_vs_HumanOnly", "Human_Baseline", "Agent+HumanOnly"),
        ("BotOnly_vs_HumanOnly", "Agent+BotOnly", "Agent+HumanOnly"),
        ("SilentOrSelfMerge_vs_Human_Baseline", "Agent+SilentOrSelfMerge", "Human_Baseline"),
    ]:
        mh_contrasts_all[cname] = compare_two_arms(
            f"P2_{cname}_All",
            [x for x in u30 if x["review_arm"] == t_arm],
            [x for x in u30 if x["review_arm"] == c_arm],
            "szz_bugfix_30d",
            u30_by_repo,
            lambda x, ta=t_arm: x["review_arm"] == ta,
            lambda x, ca=c_arm: x["review_arm"] == ca,
        )
        mh_contrasts_cold[cname] = compare_two_arms(
            f"P2_{cname}_Cold",
            [x for x in u30_cold if x["review_arm"] == t_arm],
            [x for x in u30_cold if x["review_arm"] == c_arm],
            "szz_bugfix_30d",
            u30_cold_by_repo,
            lambda x, ta=t_arm: x["review_arm"] == ta,
            lambda x, ca=c_arm: x["review_arm"] == ca,
        )

    # Size-stratified within-repo MH (1-2, 3-5, 6+ source files): SilentOrSelfMerge vs HumanOnly
    mh_by_size: Dict[str, Any] = {}
    for slabel, lo_f, hi_f in [("small_1_2_files", 1, 2), ("med_3_5_files", 3, 5), ("large_6plus_files", 6, 999999)]:
        mh_by_size[slabel] = {
            "all_files": compute_within_repo_mh(
                u30_by_repo,
                lambda x, l=lo_f, h=hi_f: x["review_arm"] == "Agent+SilentOrSelfMerge" and l <= int(x["src_files_count"]) <= h,
                lambda x, l=lo_f, h=hi_f: x["review_arm"] == "Agent+HumanOnly" and l <= int(x["src_files_count"]) <= h,
                "szz_bugfix_30d",
            ),
            "cold_files": compute_within_repo_mh(
                u30_cold_by_repo,
                lambda x, l=lo_f, h=hi_f: x["review_arm"] == "Agent+SilentOrSelfMerge" and l <= int(x["src_files_count"]) <= h,
                lambda x, l=lo_f, h=hi_f: x["review_arm"] == "Agent+HumanOnly" and l <= int(x["src_files_count"]) <= h,
                "szz_bugfix_30d",
            ),
        }

    c_sil_all = _find_coef(logit_all, "arm_Agent_SilentOrSelfMerge")
    c_sil_cold = _find_coef(logit_cold, "arm_Agent_SilentOrSelfMerge")
    c_sil_cox = _find_coef(cox_all, "arm_Agent_SilentOrSelfMerge")
    mh_sh = mh_contrasts_all["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]
    log.info(
        "Pillar 2 Complete: u30 N=%d (%d repos) | Cold N=%d | Logit Silent OR=%.4f (p=%.3e) | "
        "Cold Logit Silent OR=%.4f (p=%.3e) | Cox Silent HR=%.4f (p=%.3e) | MH Silent vs HumanOnly OR=%.4f (p=%.3e, %d repos)",
        len(u30), len(u30_by_repo), len(u30_cold),
        c_sil_all.get("odds_ratio", 0.0), c_sil_all.get("p_value", 1.0),
        c_sil_cold.get("odds_ratio", 0.0), c_sil_cold.get("p_value", 1.0),
        c_sil_cox.get("hazard_ratio", 0.0), c_sil_cox.get("p_value", 1.0),
        mh_sh.get("or_mh") or 0.0, mh_sh.get("p_value", 1.0), mh_sh.get("matched_strata", 0),
    )

    return {
        "n_u30_5arm_regression_sample": len(u30),
        "n_u30_cold_5arm_sample": len(u30_cold),
        "n_u30_repos_represented": len(u30_by_repo),
        "n_u30_sast_excluded_from_5arm": len(sast_u30),
        "reference_arm": "Agent+HumanOnly",
        "arm_summaries": arm_summaries,
        "multivariable_logistic_szz30_all": logit_all,
        "multivariable_logistic_szz30_cold": logit_cold,
        "cox_ph_szz30_all": cox_all,
        "cox_ph_szz30_cold": cox_cold,
        "within_repo_mh_contrasts_all": mh_contrasts_all,
        "within_repo_mh_contrasts_cold": mh_contrasts_cold,
        "within_repo_mh_silent_vs_human_by_size": mh_by_size,
    }


# ---------------------------------------------------------------------------
# Markdown Report Renderer & Entrypoint
# ---------------------------------------------------------------------------


def _render_report(res: Dict[str, Any]) -> str:
    fm = yaml_frontmatter(
        title="Track 1 Pipeline 19A Full-Census Bare-Git SZZ & Causal Escape Verification (1,171 Repos)",
        intent="Reports the isolated bare-git census cloning of all missing reviewed AIDev repositories (1,171 target), full-census revert-safe 14d/30d SZZ extraction, Simpson-proof Y_escaped_bug_30d causal escape tests, and full-census Double Simpson's Paradox replication with BH-FDR.",
        doc_type="study-protocol",
        status="active",
        skills=["empirical-methodologist", "skeptic-architect"],
    )
    s1 = res["step1_isolated_cloning"]
    s2 = res["step2_census_szz_summary"]
    p1 = res["pillar1_curated_y_escaped_and_szz"]
    p2 = res["pillar2_double_simpson_replication"]

    lines = [
        fm,
        "# Track 1 — Full-Census 1,171-Repo Bare-Git SZZ & Causal Escape Report (`p19a`)",
        "",
        f"**Generated UTC:** `{res['generated_at_utc']}`  ",
        "**Script:** `src/pipelines/p19a_track1_1171_reviewed_census_szz.py` (Zero Fabrication · Zero API Keys · Strict Read-Only `scratch/git_clones/`)",
        "",
        "---",
        "",
        "## 1. Step 1 — Isolated Bare-Git Census Cloning (`1,171` Target Reviewed `AIDev` Repos)",
        f"- **Target Reviewed Repos:** `{s1['target_repos_total']:,}` (`214` shared multi-arm contrast repos, of which `{s1['shared_contrast_repos_missing_target']}` were uncached).",
        f"- **Already Cached (Read-Only `scratch/git_clones/`):** `{s1['already_cached_ro']:,}` (shared contrast cached: `{s1['shared_contrast_repos_already_cached_ro']}`).",
        f"- **Newly Cloned (`scratch/git_clones_track1_expansion/`):** `{s1['newly_cloned_ok']:,}` (plus `{s1['already_in_expansion']}` already present in expansion dir).",
        f"- **Total Accessible Bare Clones:** **`{s1['total_accessible_clones']:,} / {s1['target_repos_total']:,}` ({s1['accessible_coverage_pct']}%)**; shared contrast repos accessible: **`{s1['shared_contrast_repos_accessible']} / {s1['shared_contrast_repos_target']}` ({s1['shared_contrast_coverage_pct']}%)**.",
        f"- **Inaccessible / Deleted / Private Failures:** `{s1['clone_failed_inaccessible']}` (`{s1['failure_categories']}`).",
        "",
        "---",
        "",
        "## 2. Step 2 — Full-Census Bare-Git SZZ Coverage Across `1,171` Repos",
        f"- **PR Universe Loaded:** `{res['pr_universe_meta']['curated_6004_carried']:,}` curated reviewed PRs + `{res['pr_universe_meta']['agent_merged_in_1171_repos']:,}` total agent merged PRs + `{res['pr_universe_meta']['human_merged_dedup_in_1171_repos']:,}` deduplicated `Human_Baseline` merged PRs (`{res['pr_universe_meta']['human_ai_overlap_excluded']}` AI/human `(repo, PR)` duplicates excluded from `human_pull_request.parquet`).",
        f"- **Bare-Git SZZ Linking:** `{s2['merged_prs_szz_linked']:,} / {s2['merged_prs_in_accessible_repos']:,}` merged PRs in accessible repos linked (`{s2['merged_prs_link_rate_pct']}%`); total `uncensored_30d == 1` PRs = **`{s2['total_uncensored_30d_merged_prs']:,}`** (Cold-Files: **`{s2['total_uncensored_30d_cold_merged_prs']:,}`**).",
        "",
        "---",
        "",
        "## 3. Pillar 1 — Full-Census Simpson-Proof `Y_escaped_bug_30d` (`N = {:,}` Eligible PRs Across `{}` Repos)".format(
            p1["y_escaped_eligible_prs"], p1["y_escaped_eligible_repos"]
        ),
        "",
        "| Arrival / ZeroInline Arm | Eligible `N` | `Y_escaped_all` (`k/n`, `%` `[95% CI]`) | `Y_escaped_cold` (`k/n`, `%` `[95% CI]`) |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for arm_k in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "1_Bot_First_Pooled", "2_Human_First", "3_No_Tier1_Bot"):
        a = p1["y_escaped_arms"][arm_k]
        ya, yc = a["y_escaped_all"], a["y_escaped_cold"]
        lines.append(
            f"| `{arm_k}` | `{a['n_eligible']:,}` | `{ya['k']}/{ya['n']}` (**{ya['pct']}%** `{ya['ci95']}`) "
            f"| `{yc['k']}/{yc['n']}` (**{yc['pct']}%** `{yc['ci95']}`) |"
        )

    lines.extend([
        "",
        "| Contrast | Outcome | Treat `%` | Ctrl `%` | Within-Repo `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` (Repos, CMH $p$) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ])
    for ycol in ("Y_escaped_bug_30d", "Y_escaped_cold_bug_30d"):
        for cname, cobj in p1["y_escaped_within_repo_contrasts"][ycol].items():
            mh = cobj["within_repo_mh"]
            or_s = f"`{mh['or_mh']}` `[{mh['ci95_low']}, {mh['ci95_high']}]`" if mh["or_mh"] is not None else "N/A"
            rd_s = (
                f"`{mh['rd_mh_pp']:+.2f} pp` `[{mh['rd_ci95_low_pp']:+.2f}, {mh['rd_ci95_high_pp']:+.2f}]` (`{mh['matched_strata']}`r, `p={mh['p_value']:.3e}`)"
                if mh["rd_mh_pp"] is not None else "N/A"
            )
            lines.append(
                f"| `{cname}` | `{ycol}` | `{mh['treat_pct']}%` (`{mh['treat_k']}/{mh['treat_n']}`) "
                f"| `{mh['ctrl_pct']}%` (`{mh['ctrl_k']}/{mh['ctrl_n']}`) | {or_s} | {rd_s} |"
            )

    yreg_all = p1["y_escaped_pretreatment_regressions"]["y_escaped_all_4arm_ref_no_tier1_bot"]
    yreg_cold = p1["y_escaped_pretreatment_regressions"]["y_escaped_cold_4arm_ref_no_tier1_bot"]
    yreg_bf = p1["y_escaped_pretreatment_regressions"]["y_escaped_all_bf_pooled_ref_no_tier1_bot"]
    lines.extend([
        "",
        f"- **Pre-Treatment Logit `Y_escaped_bug_30d` (`N = {yreg_all['n_obs']:,}`):** `Bot_First` (pooled) **`OR = {_find_coef(yreg_bf, 'is_bot_first').get('odds_ratio')}`** (`p = {_find_coef(yreg_bf, 'is_bot_first').get('p_value', 1.0):.3e}`); `ZeroInline` **`OR = {_find_coef(yreg_all, 'is_bot_first_zeroinline').get('odds_ratio')}`** (`p = {_find_coef(yreg_all, 'is_bot_first_zeroinline').get('p_value', 1.0):.3e}`), `WithInline` **`OR = {_find_coef(yreg_all, 'is_bot_first_withinline').get('odds_ratio')}`** (`p = {_find_coef(yreg_all, 'is_bot_first_withinline').get('p_value', 1.0):.3e}`), `Human_First` `OR = {_find_coef(yreg_all, 'is_human_first').get('odds_ratio')}` (`p = {_find_coef(yreg_all, 'is_human_first').get('p_value', 1.0):.3f}`).",
        f"- **Pre-Treatment Logit `Y_escaped_cold_bug_30d` (`N = {yreg_cold['n_obs']:,}`):** `ZeroInline` **`OR = {_find_coef(yreg_cold, 'is_bot_first_zeroinline').get('odds_ratio')}`** (`p = {_find_coef(yreg_cold, 'is_bot_first_zeroinline').get('p_value', 1.0):.3e}`), `WithInline` `OR = {_find_coef(yreg_cold, 'is_bot_first_withinline').get('odds_ratio')}` (`p = {_find_coef(yreg_cold, 'is_bot_first_withinline').get('p_value', 1.0):.3e}`).",
        "",
        f"### Per-Merged-PR 30d SZZ by Arrival Arm (`N = {p1['per_merged_pr_szz30_u30_n']:,}` Curated `u30` Merged PRs)",
        "",
        "| Arrival Arm | `u30 N` | 30d SZZ (`k/n`, `%` `[95% CI]`) | Cold `u30 N` | Cold 30d SZZ (`k/n`, `%` `[95% CI]`) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for arm_k in ("1a_Bot_First_ZeroInline", "1b_Bot_First_WithInline", "1_Bot_First_Pooled", "2_Human_First", "3_No_Tier1_Bot"):
        sa = p1["per_merged_pr_szz30_arms"][arm_k]
        af, cf = sa["all_files"], sa["cold_files"]
        lines.append(
            f"| `{arm_k}` | `{sa['n_u30']:,}` | `{af['k']}/{af['n']}` (**{af['pct']}%** `{af['ci95']}`) "
            f"| `{sa['cold_n_u30']:,}` | `{cf['k']}/{cf['n']}` (**{cf['pct']}%** `{cf['ci95']}`) |"
        )

    lines.extend([
        "",
        "---",
        "",
        f"## 4. Pillar 2 — Full-Census Double Simpson's Paradox Replication (`N = {p2['n_u30_5arm_regression_sample']:,}` `u30` PRs Across `{p2['n_u30_repos_represented']:,}` Repos)",
        "",
        "| Review Arm | `u30 N` (`Repos`) | 14d SZZ % | 30d SZZ % `[95% CI]` | Cold `u30 N` | Cold 30d SZZ % `[95% CI]` | Mean Files | Mean Pre-30d Hotspots |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for arm in ("Agent+HumanOnly", "Agent+SilentOrSelfMerge", "Agent+ProseBot+Human", "Agent+BotOnly", "Human_Baseline"):
        a = p2["arm_summaries"][arm]
        lines.append(
            f"| `{arm}` | `{a['n_u30']:,}` (`{a['n_repos']}`) | `{a['szz_14d_pct']}%` | **`{a['szz_30d_pct']}%`** `{a['szz_30d_ci95']}` "
            f"| `{a['cold_n_u30']:,}` | **`{a['cold_szz_30d_pct']}%`** `{a['cold_szz_30d_ci95']}` | `{a['mean_src_files']}` | `{a['mean_pre_30d_hotspots']}` |"
        )

    lines.extend([
        "",
        "### Multivariable MLE Logistic & Cox PH Regressions (Reference: `Agent+HumanOnly`)",
        "",
        "| Model | `N` (`Events`) | `Agent+SilentOrSelfMerge` `[95% CI]` ($p$) | `Agent+ProseBot+Human` `[95% CI]` ($p$) | `Human_Baseline` `[95% CI]` ($p$) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for lbl, mdl, rk, lo_k, hi_k in [
        ("Logistic `szz_bugfix_30d` (All)", p2["multivariable_logistic_szz30_all"], "odds_ratio", "or_ci95_low", "or_ci95_high"),
        ("Logistic `szz_bugfix_30d` (Cold)", p2["multivariable_logistic_szz30_cold"], "odds_ratio", "or_ci95_low", "or_ci95_high"),
        ("Cox PH `days_to_first_szz_fix` (All)", p2["cox_ph_szz30_all"], "hazard_ratio", "hr_ci95_low", "hr_ci95_high"),
        ("Cox PH `days_to_first_szz_fix` (Cold)", p2["cox_ph_szz30_cold"], "hazard_ratio", "hr_ci95_low", "hr_ci95_high"),
    ]:
        cs = _find_coef(mdl, "arm_Agent_SilentOrSelfMerge")
        cp = _find_coef(mdl, "arm_Agent_ProseBot_Human")
        ch = _find_coef(mdl, "arm_Human_Baseline")
        lines.append(
            f"| {lbl} | `{mdl['n_obs']:,}` (`{mdl['n_events']:,}`) "
            f"| **`{cs[rk]}`** `[{cs[lo_k]}, {cs[hi_k]}]` (`p={cs['p_value']:.2e}`) "
            f"| `{cp[rk]}` `[{cp[lo_k]}, {cp[hi_k]}]` (`p={cp['p_value']:.3f}`) "
            f"| `{ch[rk]}` `[{ch[lo_k]}, {ch[hi_k]}]` (`p={ch['p_value']:.3f}`) |"
        )

    lines.extend([
        "",
        "### Within-Repo Mantel-Haenszel & Size-Stratified Checks (`Agent+SilentOrSelfMerge` vs `Agent+HumanOnly`)",
        "",
        "| Stratum | `OR_MH` `[95% CI]` | `RD_MH` `[95% CI]` | Shared Repos | CMH $p$ |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for lbl, mh in [
        ("All Files (Within-Repo)", p2["within_repo_mh_contrasts_all"]["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]),
        ("Cold Files (Within-Repo)", p2["within_repo_mh_contrasts_cold"]["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]),
        ("Size 1-2 Files (All)", p2["within_repo_mh_silent_vs_human_by_size"]["small_1_2_files"]["all_files"]),
        ("Size 3-5 Files (All)", p2["within_repo_mh_silent_vs_human_by_size"]["med_3_5_files"]["all_files"]),
        ("Size 6+ Files (All)", p2["within_repo_mh_silent_vs_human_by_size"]["large_6plus_files"]["all_files"]),
        ("Size 1-2 Files (Cold)", p2["within_repo_mh_silent_vs_human_by_size"]["small_1_2_files"]["cold_files"]),
        ("Size 3-5 Files (Cold)", p2["within_repo_mh_silent_vs_human_by_size"]["med_3_5_files"]["cold_files"]),
        ("Size 6+ Files (Cold)", p2["within_repo_mh_silent_vs_human_by_size"]["large_6plus_files"]["cold_files"]),
    ]:
        or_s = f"`{mh['or_mh']}` `[{mh['ci95_low']}, {mh['ci95_high']}]`" if mh["or_mh"] is not None else "N/A"
        rd_s = f"`{mh['rd_mh_pp']:+.2f} pp` `[{mh['rd_ci95_low_pp']:+.2f}, {mh['rd_ci95_high_pp']:+.2f}]`" if mh["rd_mh_pp"] is not None else "N/A"
        lines.append(f"| {lbl} | {or_s} | {rd_s} | `{mh['matched_strata']}` | `{mh['p_value']:.3e}` |")

    lines.extend([
        "",
        "---",
        "",
        "## 5. Benjamini-Hochberg FDR Adjusted Confirmatory Tests",
        "",
        "| Hypothesis Test | Raw $p$ | BH-FDR $q$ | Significant ($q < 0.05$) |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for item in res["bh_fdr_adjusted_tests"]:
        lines.append(f"| `{item['test']}` | `{item['raw_p']:.3e}` | `{item['bh_q']:.3e}` | `{item['significant_q_lt_0_05']}` |")

    return "\n".join(lines) + "\n"


def run_p19a(paths: Optional[PathConfig] = None) -> Dict[str, Any]:
    paths = paths or get_paths()
    paths.ensure_dirs()
    log, ts_log = setup_verbose_logger(
        "p19a_track1_1171_reviewed_census_szz",
        paths.logs_dir,
        cumulative_filename="pr_analysis_execution.log",
    )
    log.info("Starting Pipeline 19A (Track 1 Full-Census 1,171-Repo SZZ & Causal Escape) (log=%s)", ts_log)

    ro_clones_dir = paths.clones_dir
    expansion_clones_dir = paths.scratch_dir / "git_clones_track1_expansion"

    curated_rows, target_repos, shared_contrast_repos = _load_curated_ledger_and_repos(paths, log)
    step1 = run_step1_isolated_census_clones(
        target_repos=target_repos,
        shared_contrast_repos=shared_contrast_repos,
        ro_clones_dir=ro_clones_dir,
        expansion_clones_dir=expansion_clones_dir,
        log=log,
        max_workers=12,
        timeout_s=90,
    )

    con = duckdb.connect()
    pr_records, universe_meta = _load_1171_pr_universe(con, paths, curated_rows, target_repos, log)
    step2 = run_step2_census_szz(
        pr_records=pr_records,
        target_repos=target_repos,
        ro_clones_dir=ro_clones_dir,
        expansion_clones_dir=expansion_clones_dir,
        log=log,
        max_workers=8,
    )

    # Export full traceable CSV ledger
    csv_cols = [
        "pr_url", "pr_id", "repo_full_name", "pr_number", "author_type", "agent",
        "review_arm", "in_curated_6004", "arrival_order", "zero_inline_arm",
        "first_bot_login", "is_merged", "pr_created_at", "merged_at", "repo_max_commit_utc",
        "calendar_eligible_30d", "szz_linked", "uncensored_14d", "uncensored_30d",
        "szz_bugfix_14d", "szz_bugfix_30d", "reverted_14d", "reverted_30d",
        "pre_pr_14d_hotspot_fixes", "pre_pr_30d_hotspot_fixes", "pre_pr_30d_hotspot_commits",
        "is_cold_file_30d", "days_to_first_szz_fix", "days_to_first_revert",
        "src_files_count", "has_test_files", "iac_boundary_touched",
        "y_escaped_eligible_30d", "Y_escaped_bug_30d", "Y_escaped_cold_bug_30d",
        "first_rev_cr", "any_cr", "has_manual_summon", "has_linked_issue",
        "pr_body_chars", "open_to_human_m", "merge_commit_sha", "fixing_commit_shas",
    ]
    pr_records_sorted = sorted(pr_records, key=lambda r: (r["repo_full_name"], int(r["pr_number"]), str(r["pr_id"])))
    csv_rows: List[Dict[str, Any]] = []
    for r in pr_records_sorted:
        row_out = {c: r.get(c, "") for c in csv_cols}
        for fk in ("days_to_first_szz_fix", "days_to_first_revert", "open_to_human_m"):
            row_out[fk] = _clean_float_cell(row_out.get(fk, ""), 3)
        csv_rows.append(row_out)

    out_csv = paths.tables_dir / "track1_p19a_1171_reviewed_repos_szz_ledger.csv"
    _write_csv(out_csv, csv_cols, csv_rows)
    log.info("Wrote full-census traceable PR ledger: %s (%d rows)", out_csv, len(csv_rows))

    pillar1 = run_pillar1_full_census_y_escaped(pr_records_sorted, log)
    pillar2 = run_pillar2_double_simpson_replication(pr_records_sorted, log)

    # BH-FDR across primary Pillar 1 and Pillar 2 hypothesis tests
    ymh = pillar1["y_escaped_within_repo_contrasts"]
    yreg = pillar1["y_escaped_pretreatment_regressions"]
    szz_c = pillar1["per_merged_pr_szz30_contrasts"]
    p_entries = [
        ("P1_Y_escaped_All_BF_vs_NoBot_CMH", ymh["Y_escaped_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_All_ZI_vs_NoBot_CMH", ymh["Y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_All_ZI_vs_HF_CMH", ymh["Y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_Human_First"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_All_ZI_vs_WI_CMH", ymh["Y_escaped_bug_30d"]["Bot_First_ZeroInline_vs_Bot_First_WithInline"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_All_HF_vs_NoBot_Placebo_CMH", ymh["Y_escaped_bug_30d"]["Human_First_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_Cold_BF_vs_NoBot_CMH", ymh["Y_escaped_cold_bug_30d"]["Bot_First_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_Y_escaped_Cold_ZI_vs_NoBot_CMH", ymh["Y_escaped_cold_bug_30d"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_Logit_Y_escaped_All_BF_Pooled", _find_coef(yreg["y_escaped_all_bf_pooled_ref_no_tier1_bot"], "is_bot_first").get("p_value", 1.0)),
        ("P1_Logit_Y_escaped_All_ZI", _find_coef(yreg["y_escaped_all_4arm_ref_no_tier1_bot"], "is_bot_first_zeroinline").get("p_value", 1.0)),
        ("P1_Logit_Y_escaped_Cold_ZI", _find_coef(yreg["y_escaped_cold_4arm_ref_no_tier1_bot"], "is_bot_first_zeroinline").get("p_value", 1.0)),
        ("P1_PerPR_SZZ30_All_ZI_vs_NoBot_CMH", szz_c["all_files"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P1_PerPR_SZZ30_Cold_ZI_vs_NoBot_CMH", szz_c["cold_files"]["Bot_First_ZeroInline_vs_No_Tier1_Bot"]["within_repo_mh"]["p_value"]),
        ("P2_Logit_SZZ30_All_SilentOrSelfMerge", _find_coef(pillar2["multivariable_logistic_szz30_all"], "arm_Agent_SilentOrSelfMerge").get("p_value", 1.0)),
        ("P2_Logit_SZZ30_Cold_SilentOrSelfMerge", _find_coef(pillar2["multivariable_logistic_szz30_cold"], "arm_Agent_SilentOrSelfMerge").get("p_value", 1.0)),
        ("P2_CoxPH_SZZ30_All_SilentOrSelfMerge", _find_coef(pillar2["cox_ph_szz30_all"], "arm_Agent_SilentOrSelfMerge").get("p_value", 1.0)),
        ("P2_WithinRepo_MH_All_Silent_vs_HumanOnly", pillar2["within_repo_mh_contrasts_all"]["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]["p_value"]),
        ("P2_WithinRepo_MH_Cold_Silent_vs_HumanOnly", pillar2["within_repo_mh_contrasts_cold"]["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]["p_value"]),
        ("P2_Size_1_2_MH_All_Silent_vs_HumanOnly", pillar2["within_repo_mh_silent_vs_human_by_size"]["small_1_2_files"]["all_files"]["p_value"]),
        ("P2_Size_3_5_MH_All_Silent_vs_HumanOnly", pillar2["within_repo_mh_silent_vs_human_by_size"]["med_3_5_files"]["all_files"]["p_value"]),
        ("P2_Size_6plus_MH_All_Silent_vs_HumanOnly", pillar2["within_repo_mh_silent_vs_human_by_size"]["large_6plus_files"]["all_files"]["p_value"]),
    ]
    q_vals = bh_fdr([float(p) for _, p in p_entries])
    fdr_table = [
        {"test": nm, "raw_p": float(pv), "bh_q": float(qv), "significant_q_lt_0_05": bool(qv < 0.05)}
        for (nm, pv), qv in zip(p_entries, q_vals)
    ]

    result = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_contract": "Track 1 ONLY — Full-Census 1,171-Repo Bare-Git SZZ, Y_escaped_bug_30d, and Double Simpson's Paradox Replication",
        "log_file": ts_log.name,
        "step1_isolated_cloning": step1,
        "pr_universe_meta": universe_meta,
        "step2_census_szz_summary": step2,
        "pillar1_curated_y_escaped_and_szz": pillar1,
        "pillar2_double_simpson_replication": pillar2,
        "bh_fdr_adjusted_tests": fdr_table,
    }
    _assert_no_nan_inf(result)

    out_json = paths.results_dir / "track1_p19a_1171_census_szz_results.json"
    out_md = paths.results_dir / "TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(_render_report(result))

    log.info("Saved %s, %s, and %s", out_json.name, out_md.name, out_csv.name)
    return result


if __name__ == "__main__":
    run_p19a()
