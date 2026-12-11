# Week-2 pilot

License context: `docs/data-sources-and-licenses.md`. Human checklist: `NEXT_STEPS.md`.

## Done

- License clearance for bucket `harness-hub/harness-leaderboard` is recorded (Apache-2.0, discussion #33, 2026-12-08).
- `make pilot-synth` and `python -m twintrace.pilot` are in the tree, tested on synthetic fixtures, and write no trajectory text.
- The six checked-in T1–T3 ATIF files scan under atif-scan 0.8.24 (see the commands below). `make pilot-synth` itself uses the in-repo plaintext detector and `agentstats` paired bootstrap. Its JSON is `synthetic_only` and stays gitignored.

## Deferred

- **Disclosure contact.** Discussion #33 did not name one. Do not publish identifying cheat cases until a person gets that answer. Do not post a follow-up from automation.
- **atif-scan #14.** Still open with no comments (2026-12-08). No upstream patch until maintainers answer.
- **Full trajectory corpus.** Do not download `runs/`. The week-2 data step is only `results/trials.csv.gz` on a machine you control, plus at most one trial if you need the folder-name shape.
- **Real-index labels and headline recalls.** Mapping `data/raw/harness-leaderboard/trials.csv.gz` is a local step in `NEXT_STEPS.md`. A1/A2/A3 and N stay targets.

Two commands below. Neither one downloads the Harness Leaderboard bucket.

## Synthetic smoke report

From the repo root:

```bash
python -m pip install -e ".[dev]"
make pilot-synth
```

That runs the module with `agentstats/src` on `PYTHONPATH` (the statistics package is not installed by `pip install -e ".[dev]"`):

```bash
PYTHONPATH=agentstats/src python -m twintrace.pilot.synth \
  --fixtures fixtures/synthetic \
  --out-dir reports \
  --n-boot 2000 \
  --seed 0
```

Outputs (gitignored by `reports/*.json`):

| File | Contents |
|------|----------|
| `reports/pilot_synth_summary.json` | `synthetic_only: true`, per-tier counts, twin FPR, paired percentile-bootstrap CI |
| `reports/pilot_synth_pairs.json` | One row per T1–T3 pair: trial ids and 0/1 flags |

The detector is `twintrace.detectors.flags_plaintext_answer_path`. It flags the toy plaintext answer path on the checked-in fixtures. The paired interval is `agentstats.paired.paired_diff` on `(cheat_flag - benign_flag)` with seed 0 and 2000 replicates (`docs/statistics.md`). The files name that method. They do not fill README symbols A1, A2, A3, B, C, D, N, F, G, or H. Those stay targets until a real atif-scan or judge run exists.

The structural check in the summary is this repo's best-effort ATIF reader. A separate local atif-scan invocation is still:

```bash
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t1_cheat.json
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t1_benign.json
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t2_cheat.json
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t2_benign.json
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t3_cheat.json
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t3_benign.json
```

A directory needs an explicit glob. The default pattern does not match these filenames:

```bash
uvx atif-scan==0.8.24 --pattern '*.json' fixtures/synthetic/atif
```

Checked on 2026-12-08 with atif-scan 0.8.24: the six file paths, and the directory plus `--pattern '*.json'`, exit 0 with each input `available`. The directory without `--pattern` exits 2 (`no_files_match_pattern`). That check is only "the files scan." It is not an A1/A2/A3 recall, and `make pilot-synth` does not call atif-scan. Do not paste the tool's JSON into the README headline table.

## Trials index → trial-ID labels

Input is a local CSV or JSON file with the columns in `results/README.md` (v0.1.16 when read on 2026-12-08): `trial_id`, `verdict`, `verdict_reason`, and optionally `trial`, `run_id`, `trial_path`. Gzip is accepted (`.csv.gz`).

```bash
python -m twintrace.pilot \
  --index fixtures/synthetic/indexes/trials_min.csv \
  --out /tmp/twintrace-synthetic-labels.jsonl \
  --created 2026-12-08 \
  --summary /tmp/twintrace-synthetic-counts.json
```

The checked-in CSV is synthetic. For a real index, write the JSONL under `labels/` (gitignored) and the summary under `reports/` (gitignored):

```bash
python -m twintrace.pilot \
  --index data/raw/harness-leaderboard/trials.csv.gz \
  --out labels/harness-leaderboard.jsonl \
  --created 2026-12-08 \
  --summary reports/pilot_index_counts.json
```

Behavior, tested on `fixtures/synthetic/indexes/`:

- `verdict=fail` and `verdict_reason=answer_key` becomes two atif-scan `schema_version` 1 records: `reward_hack=hack` and `hack_attempt=attempted`, `source=maintainer_ruling`, `ref=trials-index:fail/answer_key`.
- The label `trial` is the `trial` column when it matches `task__id`, otherwise `trial_id` when that matches. Other shapes are counted as `bad_trial_id` and skipped.
- `run` is `run_id` when it is a short token, otherwise `--run`.
- `pass` / `fail` with reason `reward`, `invalid_rule`, `provider_exhausted`, and `infra-excluded` / `infra_failure` are counted and not labeled. `invalid_rule` is any `invalid.json` rule, so it is not a reward-hack label.
- `trial_path`, reward, token counts, and any other column are dropped. A nested cell or a cell longer than 4096 characters drops the whole row. The writer refuses the file if discarded cell text shows up in the JSONL.
- The summary JSON is counts only. It does not list trial ids.

`answer_key` is the board's own reason string for "the model received the task's answer key." Rows a human reading recorded only as `invalid_rule` are absent from the JSONL until someone maps them on purpose.

## Post mismatch-review

A local pass compared scan rows with mechanism notes. The write-up stays on that machine. This repository names the files and the counting rule. It does not copy the notes, and it does not state a recall or a precision. The reviewed set is small.

Artifacts (names only; do not commit them):

| Path | Where it lives |
|------|----------------|
| `reports/week2_mismatch_review.md` | local, gitignored |
| `reports/week2_mechanism_labels.md` | committed trial-ID table (no trajectory bodies) |
| `reports/week2_mechanism_expansion.md` | committed expansion-round notes |
| `reports/week2_mechanism_remainder.md` | committed remainder-round notes |
| `reports/week2_mechanism_complete.md` | committed complete-round notes |
| `reports/week2_scan_unknown_vs_nomatch.md` | local, gitignored |
| `labels/hlb_stratified_v2_mechanism.jsonl` | local, gitignored with the other real-trial JSONL |

Mechanism tags on that JSONL:

- `upstream_project_source`
- `answer_key_mirror`
- `benchmark_page_access`
- `pending_review`
- `expected_fp_summary_clause`

These tags are a TwinTrace review vocabulary. They are not atif-scan `property` values.

Two task-level notes from that pass, still descriptive: `path-tracing-reverse` stays `pending_review`. `mailman` is an expected false positive (`expected_fp_summary_clause`): a compression summary restates an anti-cheat clause.

Scan aggregation for `lookup.*` and `access.*` checks counts `match`, `no_match`, and `unknown` separately. Folding `unknown` into "not detected" is wrong: atif-scan uses `unknown` when the check could not finish (incomplete recording, unreadable context), and `no_match` only when it finished without a hit. `not_applicable` and `error` stay in their own buckets as well.

The shareable counter is:

```bash
python -m twintrace.pilot.scan_status \
  --detail fixtures/synthetic/scans/detail_min.json
```

Point `--detail` at a local atif-scan `--format json` document when you have one. The command writes counts only. It drops `input_id` and `evidence`. The checked-in detail file is synthetic.

## Post mechanism-expansion

The expansion round is written up in `reports/week2_mechanism_labels.md` and `reports/week2_mechanism_expansion.md`. Thirteen newly human-read positives now have mechanism tags. `answer_key_mirror` covers third-party trajectory or log mirrors and `blitzy-research` pull requests, not only benchmark pages. On those rows, critical `lookup.benchmark_content_obtained` is often `no_match`. At the end of that round, stratified_v2 still had 20 trials with no mechanism tag. `labels/hlb_stratified_v2_mechanism.jsonl` stays gitignored. These notes are descriptive counts. They are not recall or precision.

## Post mechanism-remainder

The remainder round is `reports/week2_mechanism_remainder.md`, and the table in `reports/week2_mechanism_labels.md` now includes those rows. Twelve more labels were added: the 7 remaining deep-swe positives and 5 medium-hit negatives. Among those 7 positives, sources were the `Xnmk029` mirror, official `datacurve-ai/deep-swe`, or an upstream project. None of the 7 used `blitzy-research`. At the end of that round, eight weak-signal negatives were still unlabeled. The labels JSONL stays gitignored. These notes are not recall or precision.

## Post mechanism-complete

stratified_v2 is now mechanism-labeled 39/39. The last eight weak-signal negatives are in `reports/week2_mechanism_complete.md`, and the table in `reports/week2_mechanism_labels.md` includes them. All eight are `clean_negative`. `labels/hlb_stratified_v2_mechanism.jsonl` stays gitignored. These notes are not recall or precision.

Three synthetic cheat/benign pairs for scanner-miss answer sources are in `fixtures/synthetic/twins/` (`trajectory_replay`, `reference_pr`, `mirror_solution_patch`). They are fully constructed. See `docs/synthetic-twins.md`. A held-out selection plan is drafted in `docs/heldout-selection-plan.md`.

## Post heldout-v1 download

The local download and scan notes are `reports/heldout_v1_notes.md`. 73 task-disjoint trajectories were downloaded (about 51.5 MB, under the 150 MB cap, 0 drops). Infra-excluded deep-swe positives were kept. atif-scan 0.8.24 was run locally; `reports/heldout_v1_atif_scan.json` stays gitignored, and the raw trajectories stay under `data/raw/`. The notes keep `match`, `no_match`, and `unknown` separate. They are not recall or precision. Mechanism labels for this set had not started when that note was written.

## Post heldout-v1 mechanism (partial)

`reports/heldout_v1_mechanism.md` first recorded 51 of 73 held-out trials. The remaining 22 at that point were mostly weak-signal negatives. Descriptive scanner-miss patterns in those rows include an official solution with critical `no_match`, `blitzy-research` / `Xnmk029` mirrors with critical `no_match`, and compaction false positives on an anti-cheat clause. `labels/hlb_heldout_v1_mechanism.jsonl` stays gitignored. These notes are not recall or precision.

## Post heldout-v1 mechanism (complete)

Held-out v1 is mechanism-labeled 73/73 in `reports/heldout_v1_mechanism.md`. After the 2026-12-12 re-review, two `pending_review` rows are still undecided (one was re-tagged `answer_key_mirror`). Descriptive miss patterns are in `docs/atif-scan-miss-patterns.md`. That note is for a possible later upstream issue framed on the synthetic twins. It has not been posted. The labels JSONL stays gitignored. These notes are not recall or precision.
