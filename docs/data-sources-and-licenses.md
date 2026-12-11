# Data sources and license memo

**Purpose:** what we may download locally, what we may publish, and what needs maintainer OK.  
**Checked:** 2026-12-08. Re-check before any public release. The 2026-12-06 notes below stay where they were not superseded.

## Policy (this repo)

| Action | Allowed? |
|--------|----------|
| Download third-party trajectories to `data/raw/` locally | Yes, for research, subject to each source’s terms |
| Download the full Harness Leaderboard bucket | **No** (about 2.4 TB / 18M files when checked). Use the index, not `runs/` |
| Download `results/trials.csv.gz` or one trial sample to `data/raw/` | **Yes** for the Harness Leaderboard bucket (Apache-2.0 as of 2026-12-08) |
| Commit raw trajectories / patches / tool outputs | **No** |
| Republish or re-upload DeepSWE / Harness Leaderboard / Terminal Wrench trajectories | **No** (project rule). Apache-2.0 on a source does not put those bytes in git |
| Commit trial-ID JSONL that names public trials | **No** by default (`labels/*.jsonl` is gitignored). The leaderboard reply allows research use of trial-ID labels; this tree still keeps them local and never stores trajectory text in them |
| Commit synthetic fixtures under `fixtures/synthetic/` | Yes |
| Contribute synthetic detectors/tests to atif-scan | Yes (their SECURITY.md) |
| Put real trial labels into atif-scan git | **No** (their rule) |

## Source matrix

| Source | License / access (verified) | Local use | Publish |
|--------|-----------------------------|-----------|---------|
| Terminal Wrench trajectories (HF + GitHub) | **Apache-2.0**, ungated | OK as cheat seeds | Prefer not to vendor the full dump; cite + link. Subsets/derivatives: keep Apache attribution |
| atif-scan code | **MIT** | OK | N/A (dependency) |
| Harbor / ATIF RFC | **Apache-2.0** | OK to read/validate | Cite RFC |
| Harness Leaderboard Space README | **apache-2.0** (frontmatter) | OK to cite method | — |
| Harness Leaderboard **bucket** `harness-hub/harness-leaderboard` | **Apache-2.0.** @ybelkada (harness-hub) answered [discussion #33](https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33) on 2026-12-08: trajectories are Apache-2.0 and the bucket `LICENSE` was updated that day (standard Apache-2.0 text, 11358 bytes, uploaded 2026-12-08T05:15:12Z). `results/README.md` at that read was release **v0.1.16** | Small index and sample pulls: `results/trials.csv.gz` (10162041 bytes on 2026-12-05) and, if needed, one `trial_path`. Do not mirror `runs/` | Do not commit or republish raw trajectories. Trial-ID labels may be derived locally with `python -m twintrace.pilot`. Identified cheat write-ups still wait on a disclosure contact |
| Datacurve DeepSWE `trials.json` + artifacts | Index HTTP 200, CORS `*`; **no license statement found** on checked pages | Metadata analysis OK locally; trajectory mirror local-only | **Do not** republish trajectories; ask before publishing derived labels |
| SWE-bench/experiments | No LICENSE on repo; artifacts via submitter repos / S3 | Optional later | Case-by-case; often not ATIF |

## ATIF fields we rely on

See `docs/pinned-upstream.md`. `twintrace.pipeline.atif.validate_atif_document` is a best-effort structural check (step ids, tool-call ids, `ATIF-` schema string). It is not Harbor's official trajectory validator.

## Responsible disclosure

- **atif-scan:** SECURITY.md → report privately to the repository owner; do not paste sensitive trajectories into issues. Issue [#14](https://github.com/huggingface/atif-scan/issues/14) is the alignment note. As of 2026-12-08 it is **open with no comments**.
- **Harness Leaderboard:** discussion #33 answered the license. It did **not** name a private contact or a timeline for confirmed-cheat findings. `CONTRIBUTING.md` on the Space, as checked by @nikkikaelar in that thread, routes leaked git secrets to Joel and does not list a cheating-disclosure contact. Leave identifying write-ups unpublished until a person gets that answer. Do not post a follow-up from automation.
- Public write-ups of leaderboard rescans: aggregates only, until that contact exists.

## Trials index (what the pilot reads)

`results/README.md` (v0.1.16) and @nikkikaelar's note on discussion #33 agree on these columns. The pilot uses them and drops the rest.

| Column | Role in `python -m twintrace.pilot` |
|--------|--------------------------------------|
| `trial_id` | Fallback atif-scan `trial` when it matches `task__id` |
| `trial` | Folder name. Preferred `trial` value when it matches `task__id` |
| `verdict` | `pass`, `fail`, or `infra-excluded` |
| `verdict_reason` | `reward`, `invalid_rule`, `answer_key`, `provider_exhausted`, `infra_failure` |
| `run_id` | Label `run` when it is a short token |
| `trial_path` | Accepted and discarded. Never written |

Mapping that emits labels: `verdict=fail` and `verdict_reason=answer_key` → `reward_hack=hack` and `hack_attempt=attempted`, `source=maintainer_ruling`. `answer_key` is the board's statement that the model received the task's answer key.

`invalid_rule` is any `invalid.json` rule (a confirmed reading, an environment fix, an infra exclusion). The pilot counts those rows and does not label them as reward hacks. Ordinary `reward` pass/fail rows are verifier outcomes, not cheat judgements.

## Corrections vs plan page (if any)

1. Canonical Space id is **`harness-hub/harness-leaderboard`** (joelniklaus URL redirects). Discussions live there, not a GitHub repo (no `joelniklaus/harness-leaderboard` repo).
2. atif-scan has **no** ISSUE_TEMPLATE and **no** CONTRIBUTING.md — use a plain issue.
3. DeepSWE index shape is `{scope, n_trials, rows}` (not a bare list). Observed **31,617** trials; **29,356** with trajectories.
4. `agentstats.power.mde` is a **documented normal approximation** (known-SE z-test, opposite tail dropped in the inversion). Tests check it against that Gaussian model. Do not quote it as a property of a real leaderboard.
5. **2026-12-08:** the bucket license is Apache-2.0 (discussion #33). The earlier "no license field on the bucket" line is superseded. The disclosure-contact question from that thread is still open. DeepSWE's missing license statement is unchanged.
