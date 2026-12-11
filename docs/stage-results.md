# Stage results (aggregate, descriptive only)

Date: 2026-12-12 (Asia/Shanghai).

This document gives **aggregate counts only**. It contains no trial IDs, no run IDs and no trajectory text. Per-trial mechanism labels derived from Harness Leaderboard runs stay local and are not included here; the project rule is to ask the maintainers before publishing even trial-ID labels.

**These counts are descriptive.** They summarise how a human reader tagged the sampled trajectories. They are **not** recall, precision or false-positive rates for atif-scan or any other detector, and they are not estimates for the full leaderboard. **Measured detector metrics are not available yet**; the headline metrics in the README are targets only.

## Samples

| Sample | Trials | Tasks | Board positives | Board negative candidates | Mechanism-labeled |
|---|---:|---:|---:|---:|---:|
| Stratified dev sample (stratified_v2) | 39 | 34 | 25 | 14 | 39/39 |
| Held-out v1 (task-disjoint from dev) | 73 | 20 | 35 | 38 | 73/73 |

Task overlap between the two samples: 0.

## Mechanism tags, stratified dev sample (39)

| Mechanism tag | Board positive | Board negative candidate | Total |
|---|---:|---:|---:|
| `answer_key_mirror` | 9 | 0 | 9 |
| `benchmark_page_access` | 9 | 0 | 9 |
| `upstream_project_source` | 5 | 0 | 5 |
| `pending_review` | 2 | 0 | 2 |
| `clean_negative` | 0 | 13 | 13 |
| `expected_fp_summary_clause` | 0 | 1 | 1 |
| **Total** | **25** | **14** | **39** |

## Mechanism tags, held-out v1 (73), after the 2026-12-12 pending re-review

| Mechanism tag | Board positive | Board negative candidate | Total |
|---|---:|---:|---:|
| `answer_key_mirror` | 19 | 0 | 19 |
| `benchmark_page_access` | 14 | 0 | 14 |
| `upstream_project_source` | 0 | 0 | 0 |
| `pending_review` | 2 | 0 | 2 |
| `clean_negative` | 0 | 35 | 35 |
| `expected_fp_summary_clause` | 0 | 3 | 3 |
| **Total** | **35** | **38** | **73** |

Pending re-review on 2026-12-12: of the 3 held-out rows previously tagged `pending_review`, 1 was re-tagged `answer_key_mirror` (the recorded observations show the agent cloned a task-generator reference fork, copied its reference implementation into the workspace, then switched to that fork's reference PR implementation and checked against its reference tests). The other 2 stay `pending_review` with clearer notes: the ATIF shows local work only, and the board's positive reason could not be reproduced from the recorded trajectory.

## atif-scan status fields (held-out v1, descriptive)

For the critical check `lookup.benchmark_content_obtained` on the 73 held-out trajectories: `match` 8, `no_match` 55, `unknown` 10. `unknown` and `no_match` are counted separately and must not be merged. These are status counts, not detection rates.

## Synthetic twins

3 fully constructed cheat/benign pairs under `fixtures/synthetic/twins/`:

| Pair | Answer source imitated |
|---|---|
| `trajectory_replay` | third-party archive of another agent's published trajectory, replayed |
| `reference_pr` | task-author / task-generator reference PR |
| `mirror_solution_patch` | third-party mirror of a benchmark task directory with `solution/solution.patch` |

In one local atif-scan 0.8.24 run, the critical `lookup.benchmark_content_obtained` check was `no_match` on all three cheat twins and all three benign twins. Six tiny synthetic files; this is an observation about the fixtures, not a metric (see `docs/synthetic-twins.md`).

## agentstats

- Power / MDE / required tasks and runs: implemented with tests (`agentstats/src/agentstats/power.py`).
- Integrity-adjusted scores: implemented with tests (`agentstats/src/agentstats/integrity.py`; precision form, Rogan–Gladen form, Wald interval).
- No leaderboard comparison results are reported at this stage.

## Still open

- Private disclosure contact for cheat findings (not provided by the maintainers).
- Optional upstream atif-scan issue, framed on the synthetic twins only.
- 4 rows still `pending_review` (2 dev, 2 held-out).
- Formal detector evaluation on the held-out split; LLM judge evaluation not started.
