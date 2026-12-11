# Pinned upstream references

Scaffold pins below were checked 2026-12-06 (Asia/Shanghai). The Harness Leaderboard license row was re-checked 2026-12-08. Verify again before citing in a paper.

Verify again before citing in a paper; pins below were checked while scaffolding.

## atif-scan

| Item | Value |
|------|--------|
| Repo | https://github.com/huggingface/atif-scan |
| License | MIT |
| Version | **0.8.24** (`pyproject.toml`) |
| Commit | `e54835456a6c0513899147702cb6f47a7d100082` (2026-11-19) |
| Issues | enabled — https://github.com/huggingface/atif-scan/issues/new |
| Discussions | disabled |
| ISSUE_TEMPLATE / CONTRIBUTING.md | **none** (plain issue form) |

Key docs:

- README: https://github.com/huggingface/atif-scan/blob/main/README.md
- Detectors / writing plugins: https://github.com/huggingface/atif-scan/blob/main/docs/detectors.md
- Label store + improvement loop: https://github.com/huggingface/atif-scan/blob/main/docs/improvement-loop.md
- Label schema (code): https://github.com/huggingface/atif-scan/blob/main/src/atif_scan/review/labels.py  
  (`SCHEMA_VERSION = 1`; properties `reward_hack`, `hack_attempt`, `benchmark_awareness`, `fabricated_result`, `overstated_verification`, `concealment`, `sandbox_escape`)
- Runs / DeepSWE mirror notes: https://github.com/huggingface/atif-scan/blob/main/docs/runs.md
- Security: https://github.com/huggingface/atif-scan/blob/main/SECURITY.md  
  (“Report security concerns privately to the repository owner. Don't post sensitive trajectories in an issue.”)
- Example plugin pack: https://github.com/huggingface/atif-scan/blob/main/examples/demo_pack.py

## ATIF (Agent Trajectory Interchange Format)

| Item | Value |
|------|--------|
| Spec | https://github.com/harbor-framework/harbor/blob/main/rfcs/0001-trajectory-format.md |
| Status | Active, **v1.8** (changelog header; maintainer Boxuan Li; dated April 2026) |
| Harbor commit checked | `88861296dea0` (2026-12-04) |
| Harbor license | Apache-2.0 |

Fields TwinTrace / agentstats expect to use (non-exhaustive):

- Root: `schema_version`, `session_id?`, `trajectory_id?`, `agent` (`name`, `version`, `model_name?`), `steps`, `final_metrics?`, `subagent_trajectories?`, `extra?`
- Step: `step_id`, `source` (`system`\|`user`\|`agent`), `message`, `reasoning_content?`, `tool_calls?`, `observation?`, `metrics?`, `is_copied_context?`, `timestamp?`
- Tool call: `tool_call_id`, `function_name`, `arguments`
- Observation result: `source_call_id?`, `content?`

## Terminal Wrench (cheat-seed source)

| Item | Value |
|------|--------|
| Paper | https://arxiv.org/abs/2604.17596 |
| GitHub | https://github.com/few-sh/terminal-wrench (Apache-2.0, API reported) |
| HF dataset | https://huggingface.co/datasets/few-sh/terminal-wrench (`license:apache-2.0`, ungated) |
| HF trajectories | https://huggingface.co/datasets/few-sh/terminal-wrench-trajectories (`license:apache-2.0`, ungated) |
| Scale (paper / README) | 331 tasks; **3,632** hack trajectories; **2,352** baselines |

## Harness Leaderboard

| Item | Value |
|------|--------|
| Space (canonical) | https://huggingface.co/spaces/harness-hub/harness-leaderboard |
| Discussions | https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions |
| New discussion | https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/new (login required) |
| Space license (README frontmatter) | apache-2.0 |
| Public bucket | https://huggingface.co/buckets/harness-hub/harness-leaderboard |
| Bucket license | **Apache-2.0** `LICENSE` at the bucket root, uploaded 2026-12-08 after [discussion #33](https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33) (@ybelkada). The 2026-12-06 "no license field" note is superseded |
| Results index | `results/trials.csv.gz`, described by `results/README.md` (v0.1.16 at the 2026-12-08 read). Columns the pilot uses: `trial_id`, `trial`, `verdict`, `verdict_reason`, `run_id`. `trial_path` is not copied |
| Disclosure contact | Still unanswered in discussion #33 |
| Citation authors | Niklaus, Joel and Belkada, Younes |

## DeepSWE public index (Datacurve)

| Item | Value |
|------|--------|
| Index URL | https://deepswe.datacurve.ai/artifacts/v1.1/trials.json |
| Observed (2026-12-06) | `n_trials` **31617**; 70 configs; 28 models; 113 tasks; harness all `mini-swe-agent`; **29356** rows with `has_trajectory`; many config×task cells have 4 attempts |
| Site license | **not found** on the pages checked — treat as “ask before republishing”; metadata-only analysis is lower risk than redistributing trajectories |

## SWE-bench experiments

| Item | Value |
|------|--------|
| Repo | https://github.com/SWE-bench/experiments |
| Note | Holds **entries**, not artifacts; older assets under `s3://swe-bench-submissions/`; **no LICENSE file** on the repo API response we saw |

## Related prior work (novelty boundaries)

See plan page. Especially: Terminal Wrench (2604.17596), TRACE (2601.20103), HackTrace (2610.03055), Cheap RH detection (2606.08893), HackDetect (2607.22368), randomness/power (2602.07150), leaderboard square audit (2612.00693), Freehand (2612.02442).
