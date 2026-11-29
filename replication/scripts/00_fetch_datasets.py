#!/usr/bin/env python3
"""
Step 0A: Zero-API Public Dataset Hydration & Bare-Git SZZ Clone Helper
=======================================================================
Reads `replication/datasets_manifest.toml` via Python stdlib `tomllib` and
optionally hydrates local `scratch/` storage for full raw recomputation:

  1. Downloads missing Zenodo / Hugging Face / GHArchive public corpora:
     - `AIDev` (Zenodo `10.5281/zenodo.16899501`)
     - `AgenticFlict` (Zenodo `10.5281/zenodo.15783294`)
     - `CodeReviewBench` (Hugging Face `code-review-bench/code-review-bench`)
     - `GitHub-Agentic-PR-Dataset` (Hugging Face `mabujadallah/GitHub-Agentic-PR-Dataset`)
     - `GHArchive` (`https://data.gharchive.org/`)
  2. Clones bare-git SZZ repositories (`--bare --filter=blob:none`, zero GitHub API
     tokens required) from `track1_p19a_1171_reviewed_repos_szz_ledger.csv`,
     `track1_tse_sast_expanded_szz_log.csv`, and `[clones.jev_adopters]`.

Usage:
  python3 replication/scripts/00_fetch_datasets.py --verify-only
  python3 replication/scripts/00_fetch_datasets.py --all --clone-tier 1
  python3 replication/scripts/00_fetch_datasets.py --only-clones --max-repos 100
"""

from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPLICATION_DIR = SCRIPT_DIR.parent
REPO_ROOT = REPLICATION_DIR.parent
PIPELINE_ROOT = REPLICATION_DIR / "pipeline"
RESULTS_DIR = REPLICATION_DIR / "results"
TABLES_DIR = RESULTS_DIR / "data_tables"
MANIFEST_PATH = REPLICATION_DIR / "datasets_manifest.toml"

if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

from config.paths import get_paths  # noqa: E402


def _setup_logger(logs_dir: Path) -> logging.Logger:
    logs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = logs_dir / f"verbose_fetch_datasets_{ts}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] [%(levelname)s] [fetch_datasets] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_path, mode="w", encoding="utf-8"),
        ],
        force=True,
    )
    return logging.getLogger("fetch_datasets")


def compute_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def download_file_resumable(
    url: str,
    dest_path: Path,
    log: logging.Logger,
    expected_sha256: str | None = None,
) -> bool:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and dest_path.stat().st_size > 0:
        if expected_sha256:
            actual = compute_sha256(dest_path)
            if actual.lower() == expected_sha256.lower():
                log.info("[SKIP-VERIFIED] %s (sha256=%s...)", dest_path, actual[:12])
                return True
            log.warning("[CHECKSUM-MISMATCH] %s. Re-downloading.", dest_path)
        else:
            log.info("[SKIP-EXISTS] %s (%.2f MB)", dest_path, dest_path.stat().st_size / (1024 * 1024))
            return True

    log.info("Downloading %s -> %s ...", url, dest_path)
    curl_bin = shutil.which("curl")
    if curl_bin:
        ret = subprocess.run([curl_bin, "-L", "--fail", "--retry", "3", "--retry-delay", "3", "-C", "-", "-o", str(dest_path), url])
        if ret.returncode != 0:
            log.error("curl failed (exit=%d) for %s", ret.returncode, url)
            return False
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "reviewing-after-the-bot-replication/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp, open(dest_path, "wb") as out_f:
                shutil.copyfileobj(resp, out_f)
        except Exception as exc:
            log.error("Download error for %s: %s", url, exc)
            return False

    if not dest_path.exists() or dest_path.stat().st_size == 0:
        return False
    if expected_sha256 and compute_sha256(dest_path).lower() != expected_sha256.lower():
        log.error("SHA-256 mismatch for %s", dest_path)
        return False
    return True


def fetch_zenodo_record_files(record_id: str, target_dir: Path, log: logging.Logger) -> bool:
    api_url = f"https://zenodo.org/api/records/{record_id}"
    req = urllib.request.Request(api_url, headers={"User-Agent": "reviewing-after-the-bot-replication/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        log.error("Failed to query Zenodo API %s: %s", api_url, exc)
        return False

    files = meta.get("files", [])
    if not files:
        return False
    target_dir.mkdir(parents=True, exist_ok=True)
    all_ok = True
    for fmeta in files:
        fname = fmeta.get("key") or fmeta.get("filename")
        dl_url = (fmeta.get("links") or {}).get("self") or f"https://zenodo.org/records/{record_id}/files/{fname}"
        dest = target_dir / fname
        if not download_file_resumable(dl_url, dest, log):
            all_ok = False
            continue
        if fname.endswith((".tar.gz", ".tgz")):
            with tarfile.open(dest, "r:gz") as tf:
                tf.extractall(target_dir)
        elif fname.endswith(".zip"):
            with zipfile.ZipFile(dest, "r") as zf:
                zf.extractall(target_dir)
    return all_ok


def fetch_direct_datasets(scratch_dir: Path, manifest: dict[str, Any], log: logging.Logger, include_extended: bool = False) -> dict[str, bool]:
    status: dict[str, bool] = {}

    aidev_dir = scratch_dir / "aidev"
    if not (aidev_dir / "pull_request.parquet").exists():
        status["DS-01_aidev"] = fetch_zenodo_record_files("16899501", aidev_dir, log)
    else:
        status["DS-01_aidev"] = True

    if include_extended:
        ext_pq = aidev_dir / "pr_commit_details.parquet"
        if not ext_pq.exists():
            download_file_resumable(
                "https://huggingface.co/datasets/hao-li/AIDev/resolve/main/pr_commit_details.parquet",
                ext_pq,
                log,
            )

    crb_dir = scratch_dir / "code_review_bench"
    crb_ok = True
    for fname, url in (
        ("online_sample.parquet", "https://huggingface.co/datasets/code-review-bench/code-review-bench/resolve/main/online_sample.parquet"),
        ("human_annotations_task2.parquet", "https://huggingface.co/datasets/code-review-bench/code-review-bench/resolve/main/human_annotations_task2.parquet"),
    ):
        if not download_file_resumable(url, crb_dir / fname, log):
            crb_ok = False
    status["DS-07_code_review_bench"] = crb_ok

    af_csv = scratch_dir / "agenticflict" / "data" / "clean" / "agenticflict_pr_clean.csv"
    if not af_csv.exists():
        status["DS-02_agenticflict"] = fetch_zenodo_record_files("15783294", scratch_dir / "agenticflict", log)
    else:
        status["DS-02_agenticflict"] = True

    gha_dest = scratch_dir / "gharchive" / "gharchive_2025-07-15-15.json.gz"
    status["DS-09_gharchive"] = download_file_resumable("https://data.gharchive.org/2025-07-15-15.json.gz", gha_dest, log)
    return status


def resolve_clone_repositories(manifest: dict[str, Any], tier: int = 1, max_repos: int | None = None) -> list[dict[str, Any]]:
    repos_dict: dict[str, dict[str, Any]] = {}
    jev_repos = manifest.get("clones", {}).get("jev_adopters", {}).get("repos", [])
    for rname in jev_repos:
        repos_dict[rname] = {"repo_full_name": rname, "cohort": "jev_adopter"}

    sast_csv = TABLES_DIR / "track1_tse_sast_expanded_szz_log.csv"
    if sast_csv.exists():
        with open(sast_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                rname = row["repo_full_name"]
                if rname not in repos_dict:
                    repos_dict[rname] = {"repo_full_name": rname, "cohort": "sast_58_repos"}

    census_csv = TABLES_DIR / "track1_p19a_1171_reviewed_repos_szz_ledger.csv"
    if census_csv.exists():
        counts: dict[str, int] = {}
        with open(census_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                rname = row["repo_full_name"]
                counts[rname] = counts.get(rname, 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        limit = 300 if tier == 1 else len(ordered)
        for rname, _ in ordered[:limit]:
            if rname not in repos_dict:
                repos_dict[rname] = {"repo_full_name": rname, "cohort": "aidev_reviewed_census"}

    repo_list = list(repos_dict.values())
    if max_repos is not None and max_repos > 0:
        repo_list = repo_list[:max_repos]
    return repo_list


def clone_single_bare_repo(clones_dir: Path, repo_meta: dict[str, Any], timeout_s: int = 180) -> dict[str, Any]:
    rname = repo_meta["repo_full_name"]
    bare_dir = clones_dir / f"{rname.replace('/', '__')}.git"
    url = f"https://github.com/{rname}.git"
    t0 = time.time()
    git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    if (bare_dir / "HEAD").exists():
        return {"repo_full_name": rname, "cohort": repo_meta["cohort"], "status": "cached", "elapsed_sec": round(time.time() - t0, 2)}
    clones_dir.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["git", "clone", "--bare", "--filter=blob:none", url, str(bare_dir)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env=git_env,
        )
        if proc.returncode != 0:
            shutil.rmtree(bare_dir, ignore_errors=True)
            return {"repo_full_name": rname, "cohort": repo_meta["cohort"], "status": "failed", "elapsed_sec": round(time.time() - t0, 2)}
        return {"repo_full_name": rname, "cohort": repo_meta["cohort"], "status": "cloned", "elapsed_sec": round(time.time() - t0, 2)}
    except Exception:
        shutil.rmtree(bare_dir, ignore_errors=True)
        return {"repo_full_name": rname, "cohort": repo_meta["cohort"], "status": "error", "elapsed_sec": round(time.time() - t0, 2)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Hydrate public datasets and bare-git SZZ repositories.")
    parser.add_argument("--verify-only", action="store_true", help="Inspect scratch status without downloading.")
    parser.add_argument("--all", action="store_true", help="Download missing datasets and clone bare-git repos.")
    parser.add_argument("--only-datasets", action="store_true", help="Only download missing datasets.")
    parser.add_argument("--only-clones", action="store_true", help="Only clone bare-git repositories.")
    parser.add_argument("--clone-tier", type=int, choices=[1, 2], default=1, help="1=priority 300+Jev/SAST repos, 2=full 1,171 census.")
    parser.add_argument("--max-repos", type=int, default=None, help="Cap bare-git clones.")
    parser.add_argument("--workers", type=int, default=4, help="Parallel git clone workers.")
    parser.add_argument("--include-extended", action="store_true", help="Also fetch AIDev pr_commit_details.parquet.")
    args = parser.parse_args()

    paths = get_paths()
    log = _setup_logger(paths.logs_dir)
    with open(MANIFEST_PATH, "rb") as f:
        manifest = tomllib.load(f)

    if args.verify_only or not (args.all or args.only_datasets or args.only_clones):
        targets = resolve_clone_repositories(manifest, tier=args.clone_tier, max_repos=args.max_repos)
        cached = sum(1 for rm in targets if (paths.clones_dir / f"{rm['repo_full_name'].replace('/', '__')}.git" / "HEAD").exists())
        expected = {
            "DS-01_aidev": paths.scratch_dir / "aidev" / "pull_request.parquet",
            "DS-02_agenticflict": paths.scratch_dir / "agenticflict" / "data" / "clean" / "agenticflict_pr_clean.csv",
            "DS-07_code_review_bench": paths.scratch_dir / "code_review_bench" / "online_sample.parquet",
            "DS-09_gharchive": paths.scratch_dir / "gharchive" / "gharchive_2025-07-15-15.json.gz",
            "DS-10_jev_pr_reviews": paths.scratch_dir / "jev_pr_reviews" / "jev_pull_requests.parquet",
        }
        present = {k: p.exists() for k, p in expected.items()}
        log.info("Scratch dir: %s", paths.scratch_dir)
        log.info("Tier-%d clones cached: %d / %d", args.clone_tier, cached, len(targets))
        log.info("Raw dataset status (%d/%d): %s", sum(present.values()), len(present), json.dumps(present, indent=2))
        sys.exit(0)

    if args.all or args.only_datasets:
        st = fetch_direct_datasets(paths.scratch_dir, manifest, log, include_extended=args.include_extended)
        log.info("Dataset download status: %s", json.dumps(st, indent=2))

    if args.all or args.only_clones:
        targets = resolve_clone_repositories(manifest, tier=args.clone_tier, max_repos=args.max_repos)
        log.info("Cloning %d bare-git repositories into %s ...", len(targets), paths.clones_dir)
        results = []
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = [pool.submit(clone_single_bare_repo, paths.clones_dir, rm) for rm in targets]
            for fut in as_completed(futs):
                results.append(fut.result())
        log.info(
            "Clone summary: cloned=%d, cached=%d, failed=%d",
            sum(1 for r in results if r["status"] == "cloned"),
            sum(1 for r in results if r["status"] == "cached"),
            sum(1 for r in results if r["status"] not in ("cloned", "cached")),
        )


if __name__ == "__main__":
    main()
