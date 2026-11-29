#!/usr/bin/env python3
"""
Pipeline 19c (Track 1 Additive): Zero-API Nov 19–28 TypeSafe Jev GHArchive Refresh,
Sub-Regime Exact Fisher Power Audit, & Isolated Nov-28 Bare-Git 14d/30d SZZ Maturity
====================================================================================
Strictly additive, zero-fabrication Track-1 refresh pipeline (zero RNG, zero API keys,
100% read-only on `scratch/jev_pr_reviews/` and `scratch/git_clones/`):

  1. Step 1 — Zero-API Public GHArchive Delta Harvest (2026-11-19-00 .. 2026-11-28-20 UTC):
       - Streams hourly public GHArchive `.json.gz` slices in memory via `gzip.GzipFile`
         (zero raw `.json.gz` persisted to disk; graceful 404 skip + exponential backoff).
       - Captures ALL `PullRequestEvent`, `IssueCommentEvent` (PR issues only),
         `PullRequestReviewEvent`, and `PullRequestReviewCommentEvent` events across:
           (a) all 215 known repos from `scratch/jev_pr_reviews/` + `JEV_ADOPTER_REPOS`, and
           (b) global GitHub discovery of NEW `TypeSafe Jev` adopter repos filtered strictly
               through our deterministic unified Jev parser (excluding Overdrafter & lookalikes).
       - Performs a targeted conditional Pass 1b across newly discovered verified Jev repos so
         their non-Jev control PRs from Nov 19–28 are also captured cleanly.
       - Saves filtered delta artifacts exclusively inside `scratch/jev_pr_reviews_track1_nov28/`.

  2. Step 2 — Deduplicated Nov-28 Jev Corpus Merge & Exact Sub-Regime Power Analysis:
       - Merges baseline Nov-19 parquet tables with the Nov 19–28 GHArchive delta
         (deduplicating by `(repo_full_name, pr_number)` and `(comment_kind, comment_id)`).
       - Clones fresh Nov-28 bare-git mirrors (`git_clones_jev/`) and reconciles both
         GHArchive-only and GHArchive+BareGit mainline merges and `Co-Authored-By:` coding-agent
         attributions for open baseline and newly discovered PRs.
       - Computes Nov-19 vs. Nov-28 growth, sub-regime merge deterrence, exact Fisher power,
         exact 80%-MDE (reusing `p18c`), and BH-FDR across every UX sub-regime.

  3. Step 3 — Isolated Nov-28 Bare-Git Refresh & 14d/30d SZZ Maturity Update:
       - Runs revert-safe bare-git 14d & 30d SZZ across isolated `git_clones_jev/` mirrors
         under BOTH Active-Repo Horizon (`max_repo_commit_utc`) and Snapshot Horizon (`2026-11-28`),
         all files & cold files (`pre_pr_30d_hotspot_fixes == 0`), with Mantel-Haenszel `OR_MH`,
         exact Fisher power, 80%-MDE, BH-FDR, and explicit Nov-24 (`p18` M4) vs. Nov-28 (`p19c`)
         maturity comparison.
"""

from __future__ import annotations

import argparse
import csv
import datetime
from functools import lru_cache
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

PR_ANALYSIS_ROOT = Path(__file__).resolve().parents[2]
if str(PR_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(PR_ANALYSIS_ROOT))

from config.bot_catalog import (
    DETERMINISTIC_SAST_BOTS,
    EXCLUDED_AUTHOR_BOT_ACTORS,
    JEV_ADOPTER_REPOS,
    JEV_EXTRA_BOT_LOGINS,
    MULTIMODEL_RAG_BOTS,
    TIER1_REVIEW_BOTS,
    clean_jev_author_origin_sql,
    is_bot_login,
)
from config.paths import PathConfig, get_paths
from src.pipelines.p00_reparse_jev_offline import (
    classify_unparsed_comment,
    is_bot_login_misclassified_as_human,
)
from src.pipelines.p00b_build_szz_constraints import (
    _anonymous_git_env,
    extract_repo_commit_history,
    parse_iso_ts,
    resolve_commit_index_for_pr,
)
from src.pipelines.p18_track1_tse_hardening import (
    _score_pr_szz_in_history,
    mantel_haenszel_2x2,
)
from src.pipelines.p18c_track1_rii_and_corpus_ablation import _asymptotic_mde_80
from src.utils.logging_utils import setup_verbose_logger
from src.utils.stats_utils import (
    bh_fdr,
    fisher_exact_2x2,
    two_prop_z_test,
    wilson_ci,
    yaml_frontmatter,
)

# ---------------------------------------------------------------------------
# Constants & Precompiled Deterministic Regexes
# ---------------------------------------------------------------------------

TARGET_EVENT_TYPES = frozenset({
    "PullRequestEvent",
    "IssueCommentEvent",
    "PullRequestReviewEvent",
    "PullRequestReviewCommentEvent",
})

FLAGGED_VERDICT_TOKENS = frozenset({
    "warn",
    "fail",
    "flagged",
    "issues_found",
    "warning",
    "high_risk",
    "action_required",
    "changes_requested",
    "block",
    "needs_attention",
})

JEV_DISCOVERY_CANDIDATE_RE = re.compile(
    r"(typesafe\.ai|typesafe/jev|decision-model-linter|<!--\s*pr-risk|pr-risk-judgment|"
    r"<!--\s*jev-|jev-review|jev-pr-review|jev\s+judge|jev\s+answers|assessed\s+by\s+jev|"
    r"jev\s+risk\s+screen|architect\s+review\s*\(jev|jev\s+[—-]\s+way\s+of\s+working|"
    r"powered\s+by\s+jev|jev-decision|jev\s+tier|jev\s+confidence|<!--\s*loop-review|"
    r"<!--\s*review-route:|<!--\s*sbxc:jev|quality\s+evidence\s+obtained\s+via\s+jev|"
    r"jev-harness:)",
    re.I,
)

# Existing baseline Jev formats (Sentry DML, Craftmill pr-risk, xteink pr-risk-judgment,
# ArchGuard pr-risk tier, Mirrorstack fleet taste gate)
RE_DML_FINDING = re.compile(r"-\s*\*\*(warn|error)\*\*\s+`([^`]+)`\s*\(([0-9]*\.?[0-9]+)\)", re.I)
RE_DML_MODEL = re.compile(r"model\s+([a-zA-Z0-9_./:-]+)", re.I)
RE_CRAFTMILL_CONF = re.compile(r"\*\*Merge confidence:\s*(\d+)\s*\(([^)]+)\)\*\*", re.I)
RE_CRAFTMILL_SCORE = re.compile(r"score\s+([0-9]*\.?[0-9]+)\s+of\s+5", re.I)
RE_CRAFTMILL_JEV_CONF = re.compile(r"Jev confidence\s+([0-9]*\.?[0-9]+)", re.I)
RE_CRAFTMILL_TYPE = re.compile(r"\*\*Type:\s*([a-zA-Z0-9_-]+)\*\*", re.I)
RE_ARCHGUARD_LANE = re.compile(r"\*\*PR risk:\s*(red|yellow|green)\*\*", re.I)
RE_ARCHGUARD_TIER = re.compile(r"\|\s*Jev tier\s*\|\s*([a-zA-Z_-]+)\s*\(confidence\s+([0-9]*\.?[0-9]+)\)", re.I)
RE_ARCHGUARD_ESC = re.compile(r"\|\s*Jev escalated to red\s*\|\s*(yes|no)\s*\|", re.I)
RE_PR_JUDGMENT_MODEL = re.compile(r"モデル:\s*`(typesafe/jev-[^`]+)`", re.I)
RE_MIRRORSTACK_VERDICT = re.compile(r"\*\*(PASS|FAIL|ESCALATE)\*\*", re.I)
RE_MIRRORSTACK_SHA = re.compile(r"<!--\s*jev-review\s+([0-9a-f]{7,40})\s*-->", re.I)

# Newly discovered Jev formats in Nov 19-28 global GHArchive
RE_JEV_JUDGE_HDR = re.compile(r"##\s*Jev judge\s*\(([^)]*typesafe/jev[^)]*)\)", re.I)
RE_JEV_JUDGE_ROW = re.compile(r"\|\s*([^|\n]+?)\s*\|\s*([0-9]*\.?[0-9]+)\s*\|\s*(PASS|FAIL|WARN)\s*\|", re.I)
RE_JEV_JUDGE_RES = re.compile(r"\*\*Result:\s*(PASS|FAIL|WARN)\*\*", re.I)

RE_SBXC_JEV_CLASS = re.compile(r"###\s*Jev classification:\s*`?(T\d+)`?", re.I)
RE_SBXC_JEV_HEAD = re.compile(r"\(head\s+`?([0-9a-f]{7,40})`?\)", re.I)

RE_VERJSON_QUAL = re.compile(r"quality evidence obtained via jev\s*\(([^)]+)\)", re.I)
RE_VERJSON_PROB = re.compile(r"probability=([0-9]*\.?[0-9]+)", re.I)
RE_VERJSON_LVL = re.compile(r"level=(high|medium|low)\s+confidence=([0-9]*\.?[0-9]+)", re.I)

RE_SMOOTH_DML = re.compile(r"Decision model[`\s*]+([a-zA-Z0-9_./:-]*typesafe/jev-[a-zA-Z0-9_.-]+)", re.I)
RE_SMOOTH_PSKIP = re.compile(r"\|\s*\d+\.?\s*\|\s*[^|]*?(HIGH|MEDIUM|LOW|CRITICAL)", re.I)

# Bare-git commit & Coding_Agent detection
RE_MAINLINE_MERGE_PR = re.compile(r"(?:\(#(\d+)\)\s*$|Merge pull request #(\d+)\b)", re.I)
RE_AGENT_BRANCH = re.compile(r"^(codex|claude|cursor|devin|copilot|sentry-junior|agent|sweep)/", re.I)
RE_AGENT_TRAILER = re.compile(
    r"(co-authored-by:\s*[^\n]*(claude|codex|cursor|devin|copilot|anthropic|openai|sentry\s*junior|sweep)|"
    r"junior-request-attribution|claude-projects-attribution|generated with \[?claude code)",
    re.I,
)
RE_COAUTHOR_AGENT_COMMIT = re.compile(
    r"co-authored-by:\s*[^\n]*(claude|codex|cursor|devin|copilot|anthropic|openai|junior|sentry\[bot\]|getsantry\[bot\])",
    re.I,
)

_PROSE_REVIEW_BOTS_LOWER = frozenset(
    {b.lower() for b in MULTIMODEL_RAG_BOTS}
    | {b.lower() for b in TIER1_REVIEW_BOTS if b.lower() not in {x.lower() for x in DETERMINISTIC_SAST_BOTS}}
    | {"mergepilot-review[bot]", "veria-ai[bot]", "qodo-code-review[bot]", "sentry-warden[bot]", "archguard-bot[bot]"}
)
_SAST_BOTS_LOWER = frozenset(
    {b.lower() for b in DETERMINISTIC_SAST_BOTS}
    | {"codecov[bot]", "codspeed[bot]", "sentry[bot]"}
)
_DEP_BOTS_LOWER = frozenset({"dependabot[bot]", "dependabot-preview[bot]", "renovate[bot]", "pyup-bot"})
_AUTO_BOTS_LOWER = frozenset({"github-actions[bot]", "sentry-bot", "loopway-bot"})
_CODING_AGENT_BOTS_LOWER = frozenset({
    "copilot",
    "copilot-swe-agent[bot]",
    "cursor[bot]",
    "devin-ai-integration[bot]",
    "sentry-junior[bot]",
    "sentry[bot]",
    "sentry-release-bot[bot]",
    "getsantry[bot]",
    "all-hands-bot",
    "loopway-bot",
    "loom-fleet-dispatch[bot]",
    "mirrorstack-core-bot[bot]",
    "archguard-bot[bot]",
    "noizu-agentic-coder[bot]",
    "mastra-platform[bot]",
    "bot-cecil[bot]",
    "qnimbus-homelab-assistant[bot]",
    "smarty-fleet-write-leads[bot]",
})


# ---------------------------------------------------------------------------
# Deterministic Helpers
# ---------------------------------------------------------------------------


@lru_cache(maxsize=64)
def _exact_fisher_rejection_mask(n1: int, n2: int, alpha: float = 0.05) -> np.ndarray:
    """
    Precompute the exact `(n1+1) x (n2+1)` two-sided Fisher rejection mask via
    vectorized hypergeometric PMF sorting (bit-for-bit equivalent to `fisher_exact`).
    """
    mask = np.zeros((n1 + 1, n2 + 1), dtype=np.float64)
    tot = n1 + n2
    for s in range(tot + 1):
        k1_min = max(0, s - n2)
        k1_max = min(n1, s)
        k1s = np.arange(k1_min, k1_max + 1)
        probs = stats.hypergeom.pmf(k1s, tot, n1, s)
        order = np.argsort(probs, kind="mergesort")
        p_sorted = probs[order]
        csum = np.cumsum(p_sorted)
        n_m = len(p_sorted)
        pvals_sorted = np.empty(n_m, dtype=np.float64)
        idx = n_m - 1
        while idx >= 0:
            lo = idx
            while lo > 0 and p_sorted[lo - 1] >= p_sorted[idx] * (1.0 - 1e-7):
                lo -= 1
            pvals_sorted[lo : idx + 1] = csum[idx]
            idx = lo - 1
        pvals = np.empty(n_m, dtype=np.float64)
        pvals[order] = pvals_sorted
        sig = pvals < alpha
        mask[k1s[sig], s - k1s[sig]] = 1.0
    return mask


def _fast_exact_fisher_power(p1: float, n1: int, p2: float, n2: int, alpha: float = 0.05) -> float:
    """Exact binomial-convolution Fisher power evaluated in O(n1*n2) matrix product."""
    if n1 <= 0 or n2 <= 0:
        return 0.0
    pmf1 = stats.binom.pmf(np.arange(n1 + 1), n1, min(1.0, max(0.0, p1)))
    pmf2 = stats.binom.pmf(np.arange(n2 + 1), n2, min(1.0, max(0.0, p2)))
    mask = _exact_fisher_rejection_mask(n1, n2, alpha)
    return min(1.0, float(pmf1 @ mask @ pmf2))


def _fast_exact_fisher_mde_80(p1: float, n1: int, n2: int, direction: str) -> Optional[float]:
    """Deterministic bisection for minimum `p2` shift achieving 80% exact Fisher power."""
    if n1 <= 0 or n2 <= 0:
        return None
    target = 0.80
    if direction == "down":
        if p1 <= 0.0 or _fast_exact_fisher_power(p1, n1, 0.0, n2) < target:
            return None
        lo, hi = 0.0, p1
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if _fast_exact_fisher_power(p1, n1, mid, n2) >= target:
                lo = mid
            else:
                hi = mid
        return round((lo - p1) * 100.0, 2)
    if p1 >= 1.0 or _fast_exact_fisher_power(p1, n1, 1.0, n2) < target:
        return None
    lo, hi = p1, 1.0
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        if _fast_exact_fisher_power(p1, n1, mid, n2) >= target:
            hi = mid
        else:
            lo = mid
    return round((hi - p1) * 100.0, 2)


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        w.writeheader()
        for row in rows:
            clean_row = {}
            for k in fieldnames:
                v = row.get(k, "")
                if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
                    clean_row[k] = ""
                elif v is None:
                    clean_row[k] = ""
                else:
                    clean_row[k] = v
            w.writerow(clean_row)


def _fetch_gharchive_hour(hour_key: str) -> Tuple[str, int, bytes]:
    """Download one GHArchive hourly `.json.gz` into memory with exponential-backoff retry."""
    url = f"https://data.gharchive.org/{hour_key}.json.gz"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "reviewing-after-the-bot-replication/1.0"})
            with urllib.request.urlopen(req, timeout=35) as resp:
                return hour_key, 200, resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return hour_key, 404, b""
            if attempt == 3:
                return hour_key, int(exc.code), b""
        except Exception:
            if attempt == 3:
                return hour_key, -1, b""
        time.sleep(1.0 * (2 ** attempt))
    return hour_key, -1, b""


def parse_jev_comment_unified(
    body: str,
    repo_full_name: str,
    author_login: str,
    author_type: str = "",
) -> Dict[str, Any]:
    """
    Deterministic unified parser covering:
      1. Baseline Jev signal templates (`decision-model-linter`, Craftmill `pr-risk`,
         `pr-risk-judgment`, ArchGuard `pr-risk`, Mirrorstack `jev-review`/`fleet gate`).
      2. `p00_reparse_jev_offline.classify_unparsed_comment` (preserving `Overdrafter`
         `ovd-merge-gate-status` separation as non-Jev!).
      3. Newly discovered Nov 19-28 global `TypeSafe Jev` templates (`## Jev judge`,
         `<!-- sbxc:jev -->`, `<!-- quality-review:v1 -->` via jev, OpenRouter `typesafe/jev`).
      4. Non-Jev control taxonomy (`prose_review_bot_control`, `static_sast_bot_control`,
         `other_bot`, `human_comment`), keeping `mergepilot-review[bot]` strictly prose control.
    """
    text = body or ""
    low_author = (author_login or "").strip().lower()
    low_repo = (repo_full_name or "").strip().lower()

    # Keep MergePilot prose mentions of Jev strictly in prose_review_bot_control (baseline parity)
    if low_author == "mergepilot-review[bot]":
        return {
            "is_jev_signal": False,
            "bot_family": "prose_review_bot_control",
            "jev_model_tag": "",
            "overall_verdict": "",
            "risk_score_normalized": None,
            "jev_confidence": None,
            "predicted_pr_type": "",
            "alerts_count": 0,
            "rule_alerts_json": "[]",
            "calls_count": 0,
            "bound_commit_sha": "",
            "reparse_rescued": False,
            "reparse_pattern": "mergepilot_prose_control",
        }

    # 1. Sentry decision-model-linter
    if "<!-- decision-model-linter -->" in text or "## decision-model-linter" in text:
        m_mod = RE_DML_MODEL.search(text)
        m_tag = m_mod.group(1) if m_mod else "typesafe/jev-1.13"
        if "No findings on the latest commit" in text:
            return {
                "is_jev_signal": True,
                "bot_family": "jev_decision_model_linter",
                "jev_model_tag": m_tag,
                "overall_verdict": "PASS_CLEAN",
                "risk_score_normalized": 0.0,
                "jev_confidence": 1.0,
                "predicted_pr_type": "decision_model_linter",
                "alerts_count": 0,
                "rule_alerts_json": "[]",
                "calls_count": 1,
                "bound_commit_sha": "",
                "reparse_rescued": False,
                "reparse_pattern": "existing_jev_signal",
            }
        findings = RE_DML_FINDING.findall(text)
        has_err = any(lvl.lower() == "error" for lvl, _, _ in findings)
        probs = [float(p) for _, _, p in findings]
        max_p = round(max(probs), 4) if probs else 0.75
        alerts_list = [
            {"severity": lvl.lower(), "rule_name": rule.split("=")[0].strip(), "prob": float(p)}
            for lvl, rule, p in findings
        ]
        return {
            "is_jev_signal": True,
            "bot_family": "jev_decision_model_linter",
            "jev_model_tag": m_tag,
            "overall_verdict": "BLOCK_ERROR" if has_err else "WARN_FLAG",
            "risk_score_normalized": max_p,
            "jev_confidence": max_p,
            "predicted_pr_type": "decision_model_linter",
            "alerts_count": max(1, len(findings)),
            "rule_alerts_json": json.dumps(alerts_list),
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": False,
            "reparse_pattern": "existing_jev_signal",
        }

    # 2A. Craftmill <!-- pr-risk --> (Merge confidence: N (...))
    if "<!-- pr-risk -->" in text and RE_CRAFTMILL_CONF.search(text):
        m_c = RE_CRAFTMILL_CONF.search(text)
        lvl = int(m_c.group(1))
        lbl = m_c.group(2).strip().lower()
        m_sc = RE_CRAFTMILL_SCORE.search(text)
        m_jc = RE_CRAFTMILL_JEV_CONF.search(text)
        m_tp = RE_CRAFTMILL_TYPE.search(text)
        sc_val = float(m_sc.group(1)) if m_sc else float(lvl)
        jc_val = float(m_jc.group(1)) if m_jc else 0.5
        is_flagged = lvl <= 2
        verdict = f"{'LOW_CONF_FLAG' if is_flagged else 'HIGH_CONF_CLEAR'}:{lvl} ({lbl})"
        return {
            "is_jev_signal": True,
            "bot_family": "jev_pr_risk_histogram",
            "jev_model_tag": "jev-1.14.0",
            "overall_verdict": verdict,
            "risk_score_normalized": round(max(0.0, min(1.0, (5.0 - sc_val) / 5.0)), 4),
            "jev_confidence": round(max(0.0, min(1.0, jc_val)), 4),
            "predicted_pr_type": m_tp.group(1).lower() if m_tp else "pr_risk",
            "alerts_count": 1 if is_flagged else 0,
            "rule_alerts_json": "[]",
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": False,
            "reparse_pattern": "existing_jev_signal",
        }

    # 2B. marufeuille/xteink-read-later <!-- pr-risk-judgment ... -->
    if "<!-- pr-risk-judgment" in text:
        m_sha = re.search(r"sha=([0-9a-f]{7,40})", text, re.I)
        m_mod = RE_PR_JUDGMENT_MODEL.search(text)
        low_t = text.lower()
        if "jev_high" in low_t:
            verdict, risk_n, alerts_n = "JEV_HIGH_FLAG", 0.85, 1
        elif "low_confidence" in low_t or "追加レビュー" in text:
            verdict, risk_n, alerts_n = "LOW_CONF_FLAG", 0.55, 1
        else:
            verdict, risk_n, alerts_n = "PASS_CLEAN", 0.15, 0
        return {
            "is_jev_signal": True,
            "bot_family": "jev_pr_risk_histogram",
            "jev_model_tag": m_mod.group(1) if m_mod else "typesafe/jev-1.13",
            "overall_verdict": verdict,
            "risk_score_normalized": risk_n,
            "jev_confidence": 0.5 if verdict == "LOW_CONF_FLAG" else 0.8,
            "predicted_pr_type": "pr_risk_judgment",
            "alerts_count": alerts_n,
            "rule_alerts_json": "[]",
            "calls_count": 1,
            "bound_commit_sha": m_sha.group(1) if m_sha else "",
            "reparse_rescued": False,
            "reparse_pattern": "existing_jev_signal",
        }

    # 2C. ArchGuard <!-- pr-risk --> (**PR risk: ...** + Jev tier)
    if "<!-- pr-risk -->" in text and RE_ARCHGUARD_LANE.search(text) and "Jev tier" in text:
        lane = RE_ARCHGUARD_LANE.search(text).group(1).lower()
        m_tier = RE_ARCHGUARD_TIER.search(text)
        tier = m_tier.group(1).lower() if m_tier else "unknown"
        conf = float(m_tier.group(2)) if m_tier else 0.5
        m_esc = RE_ARCHGUARD_ESC.search(text)
        esc = m_esc.group(1).lower() if m_esc else "no"
        risk_map = {"high": 0.9, "medium": 0.6, "low": 0.25, "very-low": 0.1}
        is_flagged = lane == "red" or esc == "yes" or tier in ("high", "medium")
        return {
            "is_jev_signal": True,
            "bot_family": "jev_pr_risk_histogram",
            "jev_model_tag": "jev-pr-risk-tier",
            "overall_verdict": f"TIER_{tier.upper()}:LANE_{lane.upper()}",
            "risk_score_normalized": risk_map.get(tier, 0.5),
            "jev_confidence": conf,
            "predicted_pr_type": "pr_risk_tier",
            "alerts_count": 1 if is_flagged else 0,
            "rule_alerts_json": "[]",
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": False,
            "reparse_pattern": "existing_jev_signal",
        }

    # 3. mirrorstack-ai/mirrorstack-cli taste policy gate
    if low_repo == "mirrorstack-ai/mirrorstack-cli" and (
        "<!-- jev-review" in text or "Jev review (fleet verify.sh" in text or "fleet gate at" in text
    ):
        m_sha = RE_MIRRORSTACK_SHA.search(text)
        m_v = RE_MIRRORSTACK_VERDICT.search(text)
        v_raw = m_v.group(1).upper() if m_v else "REVIEWED"
        if v_raw == "FAIL":
            verdict, risk_n, alerts_n = "FAIL", 1.0, 1
        elif v_raw == "PASS":
            verdict, risk_n, alerts_n = "PASS", 0.0, 0
        else:
            verdict, risk_n, alerts_n = "REVIEWED", 0.5, 0
        return {
            "is_jev_signal": True,
            "bot_family": "jev_taste_policy_gate",
            "jev_model_tag": "jev-review",
            "overall_verdict": verdict,
            "risk_score_normalized": risk_n,
            "jev_confidence": 1.0,
            "predicted_pr_type": "taste_policy_gate",
            "alerts_count": alerts_n,
            "rule_alerts_json": "[]",
            "calls_count": 1,
            "bound_commit_sha": m_sha.group(1) if m_sha else "",
            "reparse_rescued": False,
            "reparse_pattern": "existing_jev_signal",
        }

    # 4. Delegate to exact p00_reparse_jev_offline deterministic parser
    rep = classify_unparsed_comment(text, repo_full_name, author_login)
    if rep is not None:
        return {
            "is_jev_signal": bool(rep["is_jev_signal"]),
            "bot_family": rep["bot_family"],
            "jev_model_tag": rep["jev_model_tag"],
            "overall_verdict": rep["overall_verdict"],
            "risk_score_normalized": float(rep["risk_score_normalized"]),
            "jev_confidence": float(rep["jev_confidence"]),
            "predicted_pr_type": rep["predicted_pr_type"],
            "alerts_count": int(rep["alerts_count"]),
            "rule_alerts_json": rep["rule_alerts_json"],
            "calls_count": int(rep["calls_count"]),
            "bound_commit_sha": rep["bound_commit_sha"],
            "reparse_rescued": bool(rep["is_jev_signal"]),
            "reparse_pattern": rep["reparse_pattern"],
        }

    # 5A. Newly discovered Nov-28 global pattern: ## Jev judge (~typesafe/jev-latest)
    m_judge = RE_JEV_JUDGE_HDR.search(text)
    if m_judge:
        m_tag = m_judge.group(1).strip()
        q_rows = RE_JEV_JUDGE_ROW.findall(text)
        m_res = RE_JEV_JUDGE_RES.search(text)
        res_tok = m_res.group(1).upper() if m_res else ("FAIL" if any(v.upper() == "FAIL" for _, _, v in q_rows) else "PASS")
        fail_cnt = sum(1 for _, _, v in q_rows if v.upper() in ("FAIL", "WARN"))
        is_flagged = res_tok in ("FAIL", "WARN") or fail_cnt > 0
        probs = [float(p) for _, p, _ in q_rows]
        max_fail_p = max([float(p) for _, p, v in q_rows if v.upper() in ("FAIL", "WARN")], default=0.0)
        return {
            "is_jev_signal": True,
            "bot_family": "jev_judge_eval",
            "jev_model_tag": m_tag,
            "overall_verdict": f"JUDGE_{res_tok}",
            "risk_score_normalized": round(1.0 - min(probs), 4) if is_flagged and probs else round(max_fail_p, 4),
            "jev_confidence": round(sum(probs) / len(probs), 4) if probs else 0.8,
            "predicted_pr_type": "jev_judge_eval",
            "alerts_count": max(1, fail_cnt) if is_flagged else 0,
            "rule_alerts_json": json.dumps([{"question": q.strip(), "prob": float(p), "verdict": v.upper()} for q, p, v in q_rows]),
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": True,
            "reparse_pattern": "nov28_jev_judge_typesafe",
        }

    # 5B. Newly discovered Nov-28 global pattern: <!-- sbxc:jev --> (### Jev classification: `T2`)
    if "<!-- sbxc:jev -->" in text:
        m_cls = RE_SBXC_JEV_CLASS.search(text)
        tier = (m_cls.group(1).upper() if m_cls else "T2")
        m_hd = RE_SBXC_JEV_HEAD.search(text)
        is_flagged = tier in ("T2", "T3", "T4")
        risk_map = {"T0": 0.1, "T1": 0.2, "T2": 0.6, "T3": 0.85, "T4": 0.95}
        return {
            "is_jev_signal": True,
            "bot_family": "jev_review_router",
            "jev_model_tag": "sbxc-jev-router",
            "overall_verdict": f"TIER_{tier}",
            "risk_score_normalized": risk_map.get(tier, 0.6),
            "jev_confidence": 0.85,
            "predicted_pr_type": "review_router",
            "alerts_count": 1 if is_flagged else 0,
            "rule_alerts_json": json.dumps({"tier": tier}),
            "calls_count": 1,
            "bound_commit_sha": m_hd.group(1) if m_hd else "",
            "reparse_rescued": True,
            "reparse_pattern": "nov28_sbxc_jev_router",
        }

    # 5C. verJSON/.github <!-- quality-review:v1 --> quality evidence obtained via jev (jev-1.14.0)
    m_vq = RE_VERJSON_QUAL.search(text)
    if "<!-- quality-review:v1 -->" in text and m_vq:
        m_tag = m_vq.group(1).strip()
        probs = [float(p) for p in RE_VERJSON_PROB.findall(text)]
        lvls = {lvl.lower(): float(c) for lvl, c in RE_VERJSON_LVL.findall(text)}
        high_c = lvls.get("high", 0.0)
        max_p = max(probs, default=high_c)
        is_flagged = high_c >= 0.5 or max_p >= 0.7
        return {
            "is_jev_signal": True,
            "bot_family": "jev_pr_risk_histogram",
            "jev_model_tag": m_tag,
            "overall_verdict": "QUALITY_HIGH_RISK" if is_flagged else "QUALITY_ADVISORY",
            "risk_score_normalized": round(min(1.0, max_p), 4),
            "jev_confidence": round(min(1.0, max(lvls.values(), default=0.5)), 4),
            "predicted_pr_type": "quality_review",
            "alerts_count": 1 if is_flagged else 0,
            "rule_alerts_json": json.dumps({"probs": probs, "levels": lvls}),
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": True,
            "reparse_pattern": "nov28_verjson_quality_review_jev",
        }

    # 5D. generic-automation-and-it/smooth-ai-report-review Decision model OPENROUTER-DECISIONS/typesafe/jev-...
    m_sm = RE_SMOOTH_DML.search(text)
    if m_sm:
        sevs = RE_SMOOTH_PSKIP.findall(text)
        high_cnt = sum(1 for s in sevs if s.upper() in ("HIGH", "CRITICAL"))
        return {
            "is_jev_signal": True,
            "bot_family": "jev_decision_model_linter",
            "jev_model_tag": m_sm.group(1).strip(),
            "overall_verdict": "WARN_FLAG" if sevs else "PASS_CLEAN",
            "risk_score_normalized": 0.75 if high_cnt > 0 else (0.5 if sevs else 0.1),
            "jev_confidence": 0.75,
            "predicted_pr_type": "decision_model_linter",
            "alerts_count": len(sevs),
            "rule_alerts_json": json.dumps({"severities": sevs}),
            "calls_count": 1,
            "bound_commit_sha": "",
            "reparse_rescued": True,
            "reparse_pattern": "nov28_openrouter_typesafe_jev_dml",
        }

    # 6. Non-Jev bot & human controls
    if low_author in _PROSE_REVIEW_BOTS_LOWER:
        bf, pat = "prose_review_bot_control", "non_jev_prose_control"
    elif low_author in _SAST_BOTS_LOWER:
        bf, pat = "static_sast_bot_control", "non_jev_sast_control"
    elif low_author == "sentry-fast-revert-bot[bot]":
        bf, pat = "revert_signal_bot", "non_jev_revert_control"
    elif is_bot_login_misclassified_as_human("human_comment", author_login) or is_bot_login(author_login) or author_type == "Bot":
        bf, pat = "other_bot", "non_jev_other_bot"
    else:
        bf, pat = "human_comment", "unmatched"

    return {
        "is_jev_signal": False,
        "bot_family": bf,
        "jev_model_tag": "",
        "overall_verdict": "",
        "risk_score_normalized": None,
        "jev_confidence": None,
        "predicted_pr_type": "",
        "alerts_count": 0,
        "rule_alerts_json": "[]",
        "calls_count": 0,
        "bound_commit_sha": "",
        "reparse_rescued": False,
        "reparse_pattern": pat,
    }


def classify_author_origin(
    author_login: str,
    author_type: str,
    head_ref: str = "",
    body: str = "",
    has_git_coauthor_agent: bool = False,
) -> str:
    """Deterministic `author_origin` classification matching baseline `jev_pull_requests.parquet`."""
    low = (author_login or "").strip().lower()
    if low in _DEP_BOTS_LOWER:
        return "Dep_Bot"
    if low in _CODING_AGENT_BOTS_LOWER:
        return "Coding_Agent"
    if low in _AUTO_BOTS_LOWER or low == "github-actions[bot]":
        return "Automation_Bot"
    if author_type == "Bot" or low.endswith("[bot]"):
        if any(tok in low for tok in ("dependabot", "renovate")):
            return "Dep_Bot"
        if any(tok in low for tok in ("actions", "release", "ci")):
            return "Automation_Bot"
        return "Coding_Agent"
    if RE_AGENT_BRANCH.search(head_ref or ""):
        return "Coding_Agent"
    if RE_AGENT_TRAILER.search(body or ""):
        return "Coding_Agent"
    if has_git_coauthor_agent:
        return "Coding_Agent"
    return "Human_Engineer"


# ---------------------------------------------------------------------------
# Step 1: Zero-API Public GHArchive Delta Harvest (2026-11-19-0 .. 2026-11-28-20)
# ---------------------------------------------------------------------------


def _build_hour_list(start_utc: datetime.datetime, end_utc: datetime.datetime) -> List[str]:
    hours = []
    cur = start_utc
    while cur <= end_utc:
        hours.append(f"{cur:%Y-%m-%d}-{cur.hour}")
        cur += datetime.timedelta(hours=1)
    return hours


def _extract_comment_payload(ev: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    etype = ev.get("type")
    p = ev.get("payload") or {}
    repo = (ev.get("repo") or {}).get("name") or ""
    if etype == "IssueCommentEvent":
        iss = p.get("issue") or {}
        if "pull_request" not in iss:
            return None
        c = p.get("comment") or {}
        u = c.get("user") or {}
        return {
            "comment_kind": "issue_comment",
            "comment_id": c.get("id"),
            "repo_full_name": repo,
            "pr_number": iss.get("number"),
            "author_login": u.get("login") or (ev.get("actor") or {}).get("login") or "",
            "author_type": u.get("type") or "",
            "created_at": c.get("created_at") or ev.get("created_at") or "",
            "updated_at": c.get("updated_at") or c.get("created_at") or "",
            "body": c.get("body") or "",
            "file_path": "",
            "commit_id": "",
            "issue_meta": iss,
        }
    if etype == "PullRequestReviewCommentEvent":
        c = p.get("comment") or {}
        pr = p.get("pull_request") or {}
        u = c.get("user") or {}
        return {
            "comment_kind": "inline_review_comment",
            "comment_id": c.get("id"),
            "repo_full_name": repo,
            "pr_number": pr.get("number"),
            "author_login": u.get("login") or (ev.get("actor") or {}).get("login") or "",
            "author_type": u.get("type") or "",
            "created_at": c.get("created_at") or ev.get("created_at") or "",
            "updated_at": c.get("updated_at") or c.get("created_at") or "",
            "body": c.get("body") or "",
            "file_path": c.get("path") or "",
            "commit_id": c.get("commit_id") or "",
            "issue_meta": None,
        }
    if etype == "PullRequestReviewEvent":
        rev = p.get("review") or {}
        pr = p.get("pull_request") or {}
        u = rev.get("user") or {}
        return {
            "comment_kind": "formal_review",
            "comment_id": rev.get("id"),
            "repo_full_name": repo,
            "pr_number": pr.get("number"),
            "author_login": u.get("login") or (ev.get("actor") or {}).get("login") or "",
            "author_type": u.get("type") or "",
            "created_at": rev.get("submitted_at") or ev.get("created_at") or "",
            "updated_at": rev.get("updated_at") or rev.get("submitted_at") or "",
            "body": rev.get("body") or "",
            "review_state": (rev.get("state") or "").upper(),
            "file_path": "",
            "commit_id": rev.get("commit_id") or "",
            "issue_meta": None,
        }
    return None


def run_step1_gharchive_harvest(
    con: duckdb.DuckDBPyConnection,
    paths: PathConfig,
    nov28_dir: Path,
    log: Any,
    force_gharchive: bool = False,
) -> Dict[str, Any]:
    log.info("=== STEP 1: Zero-API Public GHArchive Delta Harvest (2026-11-19-00 .. 2026-11-28-20 UTC) ===")
    nov28_dir.mkdir(parents=True, exist_ok=True)

    base_pr_pq = (paths.scratch_dir / "jev_pr_reviews" / "jev_pull_requests.parquet").as_posix()
    known_repos_list = [
        str(r[0]) for r in con.execute(f"SELECT DISTINCT repo_full_name FROM read_parquet('{base_pr_pq}')").fetchall()
    ]
    known_repos_lower = {r.lower() for r in known_repos_list} | {r.lower() for r in JEV_ADOPTER_REPOS}

    hours = _build_hour_list(
        datetime.datetime(2026, 11, 19, 0, tzinfo=datetime.timezone.utc),
        datetime.datetime(2026, 11, 28, 20, tzinfo=datetime.timezone.utc),
    )

    jsonl_path = nov28_dir / "gharchive_nov19_nov28_events.jsonl"
    manifest_path = nov28_dir / "gharchive_nov19_nov28_manifest.json"
    status_counts: Counter[int] = Counter()
    hours_200: List[str] = []
    hours_skipped_404: List[str] = []
    hours_failed: List[str] = []
    total_stream_events = 0
    matched_events: List[Dict[str, Any]] = []
    new_jev_repos: Dict[str, Dict[str, Any]] = {}
    pass1b_added = 0

    use_cached_jsonl = False
    if not force_gharchive and jsonl_path.exists() and manifest_path.exists():
        try:
            cached_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if (
                int(cached_manifest.get("hours_requested", -1)) == len(hours)
                and int(cached_manifest.get("hours_fetched_200", -1)) == len(hours)
            ):
                use_cached_jsonl = True
                hours_200 = list(hours)
                hours_skipped_404 = list(cached_manifest.get("hours_skipped_404") or [])
                hours_failed = list(cached_manifest.get("hours_failed") or [])
                total_stream_events = int(cached_manifest.get("total_github_events_streamed") or 0)
                pass1b_added = int(cached_manifest.get("pass1b_new_repo_events_added") or 0)
        except Exception as exc:
            log.warning("Cached Step 1 manifest unreadable (%s); re-streaming GHArchive.", exc)
            use_cached_jsonl = False

    if use_cached_jsonl:
        log.info(
            "Reusing cached Step 1 GHArchive JSONL %s (%d/%d HTTP-200 hours, %s total streamed events; pass --force-gharchive to re-stream).",
            jsonl_path.name,
            len(hours_200),
            len(hours),
            f"{total_stream_events:,}",
        )
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                s_line = line.strip()
                if not s_line:
                    continue
                ev = json.loads(s_line)
                matched_events.append(ev)
                if ev.get("_match_source") in ("global_jev_discovery", "new_jev_repo_full_capture"):
                    rname = (ev.get("repo") or {}).get("name") or ""
                    rlow = rname.lower()
                    if rlow and rlow != "optomachina/overdrafter" and rlow not in known_repos_lower:
                        c_info = _extract_comment_payload(ev)
                        if c_info and c_info.get("body"):
                            p_res = parse_jev_comment_unified(
                                c_info["body"], rname, c_info["author_login"], c_info["author_type"]
                            )
                            if p_res["is_jev_signal"]:
                                rec = new_jev_repos.setdefault(rname, {"prs": set(), "events": 0, "patterns": set()})
                                if c_info.get("pr_number"):
                                    rec["prs"].add(int(c_info["pr_number"]))
                                rec["events"] += 1
                                rec["patterns"].add(f"{p_res['bot_family']}::{p_res['reparse_pattern']}")
    else:
        log.info(
            "Streaming %d hourly GHArchive slices in memory (known_repos=%d, max_workers=8)...",
            len(hours),
            len(known_repos_lower),
        )

        def _process_hour(hk: str) -> Dict[str, Any]:
            _, status, raw = _fetch_gharchive_hour(hk)
            if status != 200 or not raw:
                return {"hour": hk, "status": status, "total_events": 0, "matched": []}
            tot = 0
            matched: List[Dict[str, Any]] = []
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
                for raw_line in gz:
                    tot += 1
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    etype = ev.get("type")
                    if etype not in TARGET_EVENT_TYPES:
                        continue
                    repo = (ev.get("repo") or {}).get("name") or ""
                    rlow = repo.lower()
                    if rlow in known_repos_lower:
                        ev["_match_source"] = "known_215"
                        ev["_hour"] = hk
                        matched.append(ev)
                        continue
                    if etype in ("IssueCommentEvent", "PullRequestReviewEvent", "PullRequestReviewCommentEvent"):
                        c_info = _extract_comment_payload(ev)
                        if c_info and c_info["body"] and JEV_DISCOVERY_CANDIDATE_RE.search(c_info["body"]):
                            parsed = parse_jev_comment_unified(
                                c_info["body"],
                                c_info["repo_full_name"],
                                c_info["author_login"],
                                c_info["author_type"],
                            )
                            if parsed["is_jev_signal"]:
                                ev["_match_source"] = "global_jev_discovery"
                                ev["_hour"] = hk
                                matched.append(ev)
            return {"hour": hk, "status": 200, "total_events": tot, "matched": matched}

        t0 = time.time()
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(_process_hour, hk) for hk in hours]
            for fut in as_completed(futs):
                res = fut.result()
                hk, st = res["hour"], res["status"]
                status_counts[st] += 1
                total_stream_events += res["total_events"]
                if st == 200:
                    hours_200.append(hk)
                    for ev in res["matched"]:
                        matched_events.append(ev)
                        if ev.get("_match_source") == "global_jev_discovery":
                            rname = (ev.get("repo") or {}).get("name") or ""
                            rlow = rname.lower()
                            if rlow and rlow != "optomachina/overdrafter":
                                rec = new_jev_repos.setdefault(rname, {"prs": set(), "events": 0, "patterns": set()})
                                c_info = _extract_comment_payload(ev)
                                if c_info and c_info.get("pr_number"):
                                    rec["prs"].add(int(c_info["pr_number"]))
                                rec["events"] += 1
                                if c_info:
                                    p_res = parse_jev_comment_unified(
                                        c_info["body"], rname, c_info["author_login"], c_info["author_type"]
                                    )
                                    rec["patterns"].add(f"{p_res['bot_family']}::{p_res['reparse_pattern']}")
                elif st == 404:
                    hours_skipped_404.append(hk)
                else:
                    hours_failed.append(f"{hk}:{st}")

        hours_200.sort()
        log.info(
            "Pass 1 complete in %.1fs: hours_200=%d, skipped_404=%d, failed=%d, total_events=%s, matched=%d, new_jev_repos=%d (%s)",
            time.time() - t0,
            len(hours_200),
            len(hours_skipped_404),
            len(hours_failed),
            f"{total_stream_events:,}",
            len(matched_events),
            len(new_jev_repos),
            sorted(new_jev_repos.keys()),
        )

        # Conditional Pass 1b: capture all PR lifecycle & control events for newly discovered Jev repos
        new_repos_lower = {r.lower() for r in new_jev_repos}
        seen_event_ids = {str(ev.get("id")) for ev in matched_events if ev.get("id")}
        if new_repos_lower:
            log.info("Running targeted Pass 1b across %d hours for %d newly discovered Jev repos...", len(hours_200), len(new_repos_lower))

            def _collect_new_repos_hour(hk: str) -> List[Dict[str, Any]]:
                _, st, raw = _fetch_gharchive_hour(hk)
                if st != 200 or not raw:
                    return []
                out = []
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
                    for raw_line in gz:
                        ev = json.loads(raw_line.decode("utf-8", errors="replace"))
                        if ev.get("type") not in TARGET_EVENT_TYPES:
                            continue
                        rname = ((ev.get("repo") or {}).get("name") or "").lower()
                        if rname in new_repos_lower:
                            ev["_match_source"] = "new_jev_repo_full_capture"
                            ev["_hour"] = hk
                            out.append(ev)
                return out

            with ThreadPoolExecutor(max_workers=8) as ex:
                for ev_list in ex.map(_collect_new_repos_hour, hours_200):
                    for ev in ev_list:
                        eid = str(ev.get("id") or "")
                        if eid and eid in seen_event_ids:
                            continue
                        if eid:
                            seen_event_ids.add(eid)
                        matched_events.append(ev)
                        pass1b_added += 1
            log.info("Pass 1b added %d additional lifecycle/control events for newly discovered Jev repos.", pass1b_added)

        # Deterministic sort and persist JSONL exclusively inside NOV28 scratch dir
        matched_events.sort(key=lambda e: (str(e.get("created_at") or ""), ((e.get("repo") or {}).get("name") or ""), str(e.get("id") or "")))
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for ev in matched_events:
                f.write(json.dumps(ev) + "\n")

    # Build delta PR, comment, and formal review tables from the matched GHArchive events
    pr_delta: Dict[Tuple[str, int], Dict[str, Any]] = {}
    comm_delta: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
    rev_delta: Dict[Tuple[str, int, int], Dict[str, Any]] = {}

    for ev in matched_events:
        etype = ev.get("type")
        repo = (ev.get("repo") or {}).get("name") or ""
        ts = ev.get("created_at") or ""
        actor = (ev.get("actor") or {}).get("login") or ""
        p = ev.get("payload") or {}

        if etype == "PullRequestEvent":
            act = (p.get("action") or "").lower()
            pr_obj = p.get("pull_request") or {}
            pr_num = p.get("number") or pr_obj.get("number")
            if not repo or pr_num is None:
                continue
            pr_num = int(pr_num)
            key = (repo, pr_num)
            rec = pr_delta.setdefault(key, {
                "repo_full_name": repo,
                "pr_number": pr_num,
                "html_url": f"https://github.com/{repo}/pull/{pr_num}",
                "author_login": "",
                "author_type": "",
                "head_ref": (pr_obj.get("head") or {}).get("ref") or "",
                "head_sha": (pr_obj.get("head") or {}).get("sha") or "",
                "title": "",
                "body": "",
                "state": "",
                "created_at": "",
                "updated_at": ts,
                "closed_at": "",
                "merged_at": "",
                "is_merged": False,
                "commits_shas": [],
                "discovery_cohort": "new_jev_adopter" if repo.lower() not in known_repos_lower else "known_215_delta",
            })
            if (pr_obj.get("head") or {}).get("ref"):
                rec["head_ref"] = pr_obj["head"]["ref"]
            sha = (pr_obj.get("head") or {}).get("sha") or ""
            if sha and sha not in rec["commits_shas"]:
                rec["commits_shas"].append(sha)
            if ts > (rec["updated_at"] or ""):
                rec["updated_at"] = ts
            if act == "opened":
                rec["created_at"] = rec["created_at"] or ts
                rec["state"] = rec["state"] or "open"
                if actor:
                    rec["author_login"] = rec["author_login"] or actor
                    rec["author_type"] = rec["author_type"] or ("Bot" if is_bot_login(actor) else "User")
            elif act == "reopened":
                rec["state"] = "open"
                rec["closed_at"] = ""
            elif act == "merged":
                rec["state"] = "closed"
                rec["is_merged"] = True
                rec["merged_at"] = ts
                rec["closed_at"] = rec["closed_at"] or ts
            elif act == "closed":
                rec["state"] = "closed"
                rec["closed_at"] = rec["closed_at"] or ts
                if pr_obj.get("merged") is True or pr_obj.get("merged_at"):
                    rec["is_merged"] = True
                    rec["merged_at"] = pr_obj.get("merged_at") or ts

        elif etype in ("IssueCommentEvent", "PullRequestReviewCommentEvent", "PullRequestReviewEvent"):
            c_info = _extract_comment_payload(ev)
            if not c_info or c_info.get("pr_number") is None or c_info.get("comment_id") is None:
                continue
            pr_num = int(c_info["pr_number"])
            cid = int(c_info["comment_id"])
            key = (repo, pr_num)

            # Enrich PR metadata from IssueCommentEvent.payload.issue when available
            iss = c_info.get("issue_meta")
            rec = pr_delta.setdefault(key, {
                "repo_full_name": repo,
                "pr_number": pr_num,
                "html_url": f"https://github.com/{repo}/pull/{pr_num}",
                "author_login": "",
                "author_type": "",
                "head_ref": "",
                "head_sha": "",
                "title": "",
                "body": "",
                "state": "",
                "created_at": "",
                "updated_at": ts,
                "closed_at": "",
                "merged_at": "",
                "is_merged": False,
                "commits_shas": [],
                "discovery_cohort": "new_jev_adopter" if repo.lower() not in known_repos_lower else "known_215_delta",
            })
            if iss:
                iu = iss.get("user") or {}
                if iu.get("login"):
                    rec["author_login"] = iu["login"]
                    rec["author_type"] = iu.get("type") or rec["author_type"]
                if iss.get("title"):
                    rec["title"] = iss["title"]
                if iss.get("body"):
                    rec["body"] = iss["body"]
                if iss.get("created_at"):
                    rec["created_at"] = iss["created_at"]
                if iss.get("updated_at") and iss["updated_at"] > (rec["updated_at"] or ""):
                    rec["updated_at"] = iss["updated_at"]
                if iss.get("state"):
                    rec["state"] = iss["state"]
                if iss.get("closed_at"):
                    rec["closed_at"] = iss["closed_at"]
                pr_m_at = (iss.get("pull_request") or {}).get("merged_at")
                if pr_m_at:
                    rec["merged_at"] = pr_m_at
                    rec["is_merged"] = True
                    rec["state"] = "closed"

            if etype == "PullRequestReviewEvent":
                rev_delta[(repo, pr_num, cid)] = {
                    "review_id": cid,
                    "repo_full_name": repo,
                    "pr_number": pr_num,
                    "reviewer_login": c_info["author_login"],
                    "reviewer_type": c_info["author_type"] or ("Bot" if is_bot_login(c_info["author_login"]) else "User"),
                    "state": c_info.get("review_state", "COMMENTED"),
                    "submitted_at": c_info["created_at"],
                    "body_chars": len(c_info["body"] or ""),
                }
                if not (c_info["body"] or "").strip():
                    continue

            parsed = parse_jev_comment_unified(
                c_info["body"],
                repo,
                c_info["author_login"],
                c_info["author_type"],
            )
            comm_delta[(repo, c_info["comment_kind"], cid)] = {
                "comment_id": cid,
                "repo_full_name": repo,
                "pr_number": pr_num,
                "comment_kind": c_info["comment_kind"],
                "author_login": c_info["author_login"],
                "author_type": c_info["author_type"] or ("Bot" if is_bot_login(c_info["author_login"]) else "User"),
                "created_at": c_info["created_at"],
                "updated_at": c_info["updated_at"],
                "comment_chars": len(c_info["body"] or ""),
                "file_path": c_info["file_path"],
                "commit_id": c_info["commit_id"],
                "is_jev_signal": parsed["is_jev_signal"],
                "bot_family": parsed["bot_family"],
                "jev_model_tag": parsed["jev_model_tag"],
                "overall_verdict": parsed["overall_verdict"],
                "risk_score_normalized": parsed["risk_score_normalized"],
                "jev_confidence": parsed["jev_confidence"],
                "predicted_pr_type": parsed["predicted_pr_type"],
                "alerts_count": parsed["alerts_count"],
                "rule_alerts_json": parsed["rule_alerts_json"],
                "calls_count": parsed["calls_count"],
                "files_scanned": 0,
                "input_tokens": 0,
                "cost_usd": 0.0,
                "bound_commit_sha": parsed["bound_commit_sha"],
                "body_excerpt": (c_info["body"] or "")[:2000],
                "reparse_rescued": parsed["reparse_rescued"],
                "reparse_pattern": parsed["reparse_pattern"],
            }

    df_pr_delta = (
        pd.DataFrame([{**v, "commits_shas": ";".join(v["commits_shas"])} for v in pr_delta.values()])
        if pr_delta
        else pd.DataFrame(columns=["repo_full_name", "pr_number"])
    )
    if len(df_pr_delta) > 0:
        for col in ("repo_full_name", "html_url", "author_login", "author_type", "head_ref", "head_sha", "title", "body", "state", "created_at", "updated_at", "closed_at", "merged_at", "commits_shas", "discovery_cohort"):
            if col in df_pr_delta.columns:
                df_pr_delta[col] = df_pr_delta[col].fillna("").astype(str)
        df_pr_delta["pr_number"] = df_pr_delta["pr_number"].astype("int64")
        df_pr_delta["is_merged"] = df_pr_delta["is_merged"].astype(bool)

    df_comm_delta = (
        pd.DataFrame(list(comm_delta.values()))
        if comm_delta
        else pd.DataFrame(columns=["comment_id", "repo_full_name", "pr_number"])
    )
    if len(df_comm_delta) > 0:
        for col in ("repo_full_name", "comment_kind", "author_login", "author_type", "created_at", "updated_at", "file_path", "commit_id", "bot_family", "jev_model_tag", "overall_verdict", "predicted_pr_type", "rule_alerts_json", "bound_commit_sha", "body_excerpt", "reparse_pattern"):
            if col in df_comm_delta.columns:
                df_comm_delta[col] = df_comm_delta[col].fillna("").astype(str)
        for col in ("comment_id", "pr_number", "comment_chars", "alerts_count", "calls_count", "files_scanned", "input_tokens"):
            if col in df_comm_delta.columns:
                df_comm_delta[col] = df_comm_delta[col].fillna(0).astype("int64")
        for col in ("risk_score_normalized", "jev_confidence", "cost_usd"):
            if col in df_comm_delta.columns:
                df_comm_delta[col] = pd.to_numeric(df_comm_delta[col], errors="coerce").astype("float64")
        for col in ("is_jev_signal", "reparse_rescued"):
            if col in df_comm_delta.columns:
                df_comm_delta[col] = df_comm_delta[col].astype(bool)

    df_rev_delta = (
        pd.DataFrame(list(rev_delta.values()))
        if rev_delta
        else pd.DataFrame(columns=["review_id", "repo_full_name", "pr_number"])
    )
    if len(df_rev_delta) > 0:
        for col in ("repo_full_name", "reviewer_login", "reviewer_type", "state", "submitted_at"):
            if col in df_rev_delta.columns:
                df_rev_delta[col] = df_rev_delta[col].fillna("").astype(str)
        for col in ("review_id", "pr_number", "body_chars"):
            if col in df_rev_delta.columns:
                df_rev_delta[col] = df_rev_delta[col].fillna(0).astype("int64")

    df_pr_delta.to_parquet(nov28_dir / "gharchive_nov19_nov28_pull_requests.parquet", index=False)
    df_comm_delta.to_parquet(nov28_dir / "gharchive_nov19_nov28_comments.parquet", index=False)
    df_rev_delta.to_parquet(nov28_dir / "gharchive_nov19_nov28_reviews.parquet", index=False)

    new_jev_summary = {
        r: {
            "distinct_jev_prs": len(meta["prs"]),
            "jev_signal_events": meta["events"],
            "patterns": sorted(meta["patterns"]),
        }
        for r, meta in sorted(new_jev_repos.items())
    }
    manifest = {
        "harvest_window_utc": "2026-11-19-00 .. 2026-11-28-20",
        "hours_requested": len(hours),
        "hours_fetched_200": len(hours_200),
        "hours_skipped_404": hours_skipped_404,
        "hours_failed": hours_failed,
        "total_github_events_streamed": total_stream_events,
        "mean_events_per_hour": round(total_stream_events / max(1, len(hours_200)), 1),
        "matched_events_persisted": len(matched_events),
        "pass1b_new_repo_events_added": pass1b_added,
        "delta_distinct_prs": len(pr_delta),
        "delta_distinct_comments": len(comm_delta),
        "delta_distinct_formal_reviews": len(rev_delta),
        "newly_discovered_jev_repos": new_jev_summary,
    }
    (nov28_dir / "gharchive_nov19_nov28_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log.info(
        "Step 1 Delta Saved: %d PRs, %d comments, %d reviews | New Jev repos: %s",
        len(pr_delta), len(comm_delta), len(rev_delta), list(new_jev_summary.keys()),
    )
    return {
        "manifest": manifest,
        "pr_delta": pr_delta,
        "comm_delta": comm_delta,
        "rev_delta": rev_delta,
        "new_jev_summary": new_jev_summary,
    }


# ---------------------------------------------------------------------------
# Step 3A: Isolated Nov-28 Bare-Git Cloning (`git_clones_jev/`)
# ---------------------------------------------------------------------------


def sync_isolated_nov28_bare_clones(
    target_repos: Sequence[str],
    clones_dir: Path,
    log: Any,
    workers: int = 6,
) -> Dict[str, Any]:
    """Anonymously bare-clone or fetch Jev adopter mirrors strictly inside `git_clones_jev/`."""
    clones_dir.mkdir(parents=True, exist_ok=True)
    git_env = _anonymous_git_env()

    def _clone_or_fetch(rname: str) -> Dict[str, Any]:
        slug = rname.replace("/", "__")
        bare_dir = clones_dir / f"{slug}.git"
        url = f"https://github.com/{rname}.git"
        t0 = time.time()
        try:
            if (bare_dir / "HEAD").exists():
                p = subprocess.run(
                    [
                        "git", "-C", str(bare_dir), "-c", "credential.helper=",
                        "fetch", "--filter=blob:none", "--no-tags", "--quiet",
                        "origin", "+refs/heads/*:refs/heads/*",
                    ],
                    capture_output=True, text=True, timeout=120, env=git_env, check=False,
                )
                status = "fetched" if p.returncode == 0 else "fetch_failed"
                err = (p.stderr or p.stdout or "")[:200].strip() if p.returncode != 0 else ""
            else:
                p = subprocess.run(
                    [
                        "git", "-c", "credential.helper=",
                        "clone", "--bare", "--filter=blob:none", "--no-tags", "--quiet",
                        url, str(bare_dir),
                    ],
                    capture_output=True, text=True, timeout=360, env=git_env, check=False,
                )
                if p.returncode != 0:
                    shutil.rmtree(bare_dir, ignore_errors=True)
                    return {
                        "repo_full_name": rname, "status": "failed",
                        "head_utc": "", "elapsed_sec": round(time.time() - t0, 2),
                        "error": (p.stderr or p.stdout or f"exit={p.returncode}")[:200].strip(),
                    }
                status, err = "cloned", ""

            p_hd = subprocess.run(
                ["git", "-C", str(bare_dir), "log", "-1", "--format=%cI", "HEAD"],
                capture_output=True, text=True, timeout=15, env=git_env, check=False,
            )
            hd_iso = p_hd.stdout.strip().splitlines()[0] if (p_hd.returncode == 0 and p_hd.stdout.strip()) else ""
            return {
                "repo_full_name": rname, "status": status, "bare_dir": str(bare_dir),
                "head_utc": hd_iso, "elapsed_sec": round(time.time() - t0, 2), "error": err,
            }
        except Exception as exc:
            if not (bare_dir / "HEAD").exists():
                shutil.rmtree(bare_dir, ignore_errors=True)
            return {
                "repo_full_name": rname, "status": "error",
                "head_utc": "", "elapsed_sec": round(time.time() - t0, 2), "error": str(exc)[:200],
            }

    results: List[Dict[str, Any]] = []
    log.info("Syncing %d isolated Nov-28 bare-git mirrors inside %s ...", len(target_repos), clones_dir)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_clone_or_fetch, r): r for r in target_repos}
        for idx, fut in enumerate(as_completed(futs), 1):
            res = fut.result()
            results.append(res)
            log.info(
                "  [JEV-GIT %d/%d] %-42s -> %-8s (head=%s, %.1fs)%s",
                idx, len(target_repos), res["repo_full_name"], res["status"],
                res.get("head_utc") or "n/a", res["elapsed_sec"],
                f" | err={res['error']}" if res.get("error") else "",
            )

    results.sort(key=lambda r: r["repo_full_name"].lower())
    summary = {
        "clones_dir": str(clones_dir),
        "target_count": len(target_repos),
        "ready_count": sum(1 for r in results if r["status"] in ("cloned", "fetched")),
        "failed_count": sum(1 for r in results if r["status"] not in ("cloned", "fetched")),
        "repositories": results,
    }
    (clones_dir / "_jev_nov28_clone_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


# ---------------------------------------------------------------------------
# Step 2: Deduplicated Corpus Merge + Sub-Regime Deterrence & Exact Power
# ---------------------------------------------------------------------------


def _extract_git_commit_indices(bare_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[int, List[int]], Dict[str, int], Set[int]]:
    """Extract mainline commit history plus strict trailing `(#PR)` merge PR numbers & agent coauthors."""
    commits = extract_repo_commit_history(bare_dir, max_commits=25000)
    pr_num_to_cands: Dict[int, List[int]] = defaultdict(list)
    sha_to_idx: Dict[str, int] = {}
    coauthor_prs: Set[int] = set()

    # Check commit bodies for Co-Authored-By agent trailers in one fast git call
    git_env = _anonymous_git_env()
    p_co = subprocess.run(
        ["git", "-C", str(bare_dir), "log", "--first-parent", "--since=2026-08-01", "-n", "12000", "--format=%H\x1f%s\x1f%b__END__"],
        capture_output=True, text=True, timeout=60, env=git_env, check=False,
    )
    co_shas: Set[str] = set()
    if p_co.returncode == 0 and p_co.stdout:
        for rec in p_co.stdout.split("__END__"):
            parts = rec.strip().split("\x1f", 2)
            if len(parts) >= 3 and RE_COAUTHOR_AGENT_COMMIT.search(parts[2]):
                co_shas.add(parts[0].strip())

    for idx, cm in enumerate(commits):
        sha_to_idx[cm["sha"]] = idx
        if not cm["is_revert"]:
            for pnum in cm["pr_nums"]:
                pr_num_to_cands[pnum].append(idx)
                if cm["sha"] in co_shas:
                    coauthor_prs.add(pnum)
    return commits, pr_num_to_cands, sha_to_idx, coauthor_prs


def _build_subregime_power_metrics(
    prs_df: pd.DataFrame,
    sig_df: pd.DataFrame,
    bench_pp: float = -23.34,
) -> Dict[str, Any]:
    """Compute sub-regime merge deterrence, exact Fisher power, exact 80%-MDE, and BH-FDR."""
    con = duckdb.connect()
    con.register("prs_tbl", prs_df)
    con.register("sig_tbl", sig_df)

    clean_origin_sql = clean_jev_author_origin_sql("p.author_login", "p.author_origin")
    q_sub = f"""
    WITH pr_sig AS (
        SELECT
            LOWER(repo_full_name) AS repo_low,
            ANY_VALUE(repo_full_name) AS repo_full_name,
            pr_number,
            ARG_MIN(bot_family, created_at) AS bot_family,
            MAX(CASE
                WHEN LOWER(COALESCE(overall_verdict, '')) IN (
                    'warn', 'fail', 'flagged', 'issues_found', 'warning',
                    'high_risk', 'action_required', 'changes_requested', 'block', 'needs_attention'
                ) OR COALESCE(alerts_count, 0) > 0 THEN 1 ELSE 0 END
            ) AS is_flagged,
            MEDIAN(comment_chars) AS med_bot_chars
        FROM sig_tbl
        WHERE is_jev_signal
          AND LOWER(repo_full_name) != 'optomachina/overdrafter'
          AND bot_family LIKE 'jev_%'
        GROUP BY 1, 3
    )
    SELECT
        s.bot_family,
        {clean_origin_sql} AS author_origin,
        CASE WHEN s.is_flagged = 1 THEN 'Jev_Flagged' ELSE 'Jev_Clean' END AS arm,
        COUNT(*) AS n_prs,
        SUM(CASE WHEN COALESCE(p.merged_at, '') != '' THEN 1 ELSE 0 END) AS merged_k,
        ROUND(MEDIAN(s.med_bot_chars), 1) AS med_chars,
        COUNT(DISTINCT s.repo_low) AS n_repos,
        STRING_AGG(DISTINCT s.repo_full_name, ';') AS repos
    FROM pr_sig s
    JOIN prs_tbl p
      ON s.repo_low = LOWER(p.repo_full_name) AND s.pr_number = p.pr_number
    WHERE {clean_origin_sql} IN ('Human_Engineer', 'Coding_Agent')
    GROUP BY 1, 2, 3
    ORDER BY 1, 2, 3
    """
    raw_rows = con.execute(q_sub).fetchall()
    cells: List[Dict[str, Any]] = []
    by_pair: Dict[Tuple[str, str], Dict[str, Tuple[int, int, str, int]]] = defaultdict(dict)

    for fam, auth, arm, n_prs, m_k, med_c, n_rep, repos_s in raw_rows:
        n_prs, m_k, n_rep = int(n_prs), int(m_k), int(n_rep)
        by_pair[(fam, auth)][arm] = (m_k, n_prs, str(repos_s), n_rep)
        cells.append({
            "bot_family": fam,
            "author_origin": auth,
            "arm": arm,
            "n_prs": n_prs,
            "merged_k": m_k,
            "merge_pct": round(100.0 * m_k / n_prs, 2) if n_prs else 0.0,
            "merge_ci95": [round(100.0 * x, 2) for x in wilson_ci(m_k, n_prs)],
            "median_bot_chars": float(med_c or 0.0),
            "n_repos": n_rep,
            "repos": str(repos_s),
        })

    contrasts: List[Dict[str, Any]] = []
    single_arms: List[Dict[str, Any]] = []

    for (fam, auth), arms in sorted(by_pair.items()):
        if "Jev_Clean" in arms and "Jev_Flagged" in arms:
            kc, nc, rep_c, nrc = arms["Jev_Clean"]
            kf, nf, rep_f, nrf = arms["Jev_Flagged"]
            pc, pf = kc / nc, kf / nf
            zt = two_prop_z_test(kc, nc, kf, nf)
            fp = fisher_exact_2x2(kc, nc, kf, nf)
            exact_pwr = round(100.0 * _fast_exact_fisher_power(pc, nc, pf, nf), 2)
            p2_bench = max(0.0, min(1.0, pc + bench_pp / 100.0))
            exact_pwr_bench = round(100.0 * _fast_exact_fisher_power(pc, nc, p2_bench, nf), 2)
            h_req_80, asym_dn, asym_up = _asymptotic_mde_80(pc, nc, nf)
            fish_dn = _fast_exact_fisher_mde_80(pc, nc, nf, "down")
            fish_up = _fast_exact_fisher_mde_80(pc, nc, nf, "up")

            if exact_pwr >= 80.0 and fp < 0.05:
                p_status = "FULLY_POWERED_EFFECT"
            elif exact_pwr >= 60.0 and fp < 0.05:
                p_status = "MODERATELY_POWERED_SIGNIFICANT (60-79% exact Fisher)"
            elif exact_pwr_bench >= 80.0 and fp >= 0.05:
                p_status = "POWERED_NULL_AGAINST_DETERRENCE_BENCHMARK"
            else:
                p_status = "UNDERPOWERED_EXPLORATORY"

            contrasts.append({
                "bot_family": fam,
                "author_origin": auth,
                "clean_k_n": f"{kc}/{nc}",
                "clean_merge_pct": round(100.0 * pc, 2),
                "flagged_k_n": f"{kf}/{nf}",
                "flagged_merge_pct": round(100.0 * pf, 2),
                "diff_pp_flagged_minus_clean": round((pf - pc) * 100.0, 2),
                "z_stat": zt["z_stat"],
                "z_p_value": zt["p_value"],
                "fisher_p": fp,
                "asymptotic_z_power_pct": zt["achieved_power_pct"],
                "exact_fisher_power_pct": exact_pwr,
                "exact_fisher_power_for_minus23_34pp_pct": exact_pwr_bench,
                "cohens_h_required_80pct": h_req_80,
                "asymptotic_mde_80_down_pp": asym_dn,
                "asymptotic_mde_80_up_pp": asym_up,
                "exact_fisher_mde_80_down_pp": fish_dn,
                "exact_fisher_mde_80_up_pp": fish_up,
                "power_classification": p_status,
                "repos": ";".join(sorted(set(rep_c.split(";")) | set(rep_f.split(";")))),
            })
        else:
            for arm_name, (mk, np_cnt, reps_s, n_rep) in arms.items():
                single_arms.append({
                    "bot_family": fam,
                    "author_origin": auth,
                    "arm": arm_name,
                    "n_prs": np_cnt,
                    "merged_k": mk,
                    "merge_pct": round(100.0 * mk / np_cnt, 2) if np_cnt else 0.0,
                    "merge_ci95": [round(100.0 * x, 2) for x in wilson_ci(mk, np_cnt)],
                    "n_repos": n_rep,
                    "repos": reps_s,
                    "contrast_feasible": False,
                    "power_classification": "UNPOWERED_SINGLE_ARM_NO_CONTRAST",
                })

    if contrasts:
        q_vals = bh_fdr([c["fisher_p"] for c in contrasts])
        for c, qv in zip(contrasts, q_vals):
            c["bh_fdr_q"] = float(qv)
            c["survives_bh_fdr_0_05"] = bool(qv < 0.05)

    return {
        "sub_regime_merge_table": cells,
        "paired_subregime_contrasts": contrasts,
        "single_arm_subregime_cells": single_arms,
    }


def merge_nov28_corpus_and_analyze(
    con: duckdb.DuckDBPyConnection,
    paths: PathConfig,
    nov28_dir: Path,
    clones_dir: Path,
    step1_res: Dict[str, Any],
    log: Any,
) -> Dict[str, Any]:
    log.info("=== STEP 2: Deduplicated Nov-28 Corpus Merge, Bare-Git Sync & Exact Sub-Regime Power ===")
    base_pr_df = pd.read_parquet(paths.scratch_dir / "jev_pr_reviews" / "jev_pull_requests.parquet")
    base_sig_df = pd.read_parquet(paths.results_dir / "jev_bot_signals_reparsed.parquet")
    base_rev_df = pd.read_parquet(paths.scratch_dir / "jev_pr_reviews" / "jev_formal_reviews.parquet")

    nov19_stats = {
        "total_repos": int(base_pr_df["repo_full_name"].str.lower().nunique()),
        "total_prs": int(len(base_pr_df)),
        "total_merged_prs": int((base_pr_df["merged_at"].fillna("") != "").sum()),
        "total_comment_rows": int(len(base_sig_df)),
        "total_jev_signal_rows_incl_overdrafter": int(base_sig_df["is_jev_signal"].sum()),
        "total_jev_signal_rows_excl_overdrafter": int(
            ((base_sig_df["is_jev_signal"] == True) & (base_sig_df["repo_full_name"].str.lower() != "optomachina/overdrafter")).sum()
        ),
        "total_jev_prs_excl_overdrafter": int(
            base_sig_df.loc[
                (base_sig_df["is_jev_signal"] == True) & (base_sig_df["repo_full_name"].str.lower() != "optomachina/overdrafter"),
                ["repo_full_name", "pr_number"],
            ].assign(rl=lambda d: d["repo_full_name"].str.lower())[["rl", "pr_number"]].drop_duplicates().shape[0]
        ),
        "total_jev_repos_excl_overdrafter": int(
            base_sig_df.loc[
                (base_sig_df["is_jev_signal"] == True) & (base_sig_df["repo_full_name"].str.lower() != "optomachina/overdrafter"),
                "repo_full_name",
            ].str.lower().nunique()
        ),
    }

    # 1. Merge PRs (Nov-19 baseline + Nov 19-28 GHArchive delta)
    pr_map: Dict[Tuple[str, int], Dict[str, Any]] = {}
    pr_shas_extra: Dict[Tuple[str, int], List[str]] = defaultdict(list)

    for _, row in base_pr_df.iterrows():
        rec = row.to_dict()
        key = (str(rec["repo_full_name"]).lower(), int(rec["pr_number"]))
        rec["merge_source"] = "baseline_nov19" if str(rec.get("merged_at") or "").strip() else ""
        pr_map[key] = rec

    gh_opened_new = 0
    gh_baseline_merged_updates = 0
    gh_baseline_closed_updates = 0

    for (repo, pr_num), d in step1_res["pr_delta"].items():
        key = (repo.lower(), int(pr_num))
        if d.get("commits_shas"):
            for s in d["commits_shas"]:
                if s not in pr_shas_extra[key]:
                    pr_shas_extra[key].append(s)

        if key in pr_map:
            rec = pr_map[key]
            was_merged = bool(str(rec.get("merged_at") or "").strip())
            was_open = str(rec.get("state") or "") == "open"
            if d.get("is_merged") and d.get("merged_at") and not was_merged:
                rec["merged_at"] = d["merged_at"]
                rec["is_merged"] = True
                rec["state"] = "closed"
                rec["closed_at"] = rec.get("closed_at") or d.get("closed_at") or d["merged_at"]
                rec["merge_source"] = "gharchive_delta"
                gh_baseline_merged_updates += 1
            elif d.get("state") == "closed" and was_open and not was_merged:
                rec["state"] = "closed"
                rec["closed_at"] = d.get("closed_at") or d.get("updated_at") or ""
                gh_baseline_closed_updates += 1
            if d.get("updated_at") and str(d["updated_at"]) > str(rec.get("updated_at") or ""):
                rec["updated_at"] = d["updated_at"]
            if d.get("head_ref") and not rec.get("head_ref"):
                rec["head_ref"] = d["head_ref"]
        else:
            gh_opened_new += 1
            a_login = d.get("author_login") or ""
            a_type = d.get("author_type") or ("Bot" if is_bot_login(a_login) else "User")
            a_orig = classify_author_origin(a_login, a_type, d.get("head_ref") or "", d.get("body") or "", False)
            pr_map[key] = {
                "repo_full_name": repo,
                "pr_number": int(pr_num),
                "html_url": d["html_url"],
                "author_login": a_login,
                "author_type": a_type,
                "head_ref": d.get("head_ref") or "",
                "title": d.get("title") or "",
                "body": d.get("body") or "",
                "state": d.get("state") or ("closed" if d.get("is_merged") else "open"),
                "created_at": d.get("created_at") or d.get("updated_at") or "",
                "updated_at": d.get("updated_at") or "",
                "closed_at": d.get("closed_at") or "",
                "merged_at": d.get("merged_at") or "",
                "is_merged": bool(d.get("is_merged")),
                "comments_count": 0,
                "review_comments_count": 0,
                "additions": 0,
                "deletions": 0,
                "changed_files": 0,
                "commits_count": len(d.get("commits_shas") or []),
                "merged_by": "",
                "discovery_cohort": d.get("discovery_cohort") or "gharchive_delta",
                "author_origin": a_orig,
                "merge_source": "gharchive_delta" if d.get("is_merged") else "",
            }

    # 2. Merge comments (dedup by (repo_low, comment_kind, comment_id))
    comm_map: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
    for _, row in base_sig_df.iterrows():
        rec = row.to_dict()
        ckey = (str(rec["repo_full_name"]).lower(), str(rec["comment_kind"]), int(rec["comment_id"]))
        comm_map[ckey] = rec

    new_comm_rows = 0
    for (repo, ckind, cid), d in step1_res["comm_delta"].items():
        ckey = (repo.lower(), str(ckind), int(cid))
        if ckey not in comm_map:
            new_comm_rows += 1
            comm_map[ckey] = d
        else:
            # Update only if newly edited after Nov 19
            old = comm_map[ckey]
            if str(d.get("updated_at") or "") > str(old.get("updated_at") or "") and d.get("is_jev_signal"):
                comm_map[ckey] = d

    # 3. Merge formal reviews
    rev_map: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
    for _, row in base_rev_df.iterrows():
        rec = row.to_dict()
        rkey = (str(rec["repo_full_name"]).lower(), int(rec["pr_number"]), int(rec["review_id"]))
        rev_map[rkey] = rec
    for (repo, prn, rid), d in step1_res["rev_delta"].items():
        rkey = (repo.lower(), int(prn), int(rid))
        if rkey not in rev_map:
            rev_map[rkey] = d

    sig_df_merged = pd.DataFrame(list(comm_map.values()))
    pr_df_gharchive_only = pd.DataFrame(list(pr_map.values()))

    # Compute GHArchive-only sub-regime table before bare-git mainline reconciliation
    subregime_gharchive_only = _build_subregime_power_metrics(pr_df_gharchive_only, sig_df_merged)

    # Determine active Jev adopter repositories to clone into isolated git_clones_jev/
    reparsed_jev_repos = {
        str(r)
        for r in sig_df_merged.loc[
            (sig_df_merged["is_jev_signal"] == True) & (sig_df_merged["repo_full_name"].str.lower() != "optomachina/overdrafter"),
            "repo_full_name",
        ].unique()
    }
    target_clone_repos_map: Dict[str, str] = {}
    for r in list(JEV_ADOPTER_REPOS) + sorted(reparsed_jev_repos):
        if r.lower() != "optomachina/overdrafter":
            target_clone_repos_map.setdefault(r.lower(), r)
    target_clone_repos = sorted(target_clone_repos_map.values(), key=str.lower)

    clone_summary = sync_isolated_nov28_bare_clones(target_clone_repos, clones_dir, log, workers=6)

    # Extract bare-git commit history once per cloned repo (reused in Step 2b + Step 3!)
    repo_commit_cache: Dict[str, Tuple[List[Dict[str, Any]], Dict[int, List[int]], Dict[str, int], Set[int]]] = {}
    bare_git_merged_updates = 0
    bare_git_coauthor_merged_only_diagnostic = 0

    for c_res in clone_summary["repositories"]:
        if c_res["status"] not in ("cloned", "fetched"):
            continue
        rname = c_res["repo_full_name"]
        bdir = Path(c_res["bare_dir"])
        commits, pnum_cands, sha_idx, co_prs = _extract_git_commit_indices(bdir)
        repo_commit_cache[rname.lower()] = (commits, pnum_cands, sha_idx, co_prs)

        # Reconcile open/unmerged PRs whose mainline merge commit landed by Nov 28.
        # Preserve strictly pre-merge author_origin (mainline Co-Authored-By trailers only exist
        # on merged commits and would introduce 100%-merged survivorship bias).
        for (rlow, pnum), rec in pr_map.items():
            if rlow != rname.lower():
                continue
            if pnum in co_prs and rec.get("author_origin") == "Human_Engineer":
                bare_git_coauthor_merged_only_diagnostic += 1
            if str(rec.get("merged_at") or "").strip():
                continue
            # Require strict trailing (#PR) or Merge pull request #PR on non-revert mainline commit after PR creation
            pr_created = parse_iso_ts(str(rec.get("created_at") or ""))
            cands = pnum_cands.get(pnum, [])
            for idx in cands:
                cm = commits[idx]
                m_strict = RE_MAINLINE_MERGE_PR.search(cm["subject"])
                if not m_strict:
                    continue
                matched_p = int(m_strict.group(1) or m_strict.group(2))
                if matched_p != pnum:
                    continue
                if pr_created is not None and cm["dt"] < (pr_created - datetime.timedelta(minutes=5)):
                    continue
                rec["merged_at"] = cm["dt"].isoformat().replace("+00:00", "Z")
                rec["closed_at"] = rec.get("closed_at") or rec["merged_at"]
                rec["is_merged"] = True
                rec["state"] = "closed"
                rec["merge_source"] = "bare_git_mainline_sync"
                bare_git_merged_updates += 1
                break

    pr_df_reconciled = pd.DataFrame(list(pr_map.values()))
    rev_df_merged = pd.DataFrame(list(rev_map.values()))

    for col in (
        "repo_full_name", "html_url", "author_login", "author_type", "head_ref",
        "title", "body", "state", "created_at", "updated_at", "closed_at", "merged_at",
        "merged_by", "discovery_cohort", "author_origin", "merge_source",
    ):
        if col in pr_df_reconciled.columns:
            pr_df_reconciled[col] = pr_df_reconciled[col].fillna("").astype(str)
    for col in ("pr_number", "comments_count", "review_comments_count", "additions", "deletions", "changed_files", "commits_count"):
        if col in pr_df_reconciled.columns:
            pr_df_reconciled[col] = pd.to_numeric(pr_df_reconciled[col], errors="coerce").fillna(0).astype("int64")
    if "is_merged" in pr_df_reconciled.columns:
        pr_df_reconciled["is_merged"] = pr_df_reconciled["is_merged"].fillna(False).astype(bool)

    for col in (
        "repo_full_name", "comment_kind", "author_login", "author_type", "created_at",
        "updated_at", "file_path", "commit_id", "bot_family", "jev_model_tag",
        "overall_verdict", "predicted_pr_type", "rule_alerts_json", "bound_commit_sha",
        "body_excerpt", "reparse_pattern",
    ):
        if col in sig_df_merged.columns:
            sig_df_merged[col] = sig_df_merged[col].fillna("").astype(str)
    for col in ("comment_id", "pr_number", "comment_chars", "alerts_count", "calls_count", "files_scanned", "input_tokens"):
        if col in sig_df_merged.columns:
            sig_df_merged[col] = pd.to_numeric(sig_df_merged[col], errors="coerce").fillna(0).astype("int64")
    for col in ("risk_score_normalized", "jev_confidence", "cost_usd"):
        if col in sig_df_merged.columns:
            sig_df_merged[col] = pd.to_numeric(sig_df_merged[col], errors="coerce").astype("float64")
    for col in ("is_jev_signal", "reparse_rescued"):
        if col in sig_df_merged.columns:
            sig_df_merged[col] = sig_df_merged[col].fillna(False).astype(bool)

    for col in ("repo_full_name", "reviewer_login", "reviewer_type", "state", "submitted_at"):
        if col in rev_df_merged.columns:
            rev_df_merged[col] = rev_df_merged[col].fillna("").astype(str)
    for col in ("review_id", "pr_number", "body_chars"):
        if col in rev_df_merged.columns:
            rev_df_merged[col] = pd.to_numeric(rev_df_merged[col], errors="coerce").fillna(0).astype("int64")

    # Persist merged Nov-28 parquet corpus exclusively inside NOV28 scratch dir
    pr_df_reconciled.to_parquet(nov28_dir / "jev_nov28_pull_requests.parquet", index=False)
    sig_df_merged.to_parquet(nov28_dir / "jev_nov28_bot_signals_reparsed.parquet", index=False)
    rev_df_merged.to_parquet(nov28_dir / "jev_nov28_formal_reviews.parquet", index=False)

    subregime_reconciled = _build_subregime_power_metrics(pr_df_reconciled, sig_df_merged)

    # Export subregime power CSV ledger
    _write_csv(
        paths.tables_dir / "track1_p19c_jev_nov28_subregime_power_log.csv",
        [
            "bot_family", "author_origin", "clean_k_n", "clean_merge_pct", "flagged_k_n", "flagged_merge_pct",
            "diff_pp_flagged_minus_clean", "z_stat", "z_p_value", "fisher_p", "bh_fdr_q", "survives_bh_fdr_0_05",
            "asymptotic_z_power_pct", "exact_fisher_power_pct", "exact_fisher_power_for_minus23_34pp_pct",
            "cohens_h_required_80pct", "asymptotic_mde_80_down_pp", "asymptotic_mde_80_up_pp",
            "exact_fisher_mde_80_down_pp", "exact_fisher_mde_80_up_pp", "power_classification", "repos",
        ],
        subregime_reconciled["paired_subregime_contrasts"],
    )

    nov28_stats = {
        "total_repos": int(pr_df_reconciled["repo_full_name"].str.lower().nunique()),
        "total_prs": int(len(pr_df_reconciled)),
        "total_merged_prs_gharchive_only": int((pr_df_gharchive_only["merged_at"].fillna("") != "").sum()),
        "total_merged_prs_reconciled": int((pr_df_reconciled["merged_at"].fillna("") != "").sum()),
        "total_comment_rows": int(len(sig_df_merged)),
        "total_jev_signal_rows_incl_overdrafter": int(sig_df_merged["is_jev_signal"].sum()),
        "total_jev_signal_rows_excl_overdrafter": int(
            ((sig_df_merged["is_jev_signal"] == True) & (sig_df_merged["repo_full_name"].str.lower() != "optomachina/overdrafter")).sum()
        ),
        "total_jev_prs_excl_overdrafter": int(
            sig_df_merged.loc[
                (sig_df_merged["is_jev_signal"] == True) & (sig_df_merged["repo_full_name"].str.lower() != "optomachina/overdrafter"),
                ["repo_full_name", "pr_number"],
            ].assign(rl=lambda d: d["repo_full_name"].str.lower())[["rl", "pr_number"]].drop_duplicates().shape[0]
        ),
        "total_jev_repos_excl_overdrafter": int(
            sig_df_merged.loc[
                (sig_df_merged["is_jev_signal"] == True) & (sig_df_merged["repo_full_name"].str.lower() != "optomachina/overdrafter"),
                "repo_full_name",
            ].str.lower().nunique()
        ),
        "new_gharchive_prs_opened": gh_opened_new,
        "new_gharchive_comments": new_comm_rows,
        "baseline_prs_merged_via_gharchive": gh_baseline_merged_updates,
        "baseline_prs_closed_via_gharchive": gh_baseline_closed_updates,
        "baseline_or_delta_prs_merged_via_baregit_sync": bare_git_merged_updates,
        "baregit_coauthor_merged_only_diagnostic": bare_git_coauthor_merged_only_diagnostic,
        "author_origin_method_note": "Strictly pre-merge (author_login, author_type, head_ref) to avoid 100%-merged survivorship bias from post-merge mainline Co-Authored-By trailers.",
    }

    # Per-repo Jev PR growth (Nov-19 vs Nov-28)
    base_jev_by_repo = (
        base_sig_df.loc[(base_sig_df["is_jev_signal"] == True) & (base_sig_df["repo_full_name"].str.lower() != "optomachina/overdrafter")]
        .groupby("repo_full_name")["pr_number"].nunique().to_dict()
    )
    nov28_jev_by_repo = (
        sig_df_merged.loc[(sig_df_merged["is_jev_signal"] == True) & (sig_df_merged["repo_full_name"].str.lower() != "optomachina/overdrafter")]
        .groupby("repo_full_name")["pr_number"].nunique().to_dict()
    )
    repo_growth = []
    for rname in sorted(set(base_jev_by_repo) | set(nov28_jev_by_repo), key=lambda r: (-nov28_jev_by_repo.get(r, 0), r.lower())):
        n19 = int(base_jev_by_repo.get(rname, 0))
        n28 = int(nov28_jev_by_repo.get(rname, 0))
        repo_growth.append({
            "repo_full_name": rname,
            "nov19_jev_prs": n19,
            "nov28_jev_prs": n28,
            "delta_jev_prs": n28 - n19,
            "newly_discovered": n19 == 0,
        })

    log.info(
        "Step 2 Complete: Repos %d -> %d | Total PRs %d -> %d | Jev PRs (excl Overdrafter) %d -> %d (%d -> %d repos) | "
        "Baseline merges synced: GHArchive=%d, BareGit=%d",
        nov19_stats["total_repos"], nov28_stats["total_repos"],
        nov19_stats["total_prs"], nov28_stats["total_prs"],
        nov19_stats["total_jev_prs_excl_overdrafter"], nov28_stats["total_jev_prs_excl_overdrafter"],
        nov19_stats["total_jev_repos_excl_overdrafter"], nov28_stats["total_jev_repos_excl_overdrafter"],
        gh_baseline_merged_updates, bare_git_merged_updates,
    )

    return {
        "nov19_baseline_stats": nov19_stats,
        "nov28_merged_stats": nov28_stats,
        "repo_jev_growth": repo_growth,
        "clone_summary": clone_summary,
        "subregime_gharchive_only": subregime_gharchive_only,
        "subregime_reconciled_nov28": subregime_reconciled,
        "pr_df_reconciled": pr_df_reconciled,
        "sig_df_merged": sig_df_merged,
        "pr_shas_extra": pr_shas_extra,
        "repo_commit_cache": repo_commit_cache,
    }


# ---------------------------------------------------------------------------
# Step 3B: Isolated Nov-28 Bare-Git 14d & 30d SZZ Maturity Audit
# ---------------------------------------------------------------------------


def run_step3_nov28_szz_maturity(
    paths: PathConfig,
    step2_res: Dict[str, Any],
    log: Any,
) -> Dict[str, Any]:
    log.info("=== STEP 3: Isolated Nov-28 Bare-Git 14d & 30d SZZ Maturity Audit ===")
    pr_df = step2_res["pr_df_reconciled"]
    sig_df = step2_res["sig_df_merged"]
    repo_commit_cache = step2_res["repo_commit_cache"]
    pr_shas_extra = step2_res["pr_shas_extra"]

    # Load baseline jev_git_commits.parquet (read-only) to preserve exact PR->SHA linkage
    base_commits_df = pd.read_parquet(paths.scratch_dir / "jev_pr_reviews" / "jev_git_commits.parquet")
    base_pr_shas: Dict[Tuple[str, int], List[str]] = defaultdict(list)
    for rname, pnum, sha in zip(base_commits_df["repo_full_name"], base_commits_df["pr_number"], base_commits_df["sha"]):
        if pd.notna(pnum) and sha:
            base_pr_shas[(str(rname).lower(), int(pnum))].append(str(sha))

    con = duckdb.connect()
    con.register("prs_tbl", pr_df)
    con.register("sig_tbl", sig_df)
    clean_origin_sql = clean_jev_author_origin_sql("p.author_login", "p.author_origin")

    q_merged = f"""
    WITH pr_sig AS (
        SELECT
            LOWER(repo_full_name) AS repo_low,
            pr_number,
            ARG_MIN(bot_family, created_at) AS bot_family,
            MAX(CASE
                WHEN LOWER(COALESCE(overall_verdict, '')) IN (
                    'warn', 'fail', 'flagged', 'issues_found', 'warning',
                    'high_risk', 'action_required', 'changes_requested', 'block', 'needs_attention'
                ) OR COALESCE(alerts_count, 0) > 0 THEN 1 ELSE 0 END
            ) AS is_flagged
        FROM sig_tbl
        WHERE is_jev_signal
          AND LOWER(repo_full_name) != 'optomachina/overdrafter'
          AND bot_family LIKE 'jev_%'
        GROUP BY 1, 2
    )
    SELECT
        p.repo_full_name,
        p.pr_number,
        {clean_origin_sql} AS author_origin,
        CAST(p.merged_at AS VARCHAR) AS merged_at,
        COALESCE(s.bot_family, 'no_jev_control') AS bot_family,
        CASE
            WHEN s.pr_number IS NULL THEN 'No_Jev_Control'
            WHEN s.is_flagged = 1 THEN 'Jev_Flagged'
            ELSE 'Jev_Clean'
        END AS jev_arm,
        COALESCE(p.merge_source, '') AS merge_source
    FROM prs_tbl p
    LEFT JOIN pr_sig s ON LOWER(p.repo_full_name) = s.repo_low AND p.pr_number = s.pr_number
    WHERE COALESCE(CAST(p.merged_at AS VARCHAR), '') != ''
      AND LOWER(p.repo_full_name) != 'optomachina/overdrafter'
      AND {clean_origin_sql} IN ('Human_Engineer', 'Coding_Agent')
    """
    merged_rows = con.execute(q_merged).fetchall()
    by_repo_low: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rname, pnum, a_orig, m_at, b_fam, j_arm, m_src in merged_rows:
        rlow = str(rname).lower()
        if rlow not in repo_commit_cache:
            continue
        shas = list(base_pr_shas.get((rlow, int(pnum)), []))
        for s in pr_shas_extra.get((rlow, int(pnum)), []):
            if s not in shas:
                shas.append(s)
        by_repo_low[rlow].append({
            "repo_full_name": str(rname),
            "pr_number": int(pnum),
            "author_origin": str(a_orig),
            "merged_at": str(m_at),
            "bot_family": str(b_fam),
            "jev_arm": str(j_arm),
            "merge_source": str(m_src),
            "pr_shas": shas,
        })

    snapshot_dt = datetime.datetime.now(datetime.timezone.utc)
    szz_rows: List[Dict[str, Any]] = []

    for rlow, prs in sorted(by_repo_low.items()):
        commits, pr_num_to_cands, sha_to_idx, _ = repo_commit_cache[rlow]
        if not commits:
            continue
        max_repo_dt = commits[-1]["dt"]
        for pr in prs:
            c_idx, _ = resolve_commit_index_for_pr(pr, commits, pr_num_to_cands, sha_to_idx)
            if c_idx is None:
                continue
            merged_dt = parse_iso_ts(pr["merged_at"]) or commits[c_idx]["dt"]
            szz = _score_pr_szz_in_history(commits, c_idx, merged_dt, max_repo_dt, snapshot_dt, pr["pr_number"])
            szz_rows.append({
                "repo_full_name": pr["repo_full_name"],
                "pr_number": pr["pr_number"],
                "author_origin": pr["author_origin"],
                "merged_at": pr["merged_at"],
                "merge_source": pr["merge_source"],
                "repo_max_commit_utc": max_repo_dt.isoformat(),
                "bot_family": pr["bot_family"],
                "jev_arm": pr["jev_arm"],
                **szz,
            })

    szz_rows.sort(key=lambda x: (x["repo_full_name"].lower(), x["pr_number"]))
    if szz_rows:
        _write_csv(paths.tables_dir / "track1_p19c_jev_nov28_szz_ledger.csv", list(szz_rows[0].keys()), szz_rows)

    def _summarize_window(horizon_col: str, bug_col: str, cold_only: bool) -> Dict[str, Any]:
        sub = [
            x for x in szz_rows
            if x[horizon_col] == 1 and (not cold_only or x["pre_pr_30d_hotspot_fixes"] == 0)
        ]
        by_arm: Dict[str, Dict[str, Any]] = {}
        for arm in ("Jev_Flagged", "Jev_Clean", "No_Jev_Control"):
            grp = [x for x in sub if x["jev_arm"] == arm]
            k = sum(int(x[bug_col]) for x in grp)
            n = len(grp)
            by_arm[arm] = {
                "n": n,
                "bugs_k": k,
                "szz_pct": round(100.0 * k / n, 2) if n else 0.0,
                "ci95": [round(100.0 * v, 2) for v in wilson_ci(k, n)],
            }
        st_fc, st_jn = [], []
        for rn in sorted({x["repo_full_name"].lower() for x in sub}):
            r_sub = [x for x in sub if x["repo_full_name"].lower() == rn]
            fl = [x for x in r_sub if x["jev_arm"] == "Jev_Flagged"]
            cl = [x for x in r_sub if x["jev_arm"] == "Jev_Clean"]
            ja = fl + cl
            nc = [x for x in r_sub if x["jev_arm"] == "No_Jev_Control"]
            if fl and cl:
                a = sum(int(x[bug_col]) for x in fl)
                c = sum(int(x[bug_col]) for x in cl)
                st_fc.append((a, len(fl) - a, c, len(cl) - c))
            if ja and nc:
                a = sum(int(x[bug_col]) for x in ja)
                c = sum(int(x[bug_col]) for x in nc)
                st_jn.append((a, len(ja) - a, c, len(nc) - c))

        af, ac = by_arm["Jev_Flagged"], by_arm["Jev_Clean"]
        nf, kf, nc, kc = af["n"], af["bugs_k"], ac["n"], ac["bugs_k"]
        if nf > 0 and nc > 0:
            pc, pf = kc / nc, kf / nf
            fp = fisher_exact_2x2(kc, nc, kf, nf)
            exact_pwr = round(100.0 * _fast_exact_fisher_power(pc, nc, pf, nf), 2)
            h_req_80, asym_dn, asym_up = _asymptotic_mde_80(pc, nc, nf)
            fish_dn = _fast_exact_fisher_mde_80(pc, nc, nf, "down")
            fish_up = _fast_exact_fisher_mde_80(pc, nc, nf, "up")
        else:
            fp, exact_pwr, h_req_80, asym_dn, asym_up, fish_dn, fish_up = 1.0, 0.0, 0.0, None, None, None, None

        return {
            "arms": by_arm,
            "mh_flagged_vs_clean": mantel_haenszel_2x2(st_fc),
            "mh_jev_any_vs_no_jev": mantel_haenszel_2x2(st_jn),
            "crude_flagged_vs_clean_fisher_p": fp,
            "exact_fisher_power_pct": exact_pwr,
            "cohens_h_required_80pct": h_req_80,
            "asymptotic_mde_80_down_pp": asym_dn,
            "asymptotic_mde_80_up_pp": asym_up,
            "exact_fisher_mde_80_down_pp": fish_dn,
            "exact_fisher_mde_80_up_pp": fish_up,
        }

    window_specs = [
        ("active_repo_horizon_14d_all", "uncensored_14d", "szz_bugfix_14d", False),
        ("active_repo_horizon_14d_cold", "uncensored_14d", "szz_bugfix_14d", True),
        ("active_repo_horizon_30d_all", "uncensored_30d", "szz_bugfix_30d", False),
        ("active_repo_horizon_30d_cold", "uncensored_30d", "szz_bugfix_30d", True),
        ("snapshot_horizon_14d_all", "uncensored_14d_snapshot", "szz_bugfix_14d", False),
        ("snapshot_horizon_14d_cold", "uncensored_14d_snapshot", "szz_bugfix_14d", True),
        ("snapshot_horizon_30d_all", "uncensored_30d_snapshot", "szz_bugfix_30d", False),
        ("snapshot_horizon_30d_cold", "uncensored_30d_snapshot", "szz_bugfix_30d", True),
    ]
    windows = {k: _summarize_window(hc, bc, co) for k, hc, bc, co in window_specs}

    # Apply BH-FDR across the 8 horizon Flagged-vs-Clean MH p-values
    w_keys = [k for k, _, _, _ in window_specs]
    mh_q = bh_fdr([windows[k]["mh_flagged_vs_clean"]["p_value"] for k in w_keys])
    for k, qv in zip(w_keys, mh_q):
        windows[k]["mh_flagged_vs_clean_bh_q"] = float(qv)

    # Per-repo maturity breakdown
    per_repo_maturity = []
    for rn in sorted({x["repo_full_name"] for x in szz_rows if x["jev_arm"] != "No_Jev_Control"}):
        sub_r = [x for x in szz_rows if x["repo_full_name"] == rn and x["jev_arm"] != "No_Jev_Control"]
        per_repo_maturity.append({
            "repo_full_name": rn,
            "repo_max_commit_utc": sub_r[0]["repo_max_commit_utc"],
            "jev_merged_linked": len(sub_r),
            "active_14d_n": sum(x["uncensored_14d"] for x in sub_r),
            "active_30d_n": sum(x["uncensored_30d"] for x in sub_r),
            "snapshot_14d_n": sum(x["uncensored_14d_snapshot"] for x in sub_r),
            "snapshot_30d_n": sum(x["uncensored_30d_snapshot"] for x in sub_r),
            "active_30d_cold_n": sum(1 for x in sub_r if x["uncensored_30d"] == 1 and x["pre_pr_30d_hotspot_fixes"] == 0),
        })

    # Load Nov-24 p18 M4 baseline for explicit Nov-24 vs Nov-28 comparison
    p18_path = paths.results_dir / "track1_tse_hardening_results.json"
    nov24_vs_nov28 = []
    if p18_path.exists():
        p18_m4 = json.loads(p18_path.read_text(encoding="utf-8"))["module4_jev_subregime_and_30d_szz"]["refreshed_bare_git_szz"]
        for hk in (
            "active_repo_horizon_14d_all",
            "active_repo_horizon_14d_cold",
            "active_repo_horizon_30d_all",
            "active_repo_horizon_30d_cold",
            "snapshot_horizon_30d_all",
            "snapshot_horizon_30d_cold",
        ):
            o = p18_m4[hk]["arms"]
            n = windows[hk]["arms"]
            o_jev = o["Jev_Flagged"]["n"] + o["Jev_Clean"]["n"]
            n_jev = n["Jev_Flagged"]["n"] + n["Jev_Clean"]["n"]
            nov24_vs_nov28.append({
                "horizon": hk,
                "nov24_jev_flagged_n": o["Jev_Flagged"]["n"],
                "nov24_jev_clean_n": o["Jev_Clean"]["n"],
                "nov24_jev_total_n": o_jev,
                "nov28_jev_flagged_n": n["Jev_Flagged"]["n"],
                "nov28_jev_clean_n": n["Jev_Clean"]["n"],
                "nov28_jev_total_n": n_jev,
                "delta_jev_total_n": n_jev - o_jev,
                "nov28_mh_flagged_vs_clean_or": windows[hk]["mh_flagged_vs_clean"]["or_mh"],
                "nov28_mh_flagged_vs_clean_p": windows[hk]["mh_flagged_vs_clean"]["p_value"],
                "nov28_exact_fisher_power_pct": windows[hk]["exact_fisher_power_pct"],
            })

    log.info(
        "Step 3 Complete: %d repos linked, %d merged PRs (%d Jev-signaled) | "
        "Active-30d Jev=%d+%d | Active-14d Jev=%d+%d | Snapshot-30d Jev=%d+%d",
        len({x["repo_full_name"] for x in szz_rows}),
        len(szz_rows),
        sum(1 for x in szz_rows if x["jev_arm"] != "No_Jev_Control"),
        windows["active_repo_horizon_30d_all"]["arms"]["Jev_Flagged"]["n"],
        windows["active_repo_horizon_30d_all"]["arms"]["Jev_Clean"]["n"],
        windows["active_repo_horizon_14d_all"]["arms"]["Jev_Flagged"]["n"],
        windows["active_repo_horizon_14d_all"]["arms"]["Jev_Clean"]["n"],
        windows["snapshot_horizon_30d_all"]["arms"]["Jev_Flagged"]["n"],
        windows["snapshot_horizon_30d_all"]["arms"]["Jev_Clean"]["n"],
    )

    return {
        "snapshot_utc": snapshot_dt.isoformat(),
        "isolated_clones_scope": "Active Jev adopter bare clones in git_clones_jev/ (zero writes to scratch/git_clones/)",
        "total_jev_adopter_repos_linked": len({x["repo_full_name"] for x in szz_rows}),
        "total_merged_prs_linked": len(szz_rows),
        "total_jev_signaled_prs_linked": sum(1 for x in szz_rows if x["jev_arm"] != "No_Jev_Control"),
        "windows": windows,
        "per_repo_maturity": per_repo_maturity,
        "nov24_p18_vs_nov28_p19c_comparison": nov24_vs_nov28,
    }


# ---------------------------------------------------------------------------
# Report Generator & Master Entrypoint
# ---------------------------------------------------------------------------


def _render_markdown_report(res: Dict[str, Any]) -> str:
    fm = yaml_frontmatter(
        title="Track 1 Pillar-3 Wild TypeSafe Jev Nov-28 GHArchive Refresh, Sub-Regime Power, & SZZ Maturity Report",
        intent="Reports the zero-API public GHArchive delta harvest (2026-11-19 to 2026-11-28), deduplicated Nov-28 TypeSafe Jev sub-regime merge deterrence and exact Fisher power/80%-MDE audit, and isolated Nov-28 bare-git 14d/30d SZZ maturity comparison against Nov-24 (p18 M4).",
        doc_type="study-protocol",
        status="active",
        skills=["empirical-methodologist", "skeptic-architect"],
    )
    m = res["step1_gharchive_harvest"]["manifest"]
    s19 = res["step2_corpus_merge"]["nov19_baseline_stats"]
    s28 = res["step2_corpus_merge"]["nov28_merged_stats"]
    sr = res["step2_corpus_merge"]["subregime_reconciled_nov28"]
    s3 = res["step3_szz_maturity"]

    lines = [
        fm,
        "# Track 1 — Wild `TypeSafe Jev` `2026-11-28` Refresh, Sub-Regime Power, & Bare-Git SZZ Maturity",
        "",
        f"**Generated UTC:** `{res['generated_at_utc']}`  ",
        "**Script:** `src/pipelines/p19c_track1_jev_nov28_refresh.py` (Zero Data Fabrication · Zero GitHub/LLM API Keys · Isolated `scratch/jev_pr_reviews_track1_nov28/`)  ",
        "",
        "---",
        "",
        "## 1. Step 1 — Zero-API Public GHArchive Delta Harvest (`2026-11-19-00` .. `2026-11-28-20` UTC)",
        f"- **Hourly Slices Streamed in Memory:** `{m['hours_fetched_200']} / {m['hours_requested']}` (`HTTP 200`, skipped 404: `{len(m['hours_skipped_404'])}`, failed: `{len(m['hours_failed'])}`).",
        f"- **Global GHArchive Firehose Volume:** `{m['total_github_events_streamed']:,}` total GitHub events (`~{m['mean_events_per_hour']:,.1f}` events/hr — substantially lower than historical 164k/hr baselines, explaining why bare-git mainline sync caught additional Sentry merges missed by the stream).",
        f"- **Matched Events Persisted:** `{m['matched_events_persisted']:,}` (`{m['delta_distinct_prs']:,}` delta PRs, `{m['delta_distinct_comments']:,}` comments, `{m['delta_distinct_formal_reviews']:,}` reviews).",
        f"- **Newly Discovered Global `TypeSafe Jev` Adopter Repos (`{len(m['newly_discovered_jev_repos'])}`):**",
    ]
    for rname, meta in m["newly_discovered_jev_repos"].items():
        lines.append(f"  - `{rname}`: `{meta['distinct_jev_prs']}` Jev PRs (`{meta['jev_signal_events']}` events, patterns=`{', '.join(meta['patterns'])}`)")

    lines.extend([
        "",
        "---",
        "",
        "## 2. Step 2 — Nov-19 vs. Nov-28 Jev Corpus Growth & Sub-Regime Exact Fisher Power",
        "| Metric | Nov-19 Baseline (`p00`) | Nov-28 GHArchive + BareGit Reconciled (`p19c`) | Delta |",
        "| :--- | :---: | :---: | :---: |",
        f"| Total Tracked Repos | `{s19['total_repos']}` | `{s28['total_repos']}` | `+{s28['total_repos'] - s19['total_repos']}` |",
        f"| Total PRs | `{s19['total_prs']:,}` | `{s28['total_prs']:,}` | `+{s28['total_prs'] - s19['total_prs']:,}` |",
        f"| Total Merged PRs | `{s19['total_merged_prs']:,}` | `{s28['total_merged_prs_reconciled']:,}` (`{s28['total_merged_prs_gharchive_only']:,}` GHArchive-only) | `+{s28['total_merged_prs_reconciled'] - s19['total_merged_prs']:,}` |",
        f"| Jev-Signaled PRs (excl. `Overdrafter`) | `{s19['total_jev_prs_excl_overdrafter']}` | `{s28['total_jev_prs_excl_overdrafter']}` | `+{s28['total_jev_prs_excl_overdrafter'] - s19['total_jev_prs_excl_overdrafter']}` |",
        f"| Jev-Signaled Adopter Repos (excl. `Overdrafter`) | `{s19['total_jev_repos_excl_overdrafter']}` | `{s28['total_jev_repos_excl_overdrafter']}` | `+{s28['total_jev_repos_excl_overdrafter'] - s19['total_jev_repos_excl_overdrafter']}` |",
        "",
        f"- **Mainline Reconciliation & Author-Origin Hygiene:** Bare-git mainline sync reconciled `{s28['baseline_or_delta_prs_merged_via_baregit_sync']}` merges across the cloned mirrors; `author_origin` is held strictly pre-merge (`author_login`, `author_type`, `head_ref`), preserving `{s28['baregit_coauthor_merged_only_diagnostic']}` merged-only mainline `Co-Authored-By:` trailer matches purely as a diagnostic without mutating `author_origin` (preventing 100%-merged survivorship bias).",
        "",
        "### Updated Sub-Regime Merge Deterrence & Exact Fisher Power + 80%-MDE (Reconciled Nov-28, Excl. `Overdrafter`)",
        "| Sub-Regime | Author Origin | Clean (`k/n`, `%`) | Flagged (`k/n`, `%`) | Shift (`pp`) | Fisher $p$ (BH-FDR $q$) | Exact Fisher Power | Power for `-23.34 pp` | Exact 80%-MDE (Down / Up) | Verdict |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    for c in sr["paired_subregime_contrasts"]:
        mde_str = f"{c['exact_fisher_mde_80_down_pp']} / {c['exact_fisher_mde_80_up_pp']} pp"
        lines.append(
            f"| `{c['bot_family']}` | `{c['author_origin']}` | `{c['clean_k_n']}` ({c['clean_merge_pct']}%) "
            f"| `{c['flagged_k_n']}` ({c['flagged_merge_pct']}%) | **{c['diff_pp_flagged_minus_clean']:+.2f}** "
            f"| `{c['fisher_p']:.4f}` (`q={c.get('bh_fdr_q', 1.0):.4f}`) "
            f"| **{c['exact_fisher_power_pct']}%** | **{c['exact_fisher_power_for_minus23_34pp_pct']}%** "
            f"| `{mde_str}` | `{c['power_classification']}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Step 3 — Isolated Nov-28 Bare-Git 14d & 30d SZZ Maturity (`git_clones_jev/`)",
        f"- **Snapshot UTC:** `{s3['snapshot_utc']}` | **Cloned Active Jev Adopter Repos Linked:** `{s3['total_jev_adopter_repos_linked']}` (`{s3['total_merged_prs_linked']:,}` merged PRs, `{s3['total_jev_signaled_prs_linked']}` Jev-signaled).",
        "",
        "| Horizon & Filter | `Jev_Flagged` (`k/n`, `%`) | `Jev_Clean` (`k/n`, `%`) | `No_Jev_Control` (`k/n`, `%`) | Within-Repo MH `Flagged vs Clean` (`OR`, $p$, BH-$q$) | Exact Power | Exact 80%-MDE |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for hkey, h in s3["windows"].items():
        af, ac, an = h["arms"]["Jev_Flagged"], h["arms"]["Jev_Clean"], h["arms"]["No_Jev_Control"]
        mfc = h["mh_flagged_vs_clean"]
        lines.append(
            f"| `{hkey}` | `{af['bugs_k']}/{af['n']}` ({af['szz_pct']}%) | `{ac['bugs_k']}/{ac['n']}` ({ac['szz_pct']}%) "
            f"| `{an['bugs_k']}/{an['n']}` ({an['szz_pct']}%) "
            f"| `{mfc['or_mh']}` (`p={mfc['p_value']:.3f}`, `q={h['mh_flagged_vs_clean_bh_q']:.3f}`, `{mfc['matched_strata']}`r) "
            f"| `{h['exact_fisher_power_pct']}%` | `{h['exact_fisher_mde_80_down_pp']} / {h['exact_fisher_mde_80_up_pp']} pp` |"
        )

    lines.extend([
        "",
        "### Explicit Nov-24 (`p18` M4) vs. Nov-28 (`p19c`) SZZ Uncensored Jev Sample Maturity",
        "| Horizon | Nov-24 `Flagged + Clean` (`Total`) | Nov-28 `Flagged + Clean` (`Total`) | Delta (`Jev` PRs) | Nov-28 Within-Repo `OR_MH` ($p$) | Exact Power |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for cmp_r in s3["nov24_p18_vs_nov28_p19c_comparison"]:
        lines.append(
            f"| `{cmp_r['horizon']}` | `{cmp_r['nov24_jev_flagged_n']} + {cmp_r['nov24_jev_clean_n']}` (**{cmp_r['nov24_jev_total_n']}**) "
            f"| `{cmp_r['nov28_jev_flagged_n']} + {cmp_r['nov28_jev_clean_n']}` (**{cmp_r['nov28_jev_total_n']}**) "
            f"| **+{cmp_r['delta_jev_total_n']}** | `{cmp_r['nov28_mh_flagged_vs_clean_or']}` (`p={cmp_r['nov28_mh_flagged_vs_clean_p']:.3f}`) | `{cmp_r['nov28_exact_fisher_power_pct']}%` |"
        )

    lines.extend([
        "",
        "### Per-Repository Nov-28 SZZ Window Maturity Breakdown",
        "| Repository | `max_commit_utc` | Merged Jev | Active 14d | Active 30d | Active 30d Cold | Snapshot 14d | Snapshot 30d |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for rm in s3["per_repo_maturity"]:
        lines.append(
            f"| `{rm['repo_full_name']}` | `{rm['repo_max_commit_utc']}` | `{rm['jev_merged_linked']}` "
            f"| `{rm['active_14d_n']}` | `{rm['active_30d_n']}` | `{rm['active_30d_cold_n']}` "
            f"| `{rm['snapshot_14d_n']}` | `{rm['snapshot_30d_n']}` |"
        )

    return "\n".join(lines) + "\n"


def run_p19c(paths: Optional[PathConfig] = None, force_gharchive: bool = False) -> Dict[str, Any]:
    paths = paths or get_paths()
    paths.ensure_dirs()
    log, ts_log = setup_verbose_logger(
        "p19c_track1_jev_nov28_refresh",
        paths.logs_dir,
        cumulative_filename="pr_analysis_execution.log",
    )
    log.info("Starting Pipeline 19c (Track 1 Nov-28 TypeSafe Jev Refresh) (log=%s)", ts_log)

    nov28_dir = paths.scratch_dir / "jev_pr_reviews_track1_nov28"
    clones_dir = nov28_dir / "git_clones_jev"
    con = duckdb.connect()

    step1_res = run_step1_gharchive_harvest(con, paths, nov28_dir, log, force_gharchive=force_gharchive)
    step2_res = merge_nov28_corpus_and_analyze(con, paths, nov28_dir, clones_dir, step1_res, log)
    step3_res = run_step3_nov28_szz_maturity(paths, step2_res, log)

    # Strip large internal DataFrames/caches before JSON serialization
    step2_json = {
        k: v
        for k, v in step2_res.items()
        if k not in ("pr_df_reconciled", "sig_df_merged", "pr_shas_extra", "repo_commit_cache")
    }
    step1_json = {"manifest": step1_res["manifest"], "newly_discovered_jev_repos": step1_res["new_jev_summary"]}

    result = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope_contract": "Track 1 ONLY — Pillar 3 Wild TypeSafe Jev Nov-28 Refresh (Read-Only on scratch/jev_pr_reviews and scratch/git_clones)",
        "log_file": ts_log.name,
        "nov28_isolated_scratch_dir": str(nov28_dir),
        "step1_gharchive_harvest": step1_json,
        "step2_corpus_merge": step2_json,
        "step3_szz_maturity": step3_res,
    }

    out_json = paths.results_dir / "track1_p19c_jev_nov28_refresh_results.json"
    out_md = paths.results_dir / "TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(_render_markdown_report(result))

    log.info("Saved %s, %s, and CSV ledgers cleanly.", out_json.name, out_md.name)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline 19c: Track 1 Nov-28 TypeSafe Jev Refresh")
    parser.add_argument(
        "--force-gharchive",
        action="store_true",
        help="Re-stream all 237 GHArchive hourly slices even if cached JSONL + manifest exist.",
    )
    args = parser.parse_args()
    run_p19c(force_gharchive=bool(args.force_gharchive))


if __name__ == "__main__":
    main()
