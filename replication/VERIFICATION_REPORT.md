---
title: "Reviewing After the Bot: Open-Science Verification Certificate & SHA-256 Ledger"
intent: "Audit certificate documenting independent offline verification results, zero-leakage and AST zero-fabrication scans, and SHA-256 digests for all 27 canonical replication artifacts."
type: "peer-review"
status: "active"
last_updated: "2026-11-28"
---

# Reviewing After the Bot — Open-Science Verification Certificate

- **Verification Command:** `python3 replication/run_replication.py --write-report`
- **Independent Challenge Assertions:** **135 / 135 PASS (`0` failed — `VERDICT: APPROVE`)**
- **Primary Corpus Scale:** `51,436` distinct primary PRs (`51,440` tool-PR evaluations across `AIDev` `40,158` + Nov-28 `TypeSafe Jev` `10,147` + `CodeReviewBench` `1,135` across `1,131` URLs), `1,066 / 1,171` reviewed `AIDev` bare-git clones (`14,346`-row census), `1,117` line-level `git blame` PRs, `58 / 72` SAST clones, and `33` Nov-28 `TypeSafe Jev` clones (`4,058`-row SZZ ledger).
- **Zero-Fabrication & Zero-Leakage Status:** `0` forbidden RNG/mock imports across all Python files; `0` machine path or out-of-scope workspace leaks across all tracked code, metadata, reports, and CSV ledgers.

---

## Canonical SHA-256 Artifact Checksum Ledger (`27` Artifacts)

| # | Relative Artifact Path (`replication/results/`) | Category | Bytes | SHA-256 |
| :-: | :--- | :--- | ---: | :--- |
| 1 | `jev_vs_prose_tollgate_results.json` | `json` | 24,343 | `84abe0d03d17cb828b4680e7054d0d91e391a5309e4a6a4c83cef40f55db990a` |
| 2 | `msr_aidev_results.json` | `json` | 20,170 | `a5a6ef0874d3d19ab5be68ac0de11308634badb842153ee5ca22eef791d293b3` |
| 3 | `open_vectors_rv01_rv10_results.json` | `json` | 49,334 | `014dcb5e146b27dd1cf92f60ec16d5178b5ecb16e0d6b42cd5126c63b2108eec` |
| 4 | `raw_patch_and_sociotechnical_results.json` | `json` | 26,246 | `f7eb1cd297f34119f3940f6f32f5bf97828a6c66175357f6922b6d5523460d21` |
| 5 | `track1_causal_mechanism_yield_results.json` | `json` | 326,403 | `9a63db024278a85ab2b889de7fe8edfe2cc9f4a8968336335dce6ab0db43cc4e` |
| 6 | `track1_p19a_1171_census_szz_results.json` | `json` | 149,756 | `307fb86d467e18c1874a8a5a127e9002052cb1c82d06ad9dc08453b56ba1d475` |
| 7 | `track1_p19b_line_blame_n1000_results.json` | `json` | 26,311 | `097c45a50c934fe9e8e37c816d3ae7dae7e37a28939ea532c3c36d07a6f8e8ce` |
| 8 | `track1_p19c_jev_nov28_refresh_results.json` | `json` | 66,193 | `b7013cc2903d9347d195ac49cec15e1b94bae681c79cf655f212cf13bbba6a77` |
| 9 | `track1_rii_ablation_and_corpus_audit.json` | `json` | 85,788 | `4a4ca6992827407957bd59dc8d996a58d56d412f9b16dfc42c5e54337453d2b1` |
| 10 | `track1_tse_hardening_results.json` | `json` | 71,015 | `229cd8256b87b9c87ea88b35ea68016781f13d135d1aff85e05f31a54223a0ff` |
| 11 | `TRACK1_CAUSAL_MECHANISM_YIELD_REPORT.md` | `markdown_report` | 20,824 | `0a9452fd464319ee1f045614170d754e4604dcb71023da9c485c6fae9e507fdd` |
| 12 | `TRACK1_P19A_1171_CENSUS_SZZ_REPORT.md` | `markdown_report` | 11,139 | `293e202bd88a6c0d6b5048c2f7933558faeda36c86567f239d31dbbd19cd6243` |
| 13 | `TRACK1_P19B_LINE_BLAME_N1000_REPORT.md` | `markdown_report` | 7,444 | `924af4eb1bde29808c01957345b801b50424a4e304dfed7ff2f2347447a4570d` |
| 14 | `TRACK1_P19C_JEV_NOV28_REFRESH_REPORT.md` | `markdown_report` | 8,455 | `9b59afa0a7aa92be05bdee91fc2f918208d8d3d2bda95e1f625d014ff6e9d7f5` |
| 15 | `TRACK1_RII_ABLATION_AND_CORPUS_AUDIT_REPORT.md` | `markdown_report` | 14,423 | `9828259c514a86396d5fb482493c74f4732bf7c6af634826c96e24acfa96df96` |
| 16 | `TRACK1_TSE_HARDENING_REPORT.md` | `markdown_report` | 10,250 | `dfe600119d4acd32af1838499b3353dba832a9908a5de875322e78414cfa5536` |
| 17 | `data_tables/code_review_bench_15tools_log.csv` | `csv_ledger` | 1,924 | `78cccfb40e35bc0324bceca9a49451bbcaa7450e64a1ce2e4aeed8aa13c7b1bd` |
| 18 | `data_tables/human_veto_overrides_and_dismissals_log.csv` | `csv_ledger` | 48,386 | `fcfbfd02dc5fb947460d2094a72b3b2d58f83570e795ec933d421cbe48f63c72` |
| 19 | `data_tables/track1_bot_first_zeroinline_and_yield_ledger.csv` | `csv_ledger` | 1,011,997 | `183d797a2f55d6a4dc6f3344585128abb73af93053792db37127952c6cbaeab1` |
| 20 | `data_tables/track1_p19a_1171_reviewed_repos_szz_ledger.csv` | `csv_ledger` | 5,009,850 | `23aa997b6adf679730644e6d62ffdcbb108b2bc5e2831bdf109a518f8231d866` |
| 21 | `data_tables/track1_p19b_line_level_git_blame_n1000_ledger.csv` | `csv_ledger` | 472,294 | `7f113348b0c8ffafe6a2864bfc263910b29cdce205584ac64d1411736f221dc3` |
| 22 | `data_tables/track1_p19c_jev_nov28_subregime_power_log.csv` | `csv_ledger` | 1,458 | `57c8af46a8f88c8ae55979c33cda00a5aa7db482580130aa24e55800d9d8dd42` |
| 23 | `data_tables/track1_p19c_jev_nov28_szz_ledger.csv` | `csv_ledger` | 1,152,553 | `1a3a4e5a2bec6a34656109703fd0d200f325e1b09d0414486bdbbf051443a4ab` |
| 24 | `data_tables/track1_rii_ablation_comparison.csv` | `csv_ledger` | 5,397 | `2b703a772687fbdefd42d11d732cba42eb082a757280baf023f3654299c562ac` |
| 25 | `data_tables/track1_tse_bot_first_causal_audit_log.csv` | `csv_ledger` | 3,226 | `29cbf5ac105dce00a313348ff1bc63f9de6e2281b2e826507414e7b14d96ddd5` |
| 26 | `data_tables/track1_tse_multivariable_regression_log.csv` | `csv_ledger` | 3,607 | `de363027f25e36d0375c0c7b64de2fde1229a8a7d1640cdb1edc5c68544e8076` |
| 27 | `data_tables/track1_tse_sast_expanded_szz_log.csv` | `csv_ledger` | 124,270 | `1c55d31ec1b26c5275080ec53faf198c8f191bd6c83f21962f70b51731872798` |
