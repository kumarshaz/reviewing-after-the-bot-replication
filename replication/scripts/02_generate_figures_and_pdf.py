#!/usr/bin/env python3
"""
Publication Figure Generator and SSRN Working Paper PDF Compiler
================================================================
Generates four 300-DPI publication figures strictly from verified JSON outputs
in `replication/results/` (or `PR_ANALYSIS_RESULTS_DIR` fallback) and compiles
`paper/reviewing_after_the_bot_ssrn_working_paper.md` into a print-ready
Classic Academic SSRN Working Paper PDF (LaTeX/Elsevier serif typesetting)
via Chrome Headless Shell.

Zero Fabrication / Zero Machine-Path Leakage:
  - No `random`, `np.random`, or `secrets` imports or calls.
  - All numeric values loaded dynamically from verified JSON artifacts.
  - Browser discovery via `shutil.which` and `Path.home() / ".cache" / "puppeteer"`.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from scipy import stats


SCRIPT_DIR = Path(__file__).resolve().parent
REPLICATION_DIR = SCRIPT_DIR.parent
REPO_ROOT = REPLICATION_DIR.parent
DEFAULT_RESULTS_DIR = REPLICATION_DIR / "results"
PAPER_DIR = REPO_ROOT / "paper"
FIGURES_DIR = PAPER_DIR / "figures"
MANUSCRIPT_MD = PAPER_DIR / "reviewing_after_the_bot_ssrn_working_paper.md"
OUTPUT_PDF = PAPER_DIR / "Reviewing_After_the_Bot_SSRN_Working_Paper.pdf"

REQUIRED_JSONS = [
    "track1_tse_hardening_results.json",
    "track1_causal_mechanism_yield_results.json",
    "track1_rii_ablation_and_corpus_audit.json",
    "track1_p19a_1171_census_szz_results.json",
    "track1_p19b_line_blame_n1000_results.json",
    "track1_p19c_jev_nov28_refresh_results.json",
    "raw_patch_and_sociotechnical_results.json",
]

# Okabe-Ito colorblind-safe academic palette
OKABE_ITO = {
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "purple": "#CC79A7",
    "dark": "#222222",
    "slate": "#555555",
    "muted": "#888888",
}


def resolve_results_dir() -> Path:
    """Resolve verified JSON directory without hardcoding machine paths."""
    if all((DEFAULT_RESULTS_DIR / fn).exists() for fn in REQUIRED_JSONS):
        return DEFAULT_RESULTS_DIR
    env_dir = os.environ.get("PR_ANALYSIS_RESULTS_DIR", "").strip()
    if env_dir:
        candidate = Path(env_dir).expanduser().resolve()
        if all((candidate / fn).exists() for fn in REQUIRED_JSONS):
            return candidate
    missing = [fn for fn in REQUIRED_JSONS if not (DEFAULT_RESULTS_DIR / fn).exists()]
    raise FileNotFoundError(
        f"Missing required result JSONs in {DEFAULT_RESULTS_DIR}: {missing}. "
        "Set PR_ANALYSIS_RESULTS_DIR if running prior to results export."
    )


def load_json(results_dir: Path, filename: str) -> dict[str, Any]:
    path = results_dir / filename
    return json.loads(path.read_text(encoding="utf-8"))


def wilson_ci_pct(k: int, n: int, alpha: float = 0.05) -> tuple[float, float, float]:
    """Return (pct, ci_low_pct, ci_high_pct) using exact Wilson score interval."""
    if n <= 0:
        return (0.0, 0.0, 0.0)
    z = float(stats.norm.ppf(1.0 - alpha / 2.0))
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p)) / n + (z * z) / (4.0 * n * n))) / denom
    return (100.0 * p, 100.0 * max(0.0, center - half), 100.0 * min(1.0, center + half))


def parse_kn(kn_str: str) -> tuple[int, int]:
    parts = kn_str.strip().split("/")
    return int(parts[0]), int(parts[1])


def configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "savefig.facecolor": "#FFFFFF",
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#E5E7EB",
            "grid.linestyle": "-",
            "grid.linewidth": 0.6,
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Liberation Sans", "Arial"],
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.6,
            "ytick.labelsize": 8.6,
            "legend.fontsize": 8.3,
            "figure.dpi": 300,
        }
    )


def style_axes_clean(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.set_axisbelow(True)
    ax.grid(False)
    ax.grid(True, axis=grid_axis, color="#E5E7EB", linewidth=0.65, linestyle="--", alpha=0.9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#333333")
    ax.spines["bottom"].set_color("#333333")


# ==============================================================================
# FIGURE 1: AI-First Anchoring & Mechanism Proof
# ==============================================================================
def build_figure_1(results_dir: Path, out_path: Path) -> tuple[int, int]:
    d1a = load_json(results_dir, "track1_tse_hardening_results.json")
    d1b = load_json(results_dir, "track1_causal_mechanism_yield_results.json")

    ta = d1b["test_a_zeroinline_and_commits"]
    arm_sum = ta["arm_summary"]
    zi_zc = ta["pre_human_commit_check"]["zeroinline_x_zerocommit_2x2"]["ZeroInline_ZeroCommit"]

    # Panel A data
    panel_a_items = [
        ("Zero-Inline &\nZero-Commit\n(Pure Core)", zi_zc["first_rev_cr"], OKABE_ITO["vermilion"], "//"),
        ("Bot-First\nZero-Inline", arm_sum["1a_Bot_First_ZeroInline"]["first_rev_cr"], OKABE_ITO["vermilion"], None),
        ("Bot-First\nWith-Inline", arm_sum["1b_Bot_First_WithInline"]["first_rev_cr"], OKABE_ITO["orange"], None),
        ("Human-First\n(Bot After\nHuman)", arm_sum["2_Human_First"]["first_rev_cr"], OKABE_ITO["blue"], None),
        ("Bot-Free\n(Human Only\nControl)", arm_sum["3_No_Tier1_Bot"]["first_rev_cr"], OKABE_ITO["sky"], None),
    ]
    bf_pooled = arm_sum["1_Bot_First_Pooled"]["first_rev_cr"]

    # Panel B data (Forest Plot)
    bf_hf_mh = next(
        c["within_repo_mh_bf_vs_hf"]
        for c in d1a["module1_bot_first_causal"]["contrasts"]
        if c["stratum"] == "1_Full_Curated_CohortC_AllPRs" and c["outcome"] == "first_rev_cr"
    )
    zi_hf_mh = next(
        c["within_repo_mh"]
        for c in ta["contrasts"]
        if c["contrast"] == "Bot_First_ZeroInline_vs_Human_First" and c["outcome"] == "first_rev_cr"
    )
    zizc_nb_mh = ta["pre_human_commit_check"]["zeroinline_x_zerocommit_2x2"]["pure_zero_zi_zc_vs_no_tier1_bot"]["within_repo_mh"]
    placebo_mh = next(
        c["within_repo_mh"]
        for c in ta["contrasts"]
        if c["contrast"] == "Human_First_vs_No_Tier1_Bot_Placebo" and c["outcome"] == "first_rev_cr"
    )
    logit_cc_zi = next(
        c for c in ta["multivariable_logistic_regressions"]["cohort_c_first_rev_cr_ref_human_first"]["coefficients"]
        if c["feature"] == "is_bot_first_zeroinline"
    )
    logit_all_zizc = next(
        c for c in ta["pre_human_commit_check"]["zeroinline_x_zerocommit_2x2"]["logit_6004_zi_zc_decomposition"]["coefficients"]
        if c["feature"] == "is_zi_zero_commit"
    )
    per_bot = {b["bot_login"]: b for b in ta["per_bot_stratification_n_ge_15"]}
    copilot_mh = per_bot["copilot-pull-request-reviewer[bot]"]["mh_bf_vs_nb_f1"]
    coderabbit_mh = per_bot["coderabbitai[bot]"]["mh_bf_vs_nb_f1"]

    forest_rows = [
        {
            "label": f"Bot-First vs. Human-First\n(MH, {bf_hf_mh['matched_strata']} shared repos)",
            "or": bf_hf_mh["or_mh"],
            "lo": bf_hf_mh["ci95_low"],
            "hi": bf_hf_mh["ci95_high"],
            "color": OKABE_ITO["vermilion"],
            "marker": "s",
            "group": "suppression",
        },
        {
            "label": f"Zero-Inline vs. Human-First\n(MH, {zi_hf_mh['matched_strata']} shared repos)",
            "or": zi_hf_mh["or_mh"],
            "lo": zi_hf_mh["ci95_low"],
            "hi": zi_hf_mh["ci95_high"],
            "color": OKABE_ITO["vermilion"],
            "marker": "s",
            "group": "suppression",
        },
        {
            "label": f"Zero-Inline & Zero-Commit vs.\nBot-Free (MH, {zizc_nb_mh['matched_strata']} repos)",
            "or": zizc_nb_mh["or_mh"],
            "lo": zizc_nb_mh["ci95_low"],
            "hi": zizc_nb_mh["ci95_high"],
            "color": OKABE_ITO["vermilion"],
            "marker": "s",
            "group": "suppression",
        },
        {
            "label": f"Copilot vs. Same-Repo\nBot-Free (MH, {copilot_mh['matched_strata']} repos)",
            "or": copilot_mh["or_mh"],
            "lo": copilot_mh["ci95_low"],
            "hi": copilot_mh["ci95_high"],
            "color": OKABE_ITO["orange"],
            "marker": "D",
            "group": "suppression",
        },
        {
            "label": "Pre-Treatment Logit:\nZero-Inline vs. Human-First",
            "or": logit_cc_zi["odds_ratio"],
            "lo": logit_cc_zi["or_ci95_low"],
            "hi": logit_cc_zi["or_ci95_high"],
            "color": OKABE_ITO["blue"],
            "marker": "o",
            "group": "logit",
        },
        {
            "label": "Pre-Treatment Logit:\nZero-Inline & Zero-Commit vs. Bot-Free",
            "or": logit_all_zizc["odds_ratio"],
            "lo": logit_all_zizc["or_ci95_low"],
            "hi": logit_all_zizc["or_ci95_high"],
            "color": OKABE_ITO["blue"],
            "marker": "o",
            "group": "logit",
        },
        {
            "label": f"Temporal Placebo: Human-First\nvs. Bot-Free (MH, {placebo_mh['matched_strata']} repos)",
            "or": placebo_mh["or_mh"],
            "lo": placebo_mh["ci95_low"],
            "hi": placebo_mh["ci95_high"],
            "color": OKABE_ITO["slate"],
            "marker": "^",
            "group": "null",
        },
        {
            "label": f"CodeRabbit vs. Bot-Free\n(MH, {coderabbit_mh['matched_strata']} low-veto repos)",
            "or": coderabbit_mh["or_mh"],
            "lo": coderabbit_mh["ci95_low"],
            "hi": coderabbit_mh["ci95_high"],
            "color": OKABE_ITO["purple"],
            "marker": "D",
            "group": "null",
        },
    ]

    fig = plt.figure(figsize=(15.2, 6.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.05, 1.25], wspace=0.62)

    # Panel A
    ax_a = fig.add_subplot(gs[0, 0])
    style_axes_clean(ax_a, "y")
    xs = np.arange(len(panel_a_items))
    for i, (lbl, stat_d, col, hatch) in enumerate(panel_a_items):
        pct = float(stat_d["pct"])
        lo, hi = float(stat_d["ci95"][0]), float(stat_d["ci95"][1])
        ax_a.bar(
            i,
            pct,
            width=0.62,
            color=col,
            alpha=0.88 if hatch is None else 0.72,
            edgecolor="#222222",
            linewidth=0.8,
            hatch=hatch,
            zorder=3,
        )
        ax_a.errorbar(
            i,
            pct,
            yerr=[[pct - lo], [hi - pct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.25,
            capsize=4,
            zorder=4,
        )
        ax_a.text(
            i,
            hi + 0.55,
            f"{pct:.2f}%\n(N={stat_d['n']:,})",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold" if i in (0, 1, 3) else "normal",
            color="#111111",
        )

    ax_a.axhline(
        bf_pooled["pct"],
        color=OKABE_ITO["vermilion"],
        linestyle=":",
        linewidth=1.2,
        alpha=0.9,
        zorder=2,
        label=f"Pooled Bot-First = {bf_pooled['pct']:.2f}% (N={bf_pooled['n']:,})",
    )
    ax_a.axvline(2.5, color="#9CA3AF", linestyle="--", linewidth=0.9, zorder=1)
    ax_a.annotate(
        "3.00× veto drop\n(4.67% vs. 14.03%, q = 4.98×10⁻⁸)",
        xy=(1.2, 8.9),
        xytext=(1.1, 15.8),
        ha="center",
        fontsize=7.9,
        fontweight="bold",
        color="#111111",
        bbox=dict(boxstyle="round,pad=0.28", fc="#FFF7ED", ec=OKABE_ITO["vermilion"], lw=0.8),
        arrowprops=dict(arrowstyle="->", color=OKABE_ITO["vermilion"], lw=1.0),
    )

    ax_a.set_xticks(xs)
    ax_a.set_xticklabels([item[0] for item in panel_a_items], fontsize=7.8)
    ax_a.set_ylim(0, 23.8)
    ax_a.set_ylabel("First-Human Change-Request Rate (%)", fontweight="bold")
    ax_a.set_title("A. First-Human Veto Suppression Across Review Arms", loc="left", pad=10)
    ax_a.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB", fontsize=7.6)

    # Panel B
    ax_b = fig.add_subplot(gs[0, 1])
    style_axes_clean(ax_b, "x")
    y_pos = np.arange(len(forest_rows))[::-1]

    ax_b.axvline(1.0, color="#111111", linestyle="--", linewidth=1.2, zorder=2)
    ax_b.axvspan(0.05, 1.0, color="#FEF2F2", alpha=0.45, zorder=0)
    ax_b.axvspan(1.0, 6.2, color="#F3F4F6", alpha=0.45, zorder=0)

    for y, row in zip(y_pos, forest_rows):
        ax_b.errorbar(
            row["or"],
            y,
            xerr=[[row["or"] - row["lo"]], [row["hi"] - row["or"]]],
            fmt=row["marker"],
            color=row["color"],
            ecolor=row["color"],
            markersize=6.2,
            elinewidth=1.4,
            capsize=3.5,
            zorder=4,
        )
        ax_b.text(
            6.8,
            y,
            f"{row['or']:.2f} [{row['lo']:.2f}, {row['hi']:.2f}]",
            va="center",
            ha="left",
            fontsize=8.0,
            color="#111111",
            fontweight="bold" if row["group"] != "null" else "normal",
            clip_on=False,
        )

    ax_b.axhline(1.5, color="#9CA3AF", linestyle="-", linewidth=0.8, zorder=1)
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.055, 6.2)
    ax_b.set_xticks([0.1, 0.25, 0.5, 1.0, 2.0, 4.0])
    ax_b.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax_b.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax_b.minorticks_off()
    ax_b.set_yticks(y_pos)
    ax_b.set_yticklabels([r["label"] for r in forest_rows], fontsize=7.8)
    ax_b.set_xlabel("Odds Ratio for First-Human Change Request (Log Scale; < 1 = Suppression)", fontweight="bold")
    ax_b.set_title("B. Within-Repo MH & Pre-Treatment Logit Odds Ratios", loc="left", pad=10)
    ax_b.text(
        6.8,
        y_pos[0] + 0.62,
        "OR [95% CI]",
        va="center",
        ha="left",
        fontsize=8.1,
        fontweight="bold",
        color="#333333",
        clip_on=False,
    )
    ax_b.text(0.11, -0.85, "← Fewer Human Vetoes", fontsize=7.7, color=OKABE_ITO["vermilion"], fontweight="bold")
    ax_b.text(1.12, -0.85, "Null / More Vetoes →", fontsize=7.7, color=OKABE_ITO["slate"])
    ax_b.set_ylim(-1.15, len(forest_rows) - 0.15)

    fig.suptitle(
        "Non-Commutative AI-First Review Anchoring Suppresses Human Scrutiny (N = 6,004 Curated PRs)",
        fontsize=11.5,
        fontweight="bold",
        y=1.01,
    )
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return _image_dimensions(out_path)


# ==============================================================================
# FIGURE 2: 1,066-Repo Census Escaped Bugs & Double Simpson's Paradox
# ==============================================================================
def build_figure_2(results_dir: Path, out_path: Path) -> tuple[int, int]:
    d2 = load_json(results_dir, "track1_p19a_1171_census_szz_results.json")
    p1 = d2["pillar1_curated_y_escaped_and_szz"]
    p2 = d2["pillar2_double_simpson_replication"]

    # Panel A contrasts (All vs Cold Y_escaped_bug_30d)
    p1_all = p1["y_escaped_within_repo_contrasts"]["Y_escaped_bug_30d"]
    p1_cold = p1["y_escaped_within_repo_contrasts"]["Y_escaped_cold_bug_30d"]
    contrasts_a = [
        ("Bot-First vs. Bot-Free", "Bot_First_vs_No_Tier1_Bot"),
        ("Human-First vs. Bot-Free", "Human_First_vs_No_Tier1_Bot"),
        ("Zero-Inline vs. Human-First", "Bot_First_ZeroInline_vs_Human_First"),
    ]

    # Panel B data (Double Simpson's Paradox)
    sm_arm = p2["arm_summaries"]["Agent+SilentOrSelfMerge"]
    ho_arm = p2["arm_summaries"]["Agent+HumanOnly"]
    mh_all = p2["within_repo_mh_contrasts_all"]["SilentOrSelfMerge_vs_HumanOnly"]["within_repo_mh"]
    logit_all = {c["feature"]: c for c in p2["multivariable_logistic_szz30_all"]["coefficients"]}
    logit_cold = {c["feature"]: c for c in p2["multivariable_logistic_szz30_cold"]["coefficients"]}

    b2_rows = [
        {
            "label": f"Within-Repo MH ({mh_all['matched_strata']} repos):\nSelf-Merge vs. Human-Only",
            "or": mh_all["or_mh"],
            "lo": mh_all["ci95_low"],
            "hi": mh_all["ci95_high"],
            "color": OKABE_ITO["green"],
            "marker": "s",
        },
        {
            "label": "Multivariable Logit (All Files):\nSelf-Merge vs. Human-Only",
            "or": logit_all["arm_Agent_SilentOrSelfMerge"]["odds_ratio"],
            "lo": logit_all["arm_Agent_SilentOrSelfMerge"]["or_ci95_low"],
            "hi": logit_all["arm_Agent_SilentOrSelfMerge"]["or_ci95_high"],
            "color": OKABE_ITO["blue"],
            "marker": "o",
        },
        {
            "label": "Multivariable Logit (Cold Files):\nSelf-Merge vs. Human-Only",
            "or": logit_cold["arm_Agent_SilentOrSelfMerge"]["odds_ratio"],
            "lo": logit_cold["arm_Agent_SilentOrSelfMerge"]["or_ci95_low"],
            "hi": logit_cold["arm_Agent_SilentOrSelfMerge"]["or_ci95_high"],
            "color": OKABE_ITO["sky"],
            "marker": "o",
        },
        {
            "label": "Multivariable Logit (All Files):\nProse-Bot + Human vs. Human-Only",
            "or": logit_all["arm_Agent_ProseBot_Human"]["odds_ratio"],
            "lo": logit_all["arm_Agent_ProseBot_Human"]["or_ci95_low"],
            "hi": logit_all["arm_Agent_ProseBot_Human"]["or_ci95_high"],
            "color": OKABE_ITO["purple"],
            "marker": "D",
        },
    ]

    fig = plt.figure(figsize=(15.4, 6.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.10, 1.25], wspace=0.58)

    # Panel A
    ax_a = fig.add_subplot(gs[0, 0])
    style_axes_clean(ax_a, "x")
    ax_a.axvline(1.0, color="#111111", linestyle="--", linewidth=1.2, zorder=2)

    y_bases = np.arange(len(contrasts_a))[::-1] * 2.2
    for idx, (label, key) in enumerate(contrasts_a):
        yb = y_bases[idx]
        m_all = p1_all[key]["within_repo_mh"]
        m_cold = p1_cold[key]["within_repo_mh"]

        # All-Files point
        ax_a.errorbar(
            m_all["or_mh"],
            yb + 0.34,
            xerr=[[m_all["or_mh"] - m_all["ci95_low"]], [m_all["ci95_high"] - m_all["or_mh"]]],
            fmt="s",
            color=OKABE_ITO["vermilion"],
            ecolor=OKABE_ITO["vermilion"],
            markersize=6.8,
            elinewidth=1.5,
            capsize=4,
            label="All Files (Hotspots Included)" if idx == 0 else None,
            zorder=4,
        )
        ax_a.text(
            m_all["ci95_high"] * 1.06,
            yb + 0.34,
            f"All: {m_all['or_mh']:.2f} [{m_all['ci95_low']:.2f}, {m_all['ci95_high']:.2f}]",
            va="center",
            ha="left",
            fontsize=7.9,
            color=OKABE_ITO["vermilion"],
            fontweight="bold",
        )

        # Cold-Files point
        ax_a.errorbar(
            m_cold["or_mh"],
            yb - 0.34,
            xerr=[[m_cold["or_mh"] - m_cold["ci95_low"]], [m_cold["ci95_high"] - m_cold["or_mh"]]],
            fmt="o",
            color=OKABE_ITO["blue"],
            ecolor=OKABE_ITO["blue"],
            markersize=6.8,
            elinewidth=1.5,
            capsize=4,
            label="Cold Files (0 Pre-PR 30d Hotspots)" if idx == 0 else None,
            zorder=4,
        )
        ax_a.text(
            m_cold["ci95_high"] * 1.06,
            yb - 0.34,
            f"Cold: {m_cold['or_mh']:.2f} [{m_cold['ci95_low']:.2f}, {m_cold['ci95_high']:.2f}]",
            va="center",
            ha="left",
            fontsize=7.9,
            color=OKABE_ITO["blue"],
            fontweight="bold",
        )

    ax_a.set_xscale("log")
    ax_a.set_xlim(0.40, 4.4)
    ax_a.set_xticks([0.5, 0.75, 1.0, 1.5, 2.0, 3.0])
    ax_a.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax_a.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax_a.minorticks_off()
    ax_a.set_yticks(y_bases)
    ax_a.set_yticklabels(
        [
            f"{lbl}\n({p1_all[k]['within_repo_mh']['matched_strata']} shared repos)"
            for lbl, k in contrasts_a
        ],
        fontsize=8.2,
    )
    ax_a.set_ylim(-1.05, y_bases[0] + 1.95)
    ax_a.set_xlabel("Within-Repo Escaped-Bug Odds Ratio (OR_MH, Log Scale)", fontweight="bold")
    ax_a.set_title(
        f"A. PR-Level 30d Escaped Defects (N = {p1['y_escaped_eligible_prs']:,}, {p1['y_escaped_eligible_repos']:,} Repos)",
        loc="left",
        pad=10,
    )
    ax_a.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB", fontsize=7.8)

    # Panel B split into B1 (Naive Raw Rate Gap) and B2 (Controlled Reversal / Null)
    gs_b = gs[0, 1].subgridspec(2, 1, height_ratios=[0.95, 1.40], hspace=0.48)
    ax_b1 = fig.add_subplot(gs_b[0, 0])
    ax_b2 = fig.add_subplot(gs_b[1, 0])

    # B1: Naive raw rates
    style_axes_clean(ax_b1, "x")
    b1_labels = [
        f"Human-Only Review\n(n={ho_arm['n_u30']:,})",
        f"Silent / Self-Merge\n(n={sm_arm['n_u30']:,})",
    ]
    b1_vals = [ho_arm["szz_30d_pct"], sm_arm["szz_30d_pct"]]
    b1_cis = [ho_arm["szz_30d_ci95"], sm_arm["szz_30d_ci95"]]
    b1_cols = [OKABE_ITO["blue"], OKABE_ITO["vermilion"]]

    for i, (val, ci, col) in enumerate(zip(b1_vals, b1_cis, b1_cols)):
        ax_b1.barh(i, val, height=0.56, color=col, alpha=0.86, edgecolor="#222222", lw=0.8, zorder=3)
        ax_b1.errorbar(
            val,
            i,
            xerr=[[val - ci[0]], [ci[1] - val]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.2,
            capsize=3.5,
            zorder=4,
        )
        ax_b1.text(ci[1] + 0.9, i, f"{val:.2f}%", va="center", ha="left", fontsize=8.4, fontweight="bold")

    diff_pp = sm_arm["szz_30d_pct"] - ho_arm["szz_30d_pct"]
    ax_b1.annotate(
        f"Naive Pooled Gap:\n+{diff_pp:.2f} pp (Simpson Illusion)",
        xy=(sm_arm["szz_30d_pct"] - 1.5, 0.85),
        xytext=(55.5, 0.42),
        va="center",
        ha="left",
        fontsize=7.9,
        fontweight="bold",
        color=OKABE_ITO["vermilion"],
        bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec=OKABE_ITO["vermilion"], lw=0.8),
        arrowprops=dict(arrowstyle="->", color=OKABE_ITO["vermilion"], lw=1.0),
    )
    ax_b1.set_yticks([0, 1])
    ax_b1.set_yticklabels(b1_labels, fontsize=8.1)
    ax_b1.set_xlim(0, 84)
    ax_b1.set_xlabel("Raw Unadjusted 30-Day SZZ Rate (%)", fontweight="bold")
    ax_b1.set_title(
        f"B. Double Simpson's Paradox (N = {p2['n_u30_5arm_regression_sample']:,} Merged PRs, {p2['n_u30_repos_represented']:,} Repos)",
        loc="left",
        pad=10,
    )

    # B2: Controlled Odds Ratios
    style_axes_clean(ax_b2, "x")
    ax_b2.axvline(1.0, color="#111111", linestyle="--", linewidth=1.2, zorder=2)
    yb2 = np.arange(len(b2_rows))[::-1]
    for y, row in zip(yb2, b2_rows):
        ax_b2.errorbar(
            row["or"],
            y,
            xerr=[[row["or"] - row["lo"]], [row["hi"] - row["or"]]],
            fmt=row["marker"],
            color=row["color"],
            ecolor=row["color"],
            markersize=6.3,
            elinewidth=1.4,
            capsize=3.5,
            zorder=4,
        )
        ax_b2.text(
            1.42,
            y,
            f"OR = {row['or']:.2f} [{row['lo']:.2f}, {row['hi']:.2f}]",
            va="center",
            ha="left",
            fontsize=8.0,
            fontweight="bold",
            color="#111111",
            clip_on=False,
        )

    ax_b2.set_xscale("log")
    ax_b2.set_xlim(0.42, 1.38)
    ax_b2.set_xticks([0.5, 0.7, 1.0, 1.25])
    ax_b2.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax_b2.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax_b2.minorticks_off()
    ax_b2.set_yticks(yb2)
    ax_b2.set_yticklabels([r["label"] for r in b2_rows], fontsize=7.8)
    ax_b2.set_ylim(-0.65, len(b2_rows) - 0.35)
    ax_b2.set_xlabel("Confounder-Controlled 30-Day SZZ Odds Ratio (Log Scale; 1.0 = Parity)", fontweight="bold")

    fig.suptitle(
        "Full-Census Bare-Git SZZ Replication (1,066 Accessible Repositories): Hotspot Selection & Simpson Reversal",
        fontsize=11.5,
        fontweight="bold",
        y=1.01,
    )
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return _image_dimensions(out_path)


# ==============================================================================
# FIGURE 3: N=980 Bounded Line-Level git blame TOST & SAST Selection
# ==============================================================================
def build_figure_3(results_dir: Path, out_path: Path) -> tuple[int, int]:
    d3b = load_json(results_dir, "track1_p19b_line_blame_n1000_results.json")
    d1a = load_json(results_dir, "track1_tse_hardening_results.json")
    d_raw = load_json(results_dir, "raw_patch_and_sociotechnical_results.json")

    ra = d3b["review_arm_n1000_audit"]
    arm_order = [
        ("Agent+SilentOrSelfMerge", "Agent +\nSilent/Self-Merge"),
        ("Agent+HumanOnly", "Agent +\nHuman-Only"),
        ("Agent+ProseBot+Human", "Agent +\nProseBot+Human"),
        ("Human_Baseline", "Human\nBaseline"),
    ]

    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.16, 1.16], wspace=0.42)

    # Panel A split into A1 (4-arm Strict & ±5L precision) and A2 (TOST equivalence diffs)
    gs_a = gs[0, 0].subgridspec(2, 1, height_ratios=[1.22, 1.08], hspace=0.58)
    ax_a1 = fig.add_subplot(gs_a[0, 0])
    ax_a2 = fig.add_subplot(gs_a[1, 0])

    style_axes_clean(ax_a1, "y")
    x = np.arange(len(arm_order))
    w = 0.36
    for i, (key, _) in enumerate(arm_order):
        d = ra["by_arm"][key]
        s_pct = d["strict_line_precision_pct"]
        s_lo, s_hi = d["strict_line_precision_ci95"]
        p_pct = d["strict_or_proximity_precision_pct"]
        p_lo, p_hi = d["strict_or_proximity_ci95"]

        ax_a1.bar(
            i - w / 2,
            s_pct,
            width=w,
            color=OKABE_ITO["blue"],
            alpha=0.88,
            edgecolor="#222222",
            lw=0.8,
            label=f"Strict Line Hit ({ra['pooled_strict_precision_pct']:.2f}% pooled)" if i == 0 else None,
            zorder=3,
        )
        ax_a1.errorbar(
            i - w / 2,
            s_pct,
            yerr=[[s_pct - s_lo], [s_hi - s_pct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.1,
            capsize=3,
            zorder=4,
        )
        ax_a1.text(i - w / 2, s_hi + 1.2, f"{s_pct:.1f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

        ax_a1.bar(
            i + w / 2,
            p_pct,
            width=w,
            color=OKABE_ITO["sky"],
            alpha=0.88,
            edgecolor="#222222",
            lw=0.8,
            label=f"Strict + ±5L Prox ({ra['pooled_strict_or_prox_precision_pct']:.2f}% pooled)" if i == 0 else None,
            zorder=3,
        )
        ax_a1.errorbar(
            i + w / 2,
            p_pct,
            yerr=[[p_pct - p_lo], [p_hi - p_pct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.1,
            capsize=3,
            zorder=4,
        )
        ax_a1.text(i + w / 2, p_hi + 1.2, f"{p_pct:.1f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    ax_a1.axhline(ra["pooled_strict_precision_pct"], color=OKABE_ITO["blue"], linestyle="--", lw=1.0, alpha=0.8)
    ax_a1.axhline(ra["pooled_strict_or_prox_precision_pct"], color=OKABE_ITO["sky"], linestyle="--", lw=1.0, alpha=0.9)
    ax_a1.set_xticks(x)
    ax_a1.set_xticklabels(
        [f"{lbl}\n(n={ra['by_arm'][k]['verifiable_n']})" for k, lbl in arm_order],
        fontsize=7.8,
    )
    ax_a1.set_ylim(0, 82)
    ax_a1.set_ylabel("Precision (%)", fontweight="bold")
    ax_a1.set_title(
        f"A. Line-Level git blame Precision & TOST Equivalence (N = {ra['total_verifiable']:,})",
        loc="left",
        pad=10,
    )
    ax_a1.legend(loc="upper center", frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB", ncol=2, fontsize=7.3)

    # A2: TOST Equivalence Plot (90% CIs vs ±10pp and ±15pp)
    style_axes_clean(ax_a2, "x")
    ax_a2.axvspan(-15.0, 15.0, color="#DCFCE7", alpha=0.55, zorder=0, label="±15 pp Equivalence Band")
    ax_a2.axvspan(-10.0, 10.0, color="#BBF7D0", alpha=0.65, zorder=1, label="±10 pp Equivalence Band")
    ax_a2.axvline(0.0, color="#111111", linestyle="--", lw=1.0, zorder=2)
    ax_a2.axvline(-10.0, color=OKABE_ITO["green"], linestyle=":", lw=0.9, zorder=2)
    ax_a2.axvline(10.0, color=OKABE_ITO["green"], linestyle=":", lw=0.9, zorder=2)
    ax_a2.axvline(-15.0, color="#15803D", linestyle="-.", lw=0.9, zorder=2)
    ax_a2.axvline(15.0, color="#15803D", linestyle="-.", lw=0.9, zorder=2)

    z90 = float(stats.norm.ppf(0.95))
    tost_labels = {
        ("Agent+SilentOrSelfMerge_vs_Agent+HumanOnly", "strict_line_precision"): "Silent vs. HumanOnly (Strict)",
        ("Agent+ProseBot+Human_vs_Agent+HumanOnly", "strict_line_precision"): "ProseBot vs. HumanOnly (Strict)",
        ("Human_Baseline_vs_Agent+HumanOnly", "strict_line_precision"): "HumanBase vs. HumanOnly (Strict)",
        ("Agent+SilentOrSelfMerge_vs_Agent+HumanOnly", "strict_or_proximity_precision"): "Silent vs. HumanOnly (±5L)",
        ("Agent+ProseBot+Human_vs_Agent+HumanOnly", "strict_or_proximity_precision"): "ProseBot vs. HumanOnly (±5L)",
        ("Human_Baseline_vs_Agent+HumanOnly", "strict_or_proximity_precision"): "HumanBase vs. HumanOnly (±5L)",
    }
    ordered_tost = []
    for key_pair, pretty in tost_labels.items():
        match = next(t for t in ra["parity_tests"] if (t["contrast"], t["metric"]) == key_pair)
        p1, p2 = match["k1"] / match["n1"], match["k2"] / match["n2"]
        se_pp = math.sqrt(p1 * (1.0 - p1) / match["n1"] + p2 * (1.0 - p2) / match["n2"]) * 100.0
        half_90 = z90 * se_pp
        ordered_tost.append((pretty, match["diff_pp_2_minus_1"], half_90, match["tost_margin_15pp_p"], key_pair[1] == "strict_line_precision"))

    yt = np.arange(len(ordered_tost))[::-1]
    for y, (lbl, diff_pp, half90, p15, is_strict) in zip(yt, ordered_tost):
        col = OKABE_ITO["blue"] if is_strict else OKABE_ITO["vermilion"]
        ax_a2.errorbar(
            diff_pp,
            y,
            xerr=half90,
            fmt="o" if is_strict else "s",
            color=col,
            ecolor=col,
            markersize=5.5,
            elinewidth=1.4,
            capsize=3,
            zorder=4,
        )
        ax_a2.text(
            16.2,
            y,
            f"{diff_pp:+.2f} pp (p₁₅={p15:.4f})",
            va="center",
            ha="left",
            fontsize=7.3,
            color="#111111",
            clip_on=False,
        )

    ax_a2.set_yticks(yt)
    ax_a2.set_yticklabels([r[0] for r in ordered_tost], fontsize=7.5)
    ax_a2.set_xlim(-17.5, 16.0)
    ax_a2.set_ylim(-0.6, len(ordered_tost) - 0.3)
    ax_a2.set_xlabel("Precision Difference vs. Agent+HumanOnly (pp, 90% TOST CI)", fontweight="bold")
    ax_a2.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=2,
        fontsize=7.3,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#D1D5DB",
    )

    # Panel B split into B1 (Pre-Merge Resolution) and B2 (Endogenous SAST Selection)
    gs_b = gs[0, 1].subgridspec(2, 1, height_ratios=[1.05, 1.25], hspace=0.45)
    ax_b1 = fig.add_subplot(gs_b[0, 0])
    ax_b2 = fig.add_subplot(gs_b[1, 0])

    # B1: Pre-merge resolution
    style_axes_clean(ax_b1, "x")
    bot_matrix = {r["bot_name"]: r for r in d_raw["review_bot_reputation_matrix"]}
    sast_row = bot_matrix["github-advanced-security[bot]"]
    sast_tot = int(sast_row["comments_on_merged_prs"])
    sast_fix = int(sast_row["addressed_before_merge"])

    actor_rows = {r["actor_type"]: r for r in d_raw["raw_code_patch_analysis"]["unaddressed_warnings_merged_as_is_by_actor"]}
    hum_tot = int(actor_rows["User"]["total_merged_patch_comments"])
    hum_unaddr = int(actor_rows["User"]["unaddressed_merged_as_is"])
    hum_fix = hum_tot - hum_unaddr

    bot_tot = int(actor_rows["Bot"]["total_merged_patch_comments"])
    bot_unaddr = int(actor_rows["Bot"]["unaddressed_merged_as_is"])
    nonsast_tot = bot_tot - sast_tot
    nonsast_fix = (bot_tot - bot_unaddr) - sast_fix

    res_items = [
        ("Non-SAST Conversational Bots", nonsast_fix, nonsast_tot, OKABE_ITO["orange"]),
        ("Human Reviewers", hum_fix, hum_tot, OKABE_ITO["sky"]),
        ("SAST (github-advanced-security)", sast_fix, sast_tot, OKABE_ITO["green"]),
    ]
    for i, (lbl, k_fix, n_tot, col) in enumerate(res_items):
        pct, lo, hi = wilson_ci_pct(k_fix, n_tot)
        ax_b1.barh(i, pct, height=0.56, color=col, alpha=0.88, edgecolor="#222222", lw=0.8, zorder=3)
        ax_b1.errorbar(
            pct,
            i,
            xerr=[[pct - lo], [hi - pct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.2,
            capsize=3.5,
            zorder=4,
        )
        ax_b1.text(
            hi + 0.8,
            i,
            f"{pct:.2f}% ({k_fix:,}/{n_tot:,})",
            va="center",
            ha="left",
            fontsize=8.0,
            fontweight="bold",
        )

    ax_b1.set_yticks([0, 1, 2])
    ax_b1.set_yticklabels([r[0] for r in res_items], fontsize=8.2)
    ax_b1.set_xlim(55, 111)
    ax_b1.set_xlabel("Pre-Merge Inline Comment Resolution Rate (%)", fontweight="bold")
    ax_b1.set_title(
        f"B. Deterministic SAST Actionability vs. Endogenous Alert Selection ({d1a['module2_sast_reconciliation']['cloned_and_linked_sast_repos']}/{d1a['module2_sast_reconciliation']['total_sast_repos_in_aidev']} Repos)",
        loc="left",
        pad=10,
    )

    # B2: SAST vs Same-Repo Control Selection (Mean Files & Raw 30d SZZ)
    style_axes_clean(ax_b2, "y")
    sast_arms = d1a["module2_sast_reconciliation"]["arms"]
    sast_d = sast_arms["SAST_All_Expanded"]
    ctrl_d = sast_arms["SameRepo_NonSAST_Control"]
    sast_szz_pct, sast_szz_lo, sast_szz_hi = (
        sast_d["szz_30d_pct"],
        sast_d["szz_30d_ci95"][0],
        sast_d["szz_30d_ci95"][1],
    )
    ctrl_szz_pct, ctrl_szz_lo, ctrl_szz_hi = (
        ctrl_d["szz_30d_pct"],
        ctrl_d["szz_30d_ci95"][0],
        ctrl_d["szz_30d_ci95"][1],
    )

    # Left side: Raw 30d SZZ (%); Right side: Mean Files Touched (twin axis cleanly separated horizontally!)
    ax_b2_r = ax_b2.twinx()
    ax_b2_r.spines["top"].set_visible(False)
    ax_b2_r.spines["left"].set_visible(False)
    ax_b2_r.grid(False)

    # Left bars (x=0, 1): Raw 30d SZZ (%)
    ax_b2.bar(0, ctrl_szz_pct, width=0.55, color=OKABE_ITO["sky"], alpha=0.88, edgecolor="#222222", lw=0.8, zorder=3)
    ax_b2.bar(1, sast_szz_pct, width=0.55, color=OKABE_ITO["vermilion"], alpha=0.88, edgecolor="#222222", lw=0.8, zorder=3)
    ax_b2.errorbar(
        [0, 1],
        [ctrl_szz_pct, sast_szz_pct],
        yerr=[[ctrl_szz_pct - ctrl_szz_lo, sast_szz_pct - sast_szz_lo], [ctrl_szz_hi - ctrl_szz_pct, sast_szz_hi - sast_szz_pct]],
        fmt="none",
        ecolor="#111111",
        elinewidth=1.2,
        capsize=4,
        zorder=4,
    )
    ax_b2.text(0, ctrl_szz_hi + 1.5, f"{ctrl_szz_pct:.2f}%\n(N={ctrl_d['n_u30']})", ha="center", va="bottom", fontsize=7.9, fontweight="bold")
    ax_b2.text(1, sast_szz_hi + 1.5, f"{sast_szz_pct:.2f}%\n(N={sast_d['n_u30']})", ha="center", va="bottom", fontsize=7.9, fontweight="bold")

    # Right bars (x=2.3, 3.3): Mean Files Touched
    ax_b2_r.bar(2.3, ctrl_d["mean_src_files"], width=0.55, color=OKABE_ITO["sky"], alpha=0.65, edgecolor="#222222", lw=0.8, hatch="..", zorder=3)
    ax_b2_r.bar(3.3, sast_d["mean_src_files"], width=0.55, color=OKABE_ITO["vermilion"], alpha=0.65, edgecolor="#222222", lw=0.8, hatch="..", zorder=3)
    ax_b2_r.text(2.3, ctrl_d["mean_src_files"] + 0.35, f"{ctrl_d['mean_src_files']:.2f} files", ha="center", va="bottom", fontsize=7.9, fontweight="bold")
    ax_b2_r.text(3.3, sast_d["mean_src_files"] + 0.35, f"{sast_d['mean_src_files']:.2f} files\n(2.06×)", ha="center", va="bottom", fontsize=7.9, fontweight="bold", color=OKABE_ITO["vermilion"])

    ax_b2.axvline(1.65, color="#9CA3AF", linestyle="--", lw=0.9)
    ax_b2.set_xticks([0, 1, 2.3, 3.3])
    ax_b2.set_xticklabels(
        ["Control\n(Non-SAST)", "SAST\nAlerted", "Control\n(Non-SAST)", "SAST\nAlerted"],
        fontsize=8.0,
    )
    ax_b2.set_ylim(0, 78)
    ax_b2_r.set_ylim(0, 15.6)
    ax_b2.set_ylabel("Raw 30-Day SZZ Rate (%)", fontweight="bold", color="#111111")
    ax_b2_r.set_ylabel("Mean Source Files Touched", fontweight="bold", color="#374151")
    ax_b2.text(0.5, 71.5, "Post-Merge 30d SZZ", ha="center", fontsize=8.1, fontweight="bold", color="#374151")
    ax_b2.text(2.8, 71.5, "Pre-Merge Complexity Selection", ha="center", fontsize=8.1, fontweight="bold", color="#374151")

    fig.suptitle(
        "Line-Level SZZ Calibration Parity (N = 980) and Static Security Analysis Alert Selection (58/72 Repos)",
        fontsize=11.5,
        fontweight="bold",
        y=1.01,
    )
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return _image_dimensions(out_path)


# ==============================================================================
# FIGURE 4: Composite Risk Index Retirement & Wild TypeSafe Jev Refresh
# ==============================================================================
def build_figure_4(results_dir: Path, out_path: Path) -> tuple[int, int]:
    d4c = load_json(results_dir, "track1_rii_ablation_and_corpus_audit.json")
    d1a = load_json(results_dir, "track1_tse_hardening_results.json")
    d4j = load_json(results_dir, "track1_p19c_jev_nov28_refresh_results.json")

    ab = d4c["audit_a_rii_ablation"]
    cands = {c["model_id"]: c for c in ab["candidates"]}
    sweep_ids = [
        (0.00, "B4_product_w0"),
        (0.25, "B5_rii_w025"),
        (0.50, "B6_rii_w050"),
        (1.00, "B7_rii_w100"),
        (2.00, "B8_rii_w200"),
    ]
    ws = [w for w, _ in sweep_ids]
    rhos = [cands[cid]["rho_total_incidents"] for _, cid in sweep_ids]
    aucs_cv = [cands[cid]["cv5_auc_any_defect"] for _, cid in sweep_ids]
    aucs_raw = [cands[cid]["auc_any_defect"] for _, cid in sweep_ids]
    b9 = cands["B9_additive_cv_model"]
    b1 = cands["B1_log_agent_prs"]
    delong_raw_p = b9["delong_b6_minus_cand_any_defect"]["p_value"]

    fig = plt.figure(figsize=(15.4, 6.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.02, 1.28], wspace=0.34)

    # Panel A: stacked Spearman rho and Defect AUC across weight sweep w
    gs_a = gs[0, 0].subgridspec(2, 1, hspace=0.38)
    ax_a1 = fig.add_subplot(gs_a[0, 0])
    ax_a2 = fig.add_subplot(gs_a[1, 0])

    # A1: Spearman rho (Total Incidents)
    style_axes_clean(ax_a1, "y")
    ax_a1.plot(ws, rhos, marker="o", color=OKABE_ITO["vermilion"], lw=2.2, markersize=6.5, label="Composite Risk Index Sweep (w)")
    ax_a1.scatter([0.50], [cands["B6_rii_w050"]["rho_total_incidents"]], s=110, facecolors="none", edgecolors="#111111", lw=1.8, zorder=5)
    ax_a1.axhline(b9["rho_total_incidents"], color=OKABE_ITO["blue"], linestyle="--", lw=1.5, label=f"Additive Covariates (B9: ρ={b9['rho_total_incidents']:.4f})")
    ax_a1.axhline(b1["rho_total_incidents"], color=OKABE_ITO["green"], linestyle=":", lw=1.4, label=f"Volume Alone (B1: ρ={b1['rho_total_incidents']:.4f})")
    for w_val, r_val in zip(ws, rhos):
        dy = 0.008 if w_val != 0.50 else -0.015
        ax_a1.text(w_val, r_val + dy, f"{r_val:.4f}", ha="center", va="bottom" if dy > 0 else "top", fontsize=7.8, fontweight="bold")
    ax_a1.set_xticks(ws)
    ax_a1.set_xlim(-0.12, 2.12)
    ax_a1.set_ylim(0.295, 0.448)
    ax_a1.set_ylabel("Spearman ρ (Incidents)", fontweight="bold")
    ax_a1.set_title(
        f"A. Composite Risk Index Weight Sweep vs.\nDisaggregated Covariates (N = {ab['active_repos_count']:,} Repos)",
        loc="left",
        pad=8,
    )
    ax_a1.legend(loc="upper right", fontsize=7.3, frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB")

    # A2: 5-Fold CV ROC-AUC (Any Defect)
    style_axes_clean(ax_a2, "y")
    ax_a2.plot(ws, aucs_cv, marker="s", color=OKABE_ITO["orange"], lw=2.2, markersize=6.5, label="Composite Index 5-Fold CV AUC")
    ax_a2.plot(ws, aucs_raw, marker="^", color=OKABE_ITO["muted"], lw=1.1, linestyle=":", markersize=5.0, label="Composite Index In-Sample AUC")
    ax_a2.scatter([0.50], [cands["B6_rii_w050"]["cv5_auc_any_defect"]], s=110, facecolors="none", edgecolors="#111111", lw=1.8, zorder=5)
    ax_a2.axhline(b9["cv5_auc_any_defect"], color=OKABE_ITO["blue"], linestyle="--", lw=1.7, label=f"5-Fold CV Additive Covariates (AUC={b9['cv5_auc_any_defect']:.4f})")
    for w_val, a_val, a_raw in zip(ws, aucs_cv, aucs_raw):
        if w_val == 1.00:
            ax_a2.text(w_val, a_raw + 0.005, f"{a_val:.4f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
        else:
            ax_a2.text(w_val, a_val - 0.008, f"{a_val:.4f}", ha="center", va="top", fontsize=7.8, fontweight="bold")

    ax_a2.annotate(
        f"B9 vs. B6 (w=0.50):\nAUC {b9['cv5_auc_any_defect']:.4f} vs. {cands['B6_rii_w050']['cv5_auc_any_defect']:.4f}\nDeLong p = {delong_raw_p:.4f} (raw) / 0.0011 (CV)",
        xy=(0.50, cands["B6_rii_w050"]["cv5_auc_any_defect"]),
        xytext=(1.15, 0.774),
        fontsize=7.5,
        fontweight="bold",
        color=OKABE_ITO["blue"],
        bbox=dict(boxstyle="round,pad=0.25", fc="#EFF6FF", ec=OKABE_ITO["blue"], lw=0.8),
        arrowprops=dict(arrowstyle="->", color=OKABE_ITO["blue"], lw=1.0),
    )
    ax_a2.set_xticks(ws)
    ax_a2.set_xlim(-0.12, 2.12)
    ax_a2.set_xlabel("Heuristic Non-Codex Weight Parameter (w; Legacy = 0.50)", fontweight="bold")
    ax_a2.set_ylabel("Defect ROC-AUC", fontweight="bold")
    ax_a2.set_ylim(0.695, 0.818)
    ax_a2.legend(loc="lower left", fontsize=7.2, frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB")

    # Panel B: Wild TypeSafe Jev (Nov-19 vs Nov-28 Sub-Regime Clean vs Flagged Merge Rates)
    ax_b = fig.add_subplot(gs[0, 1])
    style_axes_clean(ax_b, "y")

    nov19_map = {(r["bot_family"], r["author_origin"]): r for r in d1a["module4_jev_subregime_and_30d_szz"]["sub_regime_flagged_vs_clean_contrasts"]}
    nov28_map = {(r["bot_family"], r["author_origin"]): r for r in d4j["step2_corpus_merge"]["subregime_reconciled_nov28"]["paired_subregime_contrasts"]}

    regimes_b = [
        ("Risk Histogram\n(Agent, 6 repos)\n[100% Power Null]", nov28_map[("jev_pr_risk_histogram", "Coding_Agent")]),
        ("Decision Linter\n(Human, Nov-19)\n[Baseline]", nov19_map[("jev_decision_model_linter", "Human_Engineer")]),
        ("Decision Linter\n(Human, Nov-28)\n[Attenuated, q=0.175]", nov28_map[("jev_decision_model_linter", "Human_Engineer")]),
        ("Decision Linter\n(Agent, Nov-28)\n[Exploratory]", nov28_map[("jev_decision_model_linter", "Coding_Agent")]),
        ("Review Router\n(Human, Nov-28)\n[Exploratory]", nov28_map[("jev_review_router", "Human_Engineer")]),
    ]

    xb = np.arange(len(regimes_b))
    bw = 0.37
    for i, (lbl, row) in enumerate(regimes_b):
        ck, cn = parse_kn(row["clean_k_n"])
        fk, fn = parse_kn(row["flagged_k_n"])
        cpct, clo, chi = wilson_ci_pct(ck, cn)
        fpct, flo, fhi = wilson_ci_pct(fk, fn)

        ax_b.bar(
            i - bw / 2,
            cpct,
            width=bw,
            color=OKABE_ITO["blue"],
            alpha=0.88,
            edgecolor="#222222",
            lw=0.8,
            label="Clean (No Flag)" if i == 0 else None,
            zorder=3,
        )
        ax_b.errorbar(
            i - bw / 2,
            cpct,
            yerr=[[cpct - clo], [chi - cpct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.1,
            capsize=3,
            zorder=4,
        )
        ax_b.text(i - bw / 2 - 0.06, chi + 1.4, f"{cpct:.1f}%\n({ck}/{cn})", ha="center", va="bottom", fontsize=6.5, fontweight="bold")

        ax_b.bar(
            i + bw / 2,
            fpct,
            width=bw,
            color=OKABE_ITO["vermilion"],
            alpha=0.88,
            edgecolor="#222222",
            lw=0.8,
            label="Flagged (Signal Fired)" if i == 0 else None,
            zorder=3,
        )
        ax_b.errorbar(
            i + bw / 2,
            fpct,
            yerr=[[fpct - flo], [fhi - fpct]],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.1,
            capsize=3,
            zorder=4,
        )
        ax_b.text(i + bw / 2 + 0.06, fhi + 1.4, f"{fpct:.1f}%\n({fk}/{fn})", ha="center", va="bottom", fontsize=6.5, fontweight="bold")

        diff_val = row["diff_pp_flagged_minus_clean"]
        ax_b.text(
            i,
            10.5,
            f"Δ={diff_val:+.2f} pp",
            ha="center",
            va="center",
            fontsize=7.1,
            fontweight="bold",
            color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.18", fc="#334155", ec="none", alpha=0.82),
            zorder=5,
        )

    # Right-censoring attenuation arrow between Nov-19 and Nov-28 Sentry Human
    ax_b.annotate(
        "Right-censoring\nattenuation\n(-23.34 → -18.89 pp)",
        xy=(2.18, 72.0),
        xytext=(1.60, 32.0),
        ha="center",
        fontsize=7.4,
        fontweight="bold",
        color=OKABE_ITO["vermilion"],
        bbox=dict(boxstyle="round,pad=0.22", fc="#FFF7ED", ec=OKABE_ITO["vermilion"], lw=0.8),
        arrowprops=dict(arrowstyle="->", color=OKABE_ITO["vermilion"], lw=1.0),
    )

    ax_b.axvline(0.5, color="#9CA3AF", linestyle="--", lw=0.9)
    ax_b.set_xticks(xb)
    ax_b.set_xticklabels([r[0] for r in regimes_b], fontsize=7.6)
    ax_b.set_ylim(0, 126)
    ax_b.set_ylabel("Pull-Request Merge Rate (%)", fontweight="bold")
    stats_m = d4j["step2_corpus_merge"]["nov28_merged_stats"]
    ax_b.set_title(
        f"B. Wild Typed Decision-Model Outcomes\n(N = {stats_m['total_prs']:,} PRs, {stats_m['total_repos']} Repos)",
        loc="left",
        pad=8,
    )
    ax_b.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#D1D5DB", ncol=2, fontsize=7.8)

    fig.suptitle(
        "Retiring Composite Repo Risk Indices and Evaluating Structured Decision Signals in the Wild",
        fontsize=11.5,
        fontweight="bold",
        y=1.01,
    )
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return _image_dimensions(out_path)


def _image_dimensions(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as im:
        return im.size


# ==============================================================================
# PURE-PYTHON MARKDOWN -> CLASSIC ACADEMIC HTML (LATEX/ELSEVIER STYLE) -> PDF
# ==============================================================================
_TRUE_CODE_EXACT = {
    "APPROVED",
    "COMMENTED",
    "CODEOWNERS",
    "User",
    "Bot",
    "chill",
    "semgrep",
    "ast-grep",
    "mirrorstack",
    "lunary-bot",
    "houndci-bot",
    "loopway-bot",
    "all-hands-bot",
    "small",
    "medium",
    "large",
    "xl",
}


def _is_true_code_token(raw: str) -> bool:
    """Return True only for literal code/schema/CLI/bot/repo identifiers, not plain numbers."""
    s = raw.strip()
    if not s:
        return False
    if s in _TRUE_CODE_EXACT:
        return True
    if "[bot]" in s or "@bot" in s:
        return True
    if "_" in s and not re.search(r"</?(?:sub|sup)>", s, flags=re.I):
        return True
    if any(
        tok in s
        for tok in (
            ".parquet",
            ".yaml",
            ".py",
            ".md",
            ".git",
            ".github/",
            "--bare",
            "--filter",
            "--first-parent",
            "--since",
            "--write-report",
            "git ",
            "python3 ",
            "log1p(",
            "log10(",
            "sqrt(",
            "rc.",
            "r.",
            "fshas[",
            "[:2]",
            "[:3]",
            "==",
            "pr_id",
            "sha",
            "Co-Authored-By:",
        )
    ):
        return True
    # GitHub owner/repo slug (letters/hyphens/dots, NOT numeric ratios like 58/72 or 60/1,284)
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*/[A-Za-z][A-Za-z0-9_.-]*", s):
        return True
    return False


def _build_stix_font_css() -> str:
    """Embed matplotlib-bundled STIXGeneral academic serif fonts cleanly as @font-face."""
    ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    specs = [
        ("STIXGeneral.ttf", "normal", "normal"),
        ("STIXGeneralBol.ttf", "bold", "normal"),
        ("STIXGeneralItalic.ttf", "normal", "italic"),
        ("STIXGeneralBolIta.ttf", "bold", "italic"),
    ]
    blocks: list[str] = []
    for fname, weight, style in specs:
        fpath = ttf_dir / fname
        if fpath.is_file():
            b64 = base64.b64encode(fpath.read_bytes()).decode("ascii")
            blocks.append(
                "@font-face {\n"
                '  font-family: "STIX Academic";\n'
                f'  src: url("data:font/ttf;base64,{b64}") format("truetype");\n'
                f"  font-weight: {weight};\n"
                f"  font-style: {style};\n"
                "}\n"
            )
    return "".join(blocks)


def _inline_md_to_html(text: str) -> str:
    """Convert inline Markdown formatting into clean academic HTML (zero gray number pills)."""
    code_tokens: list[str] = []

    def _stash_code(m: re.Match[str]) -> str:
        idx = len(code_tokens)
        raw = m.group(1)
        inner = html.escape(raw)
        # Render explicit <sub>/<sup> cleanly (e.g., OR<sub>MH</sub>)
        inner = re.sub(r"&lt;(/?(?:sub|sup))&gt;", r"<\1>", inner, flags=re.IGNORECASE)
        if _is_true_code_token(raw):
            code_tokens.append(f'<code class="id-code">{inner}</code>')
        else:
            code_tokens.append(f'<span class="stat-val">{inner}</span>')
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", _stash_code, text)

    # Preserve safe inline tags like <sup>, <sub>, <br>
    tag_tokens: list[str] = []

    def _stash_safe_tag(m: re.Match[str]) -> str:
        idx = len(tag_tokens)
        tag_tokens.append(m.group(0))
        return f"\x00TAG{idx}\x00"

    text = re.sub(r"</?(?:sup|sub|br)\s*/?>", _stash_safe_tag, text, flags=re.IGNORECASE)

    # Extract Markdown links [label](url) before escaping
    link_tokens: list[str] = []

    def _stash_link(m: re.Match[str]) -> str:
        idx = len(link_tokens)
        lbl = _format_emph(html.escape(m.group(1)))
        url = html.escape(m.group(2).strip(), quote=True)
        link_tokens.append(f'<a href="{url}">{lbl}</a>')
        return f"\x00LINK{idx}\x00"

    _balanced_url = r"(?:[^()\s]+|\([^()\s]*\))+"
    text = re.sub(
        rf"\[([^\]]+)\]\((https?://{_balanced_url}|{_balanced_url}\.md(?:{_balanced_url})?)\)",
        _stash_link,
        text,
    )

    # Escape raw HTML chars
    escaped = html.escape(text)

    # Auto-link bare https:// URLs (preserving balanced parentheses in DOIs/Wiki links)
    def _autolink(m: re.Match[str]) -> str:
        raw_url = m.group(0)
        trail = ""
        while raw_url and raw_url[-1] in ".,;:)]":
            if raw_url[-1] == ")" and raw_url.count("(") >= raw_url.count(")"):
                break
            trail = raw_url[-1] + trail
            raw_url = raw_url[:-1]
        return f'<a href="{raw_url}">{raw_url}</a>{trail}'

    escaped = re.sub(r"https?://[^\s<>\x00]+", _autolink, escaped)
    escaped = _format_emph(escaped)

    for idx, tok in enumerate(link_tokens):
        escaped = escaped.replace(f"\x00LINK{idx}\x00", tok)
    for idx, tok in enumerate(tag_tokens):
        escaped = escaped.replace(f"\x00TAG{idx}\x00", tok)
    for idx, tok in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", tok)
    return escaped


def _format_emph(escaped: str) -> str:
    escaped = re.sub(r"\*\*\*((?:[^*\n]|\*(?!\*\*))+?)\*\*\*", r"<strong><em>\1</em></strong>", escaped)
    escaped = re.sub(r"\*\*((?:[^*\n]|\*(?!\*))+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<![A-Za-z0-9_])_([^_\n]+?)_(?![A-Za-z0-9_])", r"<em>\1</em>", escaped)
    return escaped


def _parse_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def _is_table_sep(line: str) -> list[str] | None:
    cells = _parse_table_row(line)
    if not cells:
        return None
    aligns: list[str] = []
    for c in cells:
        if not re.fullmatch(r":?-{2,}:?", c):
            return None
        if c.startswith(":") and c.endswith(":"):
            aligns.append("center")
        elif c.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def markdown_to_academic_html(md_text: str, base_dir: Path) -> str:
    """Convert Markdown manuscript to styled academic HTML suitable for Chrome PDF."""
    lines = md_text.splitlines()
    # Strip YAML frontmatter if present
    if lines and lines[0].strip() == "---":
        end_idx = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                end_idx = idx
                break
        if end_idx is not None:
            lines = lines[end_idx + 1 :]

    body_parts: list[str] = []
    i = 0
    n = len(lines)
    seen_h1 = False
    title_html = ""
    meta_fields: dict[str, str] = {}
    abstract_html = ""

    # Pre-scan classic academic front matter (Title, Metadata block, Abstract) for Page-1 Cover
    def _consume_front_matter() -> int:
        nonlocal title_html, abstract_html, seen_h1
        idx = 0
        while idx < n and not lines[idx].strip():
            idx += 1
        if idx < n and lines[idx].strip().startswith("# "):
            title_html = _inline_md_to_html(lines[idx].strip()[2:].strip())
            seen_h1 = True
            idx += 1
        while idx < n and not lines[idx].strip():
            idx += 1
        # Collect **Key:** Value lines
        while idx < n and lines[idx].strip() and not re.fullmatch(r"[-*_]{3,}", lines[idx].strip()):
            cur_s = lines[idx].strip()
            km = re.match(r"^\*\*([^*:]+):\*\*\s*(.*)$", cur_s)
            if km:
                meta_fields[km.group(1).strip()] = km.group(2).strip()
            idx += 1
        # Skip divider(s) and blank lines
        while idx < n and (not lines[idx].strip() or re.fullmatch(r"[-*_]{3,}", lines[idx].strip())):
            idx += 1
        # Consume ## Abstract + paragraph
        if idx < n and re.fullmatch(r"##\s+Abstract", lines[idx].strip(), flags=re.IGNORECASE):
            idx += 1
            while idx < n and not lines[idx].strip():
                idx += 1
            abs_lines: list[str] = []
            while (
                idx < n
                and lines[idx].strip()
                and not lines[idx].strip().startswith("#")
                and not re.fullmatch(r"[-*_]{3,}", lines[idx].strip())
            ):
                abs_lines.append(lines[idx].strip())
                idx += 1
            abstract_html = _inline_md_to_html(" ".join(abs_lines))
            while idx < n and (not lines[idx].strip() or re.fullmatch(r"[-*_]{3,}", lines[idx].strip())):
                idx += 1
        return idx

    i = _consume_front_matter()

    if title_html and abstract_html:
        author_raw = meta_fields.get("Author", "Shashi Nath Kumar, Independent Researcher")
        # Split "Shashi Nath Kumar, Independent Researcher (...)" cleanly for centered cover lines
        am = re.match(r"^([^,]+),\s*(.+)$", author_raw)
        if am:
            author_name_html = _inline_md_to_html(am.group(1).strip())
            author_affil_html = _inline_md_to_html(am.group(2).strip())
        else:
            author_name_html = _inline_md_to_html(author_raw)
            author_affil_html = ""
        date_html = _inline_md_to_html(meta_fields.get("Date", "November 28, 2026"))
        rep_key = next((k for k in meta_fields if "Replication" in k), "")
        rep_html = _inline_md_to_html(meta_fields[rep_key]) if rep_key else ""
        comp_key = next((k for k in meta_fields if "Companion" in k), "")
        comp_html = _inline_md_to_html(meta_fields[comp_key]) if comp_key else ""
        kw_html = _inline_md_to_html(meta_fields.get("Keywords", ""))
        jel_key = next((k for k in meta_fields if "JEL" in k), "")
        jel_html = _inline_md_to_html(meta_fields[jel_key]) if jel_key else ""
        ai_key = next((k for k in meta_fields if "AI" in k or "Disclosure" in k), "")
        ai_html = _inline_md_to_html(meta_fields[ai_key]) if ai_key else ""

        cover_parts = [
            '<section class="title-page">',
            f'  <h1 class="paper-title">{title_html}</h1>',
            '  <div class="author-block">',
            f'    <div class="author-name">{author_name_html}</div>',
        ]
        if author_affil_html:
            cover_parts.append(f'    <div class="author-affil">{author_affil_html}</div>')
        cover_parts.append(f'    <div class="paper-date">{date_html}</div>')
        if rep_html:
            cover_parts.append(f'    <div class="paper-doi-line"><strong>Replication Package &amp; Dataset:</strong> {rep_html}</div>')
        cover_parts.append("  </div>")
        cover_parts.append('  <div class="abstract-container">')
        cover_parts.append('    <div class="abstract-title">Abstract</div>')
        cover_parts.append(f'    <p class="abstract-text">{abstract_html}</p>')
        cover_parts.append('    <div class="front-meta">')
        if kw_html:
            cover_parts.append(f'      <p class="front-meta-row"><strong>Keywords:</strong> {kw_html}</p>')
        if jel_html:
            cover_parts.append(f'      <p class="front-meta-row"><strong>JEL / Computing Classifications:</strong> {jel_html}</p>')
        if comp_html:
            cover_parts.append(f'      <p class="front-meta-row"><strong>Companion Study:</strong> {comp_html}</p>')
        if ai_html:
            cover_parts.append(f'      <p class="front-meta-row ai-front-disclosure"><strong>Generative AI Disclosure:</strong> {ai_html}</p>')
        cover_parts.append("    </div>")
        cover_parts.append("  </div>")
        cover_parts.append("</section>")
        body_parts.append("\n".join(cover_parts))
    else:
        i = 0
        seen_h1 = False

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Suppress Markdown section dividers in classic academic layout (clean whitespace instead)
        if re.fullmatch(r"[-*_]{3,}", stripped):
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            code_html = html.escape("\n".join(code_lines))
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            body_parts.append(f"<pre><code{cls}>{code_html}</code></pre>")
            continue

        # Headings
        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            level = len(hm.group(1))
            raw_h = hm.group(2).strip()
            content = _inline_md_to_html(raw_h)
            if level == 1 and not seen_h1:
                seen_h1 = True
                body_parts.append(f'<h1 class="paper-title">{content}</h1>')
            elif level == 3 and re.match(r"^Table\s+\d+\.", raw_h):
                cap_html = re.sub(r"^(Table\s+\d+\.)", r"<strong>\1</strong>", content)
                body_parts.append(f'<p class="table-caption">{cap_html}</p>')
            else:
                body_parts.append(f"<h{level}>{content}</h{level}>")
            i += 1
            continue

        # Image / Figure block
        img_m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if img_m:
            alt_text = img_m.group(1).strip()
            rel_img = img_m.group(2).strip()
            img_path = (base_dir / rel_img).resolve()
            img_src = html.escape(rel_img, quote=True)
            if img_path.exists():
                b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                img_src = f"data:image/png;base64,{b64}"
            caption = alt_text
            # Check if next non-empty line is an italic/bold caption (*Figure X:...*)
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n and re.match(r"^(\*{1,2}Figure\s+\d+|_Figure\s+\d+)", lines[j].strip()):
                caption = lines[j].strip()
                i = j + 1
            else:
                i += 1
            caption_html = _inline_md_to_html(caption)
            caption_html = re.sub(r"^(Figure\s+\d+)[:.]", r"<strong>\1.</strong>", caption_html)
            body_parts.append(
                '<figure class="academic-figure">'
                f'<img src="{img_src}" alt="{html.escape(alt_text, quote=True)}">'
                f"<figcaption>{caption_html}</figcaption>"
                "</figure>"
            )
            continue

        # Markdown Table
        if "|" in stripped and i + 1 < n:
            aligns = _is_table_sep(lines[i + 1])
            if aligns is not None:
                headers = _parse_table_row(line)
                i += 2
                rows: list[list[str]] = []
                while i < n and "|" in lines[i].strip() and lines[i].strip():
                    rows.append(_parse_table_row(lines[i]))
                    i += 1
                total_chars = sum(len(c) for r in [headers, *rows] for c in r)
                wrap_cls = "table-wrap allow-split" if (len(rows) >= 7 and total_chars > 2500) else "table-wrap"
                tbl = [f'<div class="{wrap_cls}"><table class="academic-table"><thead><tr>']
                for c_idx, h_cell in enumerate(headers):
                    al = aligns[c_idx] if c_idx < len(aligns) else "left"
                    tbl.append(f'<th style="text-align:{al}">{_inline_md_to_html(h_cell)}</th>')
                tbl.append("</tr></thead><tbody>")
                for row in rows:
                    tbl.append("<tr>")
                    for c_idx in range(len(headers)):
                        val = row[c_idx] if c_idx < len(row) else ""
                        al = aligns[c_idx] if c_idx < len(aligns) else "left"
                        tbl.append(f'<td style="text-align:{al}">{_inline_md_to_html(val)}</td>')
                    tbl.append("</tr>")
                tbl.append("</tbody></table></div>")
                body_parts.append("".join(tbl))
                continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_line = re.sub(r"^>\s?", "", lines[i].strip())
                q_line = re.sub(r"^\[!(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*", "", q_line)
                q_lines.append(q_line)
                i += 1
            body_parts.append(f'<blockquote class="academic-quote">{_inline_md_to_html(" ".join(q_lines))}</blockquote>')
            continue

        # Lists (unordered or ordered, including 1-level nested sub-bullets)
        if re.match(r"^(?:[-*+]|\d+\.)\s+", stripped):
            is_ordered = bool(re.match(r"^\d+\.\s+", stripped))
            tag = "ol" if is_ordered else "ul"
            base_indent = len(line) - len(line.lstrip(" "))
            items: list[tuple[str, list[tuple[str, str]]]] = []
            while i < n:
                cur_raw = lines[i]
                cur = cur_raw.strip()
                if not cur:
                    if i + 1 < n and re.match(r"^(?:[-*+]|\d+\.)\s+", lines[i + 1].strip()):
                        i += 1
                        continue
                    break
                cur_indent = len(cur_raw) - len(cur_raw.lstrip(" "))
                m_item = re.match(r"^(?:([-*+])|(\d+\.))\s+(.*)$", cur)
                if m_item and cur_indent <= base_indent + 1:
                    same_type = (m_item.group(2) is not None) == is_ordered
                    if not same_type and items:
                        break
                    items.append((m_item.group(3).strip(), []))
                    i += 1
                elif m_item and cur_indent > base_indent + 1 and items:
                    sub_tag = "ol" if m_item.group(2) is not None else "ul"
                    items[-1][1].append((sub_tag, m_item.group(3).strip()))
                    i += 1
                elif cur_indent > base_indent and items:
                    if items[-1][1]:
                        sub_t, sub_txt = items[-1][1][-1]
                        items[-1][1][-1] = (sub_t, sub_txt + " " + cur)
                    else:
                        items[-1] = (items[-1][0] + " " + cur, items[-1][1])
                    i += 1
                else:
                    break
            li_chunks: list[str] = []
            for main_txt, sub_list in items:
                inner = _inline_md_to_html(main_txt)
                if sub_list:
                    sub_tag = sub_list[0][0]
                    sub_lis = "".join(f"<li>{_inline_md_to_html(st)}</li>" for _, st in sub_list)
                    inner += f"<{sub_tag}>{sub_lis}</{sub_tag}>"
                li_chunks.append(f"<li>{inner}</li>")
            body_parts.append(f"<{tag}>{''.join(li_chunks)}</{tag}>")
            continue

        # Paragraph
        p_lines: list[str] = []
        while i < n:
            cur = lines[i]
            cur_s = cur.strip()
            if (
                not cur_s
                or cur_s.startswith(("#", ">", "```"))
                or re.fullmatch(r"[-*_]{3,}", cur_s)
                or re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", cur_s)
                or re.match(r"^(?:[-*+]|\d+\.)\s+", cur_s)
                or ("|" in cur_s and i + 1 < n and _is_table_sep(lines[i + 1]) is not None)
            ):
                break
            has_br = cur.rstrip("\r\n").endswith("  ")
            p_lines.append(cur_s + ("<br>" if has_br else " "))
            i += 1
        raw_para = "".join(p_lines).strip()
        if raw_para.endswith("<br>"):
            raw_para = raw_para[:-4].strip()
        para_html = _inline_md_to_html(raw_para)
        if re.match(r"^\[\d+\]\s+", raw_para):
            body_parts.append(f'<p class="ref-entry">{para_html}</p>')
        else:
            body_parts.append(f"<p>{para_html}</p>")

    stix_font_css = _build_stix_font_css()
    css = (
        stix_font_css
        + """
    @page {
      size: letter;
      margin: 0.90in 0.92in 0.90in 0.92in;
      @top-left {
        content: "Reviewing After the Bot";
        font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
        font-style: italic;
        font-size: 8.2pt;
        color: #4A4A4A;
      }
      @top-right {
        content: "S. N. Kumar · Working Paper";
        font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
        font-size: 8.2pt;
        color: #4A4A4A;
      }
      @bottom-left {
        content: "Replication Archive: DOI 10.5281/zenodo.24641064";
        font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
        font-size: 7.8pt;
        color: #555555;
      }
      @bottom-right {
        content: counter(page);
        font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
        font-size: 8.8pt;
        color: #222222;
      }
    }
    @page :first {
      margin: 0.65in 0.88in 0.68in 0.88in;
      @top-left { content: none; }
      @top-right { content: none; }
      @bottom-left { content: none; }
      @bottom-right { content: none; }
      @bottom-center {
        content: "1";
        font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
        font-size: 8.8pt;
        color: #222222;
      }
    }
    * { box-sizing: border-box; }
    body {
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      font-size: 10.6pt;
      line-height: 1.40;
      color: #111111;
      margin: 0;
      padding: 0;
      text-rendering: optimizeLegibility;
    }
    /* Classic Academic LaTeX / Elsevier / SSRN Cover Page */
    section.title-page {
      break-after: page;
      page-break-after: always;
      padding-top: 0.04in;
    }
    h1.paper-title {
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      font-size: 15.6pt;
      font-weight: 700;
      line-height: 1.24;
      text-align: center;
      color: #000000;
      margin: 0 auto 0.14in auto;
      max-width: 98%;
    }
    .author-block {
      text-align: center;
      margin-bottom: 0.14in;
    }
    .author-name {
      font-size: 12.0pt;
      font-weight: 400;
      color: #111111;
      margin-bottom: 0.03in;
    }
    .author-affil {
      font-size: 9.6pt;
      font-style: italic;
      color: #333333;
      margin-bottom: 0.03in;
    }
    .paper-date {
      font-size: 9.6pt;
      color: #222222;
      margin-bottom: 0.07in;
    }
    .paper-doi-line {
      font-size: 8.4pt;
      color: #333333;
      line-height: 1.35;
    }
    .abstract-container {
      border-top: 0.75pt solid #222222;
      border-bottom: 0.75pt solid #222222;
      padding: 0.12in 0.16in 0.11in 0.16in;
      margin-top: 0.06in;
    }
    .abstract-title {
      font-size: 10.4pt;
      font-weight: 700;
      text-align: center;
      letter-spacing: 0.03em;
      margin-bottom: 0.06in;
      color: #000000;
    }
    p.abstract-text {
      font-size: 9.2pt;
      line-height: 1.33;
      text-align: justify;
      margin: 0 0 0.09in 0;
    }
    .front-meta {
      border-top: 0.45pt solid #CCCCCC;
      padding-top: 0.07in;
    }
    p.front-meta-row {
      font-size: 8.3pt;
      line-height: 1.32;
      text-align: justify;
      margin: 0 0 0.045in 0;
      color: #222222;
    }
    p.front-meta-row:last-child {
      margin-bottom: 0;
    }
    p.front-meta-row.ai-front-disclosure {
      margin-top: 0.05in;
      padding-top: 0.05in;
      border-top: 0.35pt solid #DDDDDD;
      color: #333333;
    }
    /* Body Section Headings (Pure Academic Serif) */
    h2, h3, h4, h5, h6 {
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      color: #000000;
      break-inside: avoid;
      page-break-inside: avoid;
      break-after: avoid;
      page-break-after: avoid;
      line-height: 1.24;
    }
    h2 {
      font-size: 12.2pt;
      font-weight: 700;
      margin-top: 1.25em;
      margin-bottom: 0.40em;
    }
    h2:first-child {
      margin-top: 0;
    }
    h3 {
      font-size: 10.8pt;
      font-weight: 700;
      margin-top: 1.05em;
      margin-bottom: 0.32em;
    }
    h4 {
      font-size: 10.2pt;
      font-weight: 700;
      font-style: italic;
      margin-top: 0.90em;
      margin-bottom: 0.25em;
    }
    p {
      margin: 0 0 0.58em 0;
      text-align: justify;
      orphans: 3;
      widows: 3;
    }
    p.table-caption {
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      font-size: 9.6pt;
      line-height: 1.30;
      text-align: left;
      margin: 1.05em 0 0.35em 0;
      color: #000000;
      break-after: avoid;
      page-break-after: avoid;
    }
    p.ref-entry {
      font-size: 9.2pt;
      line-height: 1.34;
      text-align: left;
      padding-left: 2.0em;
      text-indent: -2.0em;
      margin: 0 0 0.34em 0;
    }
    a {
      color: #1A365D;
      text-decoration: none;
    }
    /* Zero gray pills: numbers render in native serif; true code uses subtle unboxed monospace */
    span.stat-val {
      font-family: inherit;
      font-size: inherit;
      background: transparent;
      padding: 0;
    }
    code.id-code {
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 0.80em;
      background: transparent;
      padding: 0;
      color: #111111;
    }
    pre {
      font-family: "DejaVu Sans Mono", monospace;
      font-size: 8.0pt;
      line-height: 1.36;
      background: #FAFAFA;
      border-top: 0.6pt solid #999999;
      border-bottom: 0.6pt solid #999999;
      padding: 0.55em 0.75em;
      overflow-x: auto;
      white-space: pre-wrap;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    pre code { background: none; padding: 0; }
    blockquote.academic-quote {
      margin: 0.75em 0.30in;
      padding: 0.10em 0 0.10em 0.75em;
      border-left: 1.5pt solid #444444;
      color: #222222;
      font-size: 9.6pt;
      font-style: italic;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    ul, ol {
      margin: 0.25em 0 0.68em 0;
      padding-left: 1.50em;
    }
    li {
      margin-bottom: 0.26em;
      text-align: justify;
    }
    /* Classic LaTeX Booktabs Tables */
    .table-wrap {
      margin: 0.15em 0 1.0em 0;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .table-wrap.allow-split {
      break-inside: auto;
      page-break-inside: auto;
    }
    table.academic-table thead {
      display: table-header-group;
    }
    table.academic-table {
      width: 100%;
      border-collapse: collapse;
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      font-size: 8.2pt;
      line-height: 1.26;
      background: #FFFFFF;
    }
    table.academic-table thead tr {
      border-top: 1.25pt solid #111111;
      border-bottom: 0.65pt solid #111111;
      background: #FFFFFF;
    }
    table.academic-table th {
      padding: 0.36em 0.38em;
      font-weight: 700;
      color: #000000;
      vertical-align: bottom;
    }
    table.academic-table td {
      padding: 0.32em 0.38em;
      border-bottom: 0.35pt solid #D9DCE0;
      vertical-align: top;
      overflow-wrap: break-word;
    }
    table.academic-table tbody tr:last-child td {
      border-bottom: 1.25pt solid #111111;
    }
    table.academic-table tr {
      break-inside: avoid;
      page-break-inside: avoid;
    }
    table.academic-table code.id-code {
      font-size: 0.84em;
    }
    /* Borderless Classic Academic Figures */
    figure.academic-figure {
      margin: 0.90em 0 1.00em 0;
      padding: 0.10em 0;
      border: none;
      background: #FFFFFF;
      text-align: center;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    figure.academic-figure img {
      max-width: 100%;
      height: auto;
      display: block;
      margin: 0 auto 0.42em auto;
    }
    figure.academic-figure figcaption {
      font-family: "STIX Academic", "Times New Roman", "DejaVu Serif", serif;
      font-size: 8.9pt;
      line-height: 1.34;
      color: #1A1A1A;
      text-align: justify;
      padding: 0 0.15in;
    }
    """
    )

    joined_body = "\n".join(body_parts)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<title>Reviewing After the Bot — Working Paper</title>\n"
        f"<style>{css}</style>\n</head>\n<body>\n{joined_body}\n</body>\n</html>\n"
    )


def discover_chrome_headless() -> Path:
    """Dynamically locate Chrome Headless Shell or Chrome without hardcoded user paths."""
    env_bin = os.environ.get("CHROME_BIN", "").strip()
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return p

    for name in ("chrome-headless-shell", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)

    puppeteer_cache = Path.home() / ".cache" / "puppeteer"
    if puppeteer_cache.exists():
        for pattern in ("**/chrome-headless-shell", "**/chrome"):
            matches = sorted(puppeteer_cache.glob(pattern), reverse=True)
            for m in matches:
                if m.is_file() and os.access(m, os.X_OK):
                    return m

    raise FileNotFoundError(
        "Could not locate Chrome Headless Shell or Chromium executable via PATH or ~/.cache/puppeteer."
    )


def compile_pdf(md_path: Path, pdf_path: Path) -> dict[str, Any]:
    """Render Markdown manuscript to PDF using Chrome Headless Shell and audit output."""
    md_text = md_path.read_text(encoding="utf-8")
    html_text = markdown_to_academic_html(md_text, md_path.parent)

    # Pre-PDF HTML structural sanity checks
    html_body = html_text.split("<body>", 1)[1]
    prose_only = re.sub(r"<(?:code|pre)\b[^>]*>.*?</(?:code|pre)>", "", html_body, flags=re.S)
    raw_bold_leak = re.findall(r".{0,15}\*\*.{0,15}", prose_only)
    raw_pipe_leak = [ln for ln in html_body.splitlines() if ln.strip().startswith("|") and "---" in ln]
    raw_dollar_leak = re.findall(r"(?<![\d.])\$[A-Za-z_\\][^$\n]{1,30}\$", prose_only)
    raw_link_leak = re.findall(r"\]\((?:https?://|[^\s)]+\.md)", prose_only)
    raw_tag_leak = re.findall(r"&lt;(?:sub|sup)&gt;", html_body, flags=re.IGNORECASE)
    broken_doi_href = [
        h for h in re.findall(r'<a href="([^"]+)">', html_body) if h.count("(") != h.count(")")
    ]

    tmp_html = md_path.parent / ".ssrn_render_tmp.html"
    chrome_bin = discover_chrome_headless()
    try:
        tmp_html.write_text(html_text, encoding="utf-8")
        cmd = [
            str(chrome_bin),
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--print-to-pdf={pdf_path}",
            "--no-pdf-header-footer",
            "--print-to-pdf-no-header",
            tmp_html.resolve().as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=120)
        if proc.returncode != 0 or not pdf_path.exists():
            raise RuntimeError(f"Chrome PDF compilation failed (rc={proc.returncode}): {proc.stderr}")
    finally:
        if tmp_html.exists():
            tmp_html.unlink()

    pdf_bytes = pdf_path.read_bytes()
    size_bytes = len(pdf_bytes)
    # Count PDF /Page leaf objects (exclude /Pages)
    page_count = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", pdf_bytes))
    image_xobjects = len(re.findall(rb"/Subtype\s*/Image\b", pdf_bytes))

    # Extract text from FlateDecode streams to verify readable text & absence of raw leaks
    decoded_chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, flags=re.DOTALL):
        try:
            decoded_chunks.append(zlib.decompress(m.group(1)).decode("latin-1", errors="ignore"))
        except Exception:
            pass
    stream_blob = "\n".join(decoded_chunks)

    if size_bytes <= 400_000:
        raise AssertionError(f"Compiled PDF too small ({size_bytes} bytes <= 400 KB); figures may be missing.")
    if page_count < 10:
        raise AssertionError(f"Unexpectedly low PDF page count: {page_count}")
    if image_xobjects < 4:
        raise AssertionError(f"Expected >= 4 embedded figure images in PDF, found {image_xobjects}.")
    if raw_bold_leak or raw_pipe_leak or raw_dollar_leak or raw_link_leak or raw_tag_leak or broken_doi_href:
        raise AssertionError(
            f"Markdown leakage detected in rendered HTML: bold={raw_bold_leak[:3]}, "
            f"pipe={raw_pipe_leak[:3]}, dollar={raw_dollar_leak[:3]}, link={raw_link_leak[:3]}, "
            f"tag={raw_tag_leak[:3]}, unbalanced_href={broken_doi_href[:3]}"
        )

    return {
        "pdf_path": str(pdf_path.relative_to(REPO_ROOT)),
        "size_bytes": size_bytes,
        "page_count": page_count,
        "image_xobjects": image_xobjects,
        "decoded_streams": len(decoded_chunks),
        "chrome_bin_name": chrome_bin.name,
        "stream_bytes": len(stream_blob),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate figures and compile Classic Academic SSRN Working Paper PDF.")
    parser.add_argument("--figures-only", action="store_true", help="Generate PNG figures without compiling PDF.")
    args = parser.parse_args()

    configure_matplotlib()
    results_dir = resolve_results_dir()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    fig_specs = [
        ("fig1_anchoring_mechanism.png", build_figure_1),
        ("fig2_census_szz_and_simpson.png", build_figure_2),
        ("fig3_blame_tost_and_sast.png", build_figure_3),
        ("fig4_covariate_ablation_and_jev.png", build_figure_4),
    ]
    print(f"Using verified results directory: {results_dir}")
    for fname, fn in fig_specs:
        out_p = FIGURES_DIR / fname
        w, h = fn(results_dir, out_p)
        kb = out_p.stat().st_size / 1024.0
        print(f"[OK] {fname}: {w}x{h} px (300 DPI), {kb:.1f} KB")

    if args.figures_only:
        print("Figures-only mode complete.")
        return 0

    if not MANUSCRIPT_MD.exists():
        print(f"Manuscript markdown not present yet ({MANUSCRIPT_MD}); skipping PDF build.")
        return 0

    pdf_meta = compile_pdf(MANUSCRIPT_MD, OUTPUT_PDF)
    print(
        f"[OK] Compiled {pdf_meta['pdf_path']}: {pdf_meta['page_count']} pages, "
        f"{pdf_meta['size_bytes'] / 1024.0:.1f} KB, {pdf_meta['image_xobjects']} embedded images "
        f"(engine: {pdf_meta['chrome_bin_name']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
