# Next steps (on your machine)

Week-2 code is in the tree: `python -m twintrace.pilot` and `make pilot-synth`. Details: `docs/week2-pilot.md`. License memo: `docs/data-sources-and-licenses.md`.

## Done in this repository

- MIT license, label schema, T1–T3 synthetic fixtures, and `agentstats` paired bootstrap are in tree and covered by pytest.
- Harness Leaderboard bucket license is recorded as **Apache-2.0** ([discussion #33](https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33), @ybelkada, 2026-12-08). Small index and single-trial pulls are allowed. Raw trajectories stay gitignored.
- `python -m twintrace.pilot` maps a local trials index to trial-ID labels. Tests use `fixtures/synthetic/indexes/` only.
- `make pilot-synth` writes gitignored `reports/pilot_synth_*.json` for the in-repo plaintext detector on those fixtures. README symbols A1/A2/A3 and N stay targets.
- atif-scan 0.8.24 accepts the six synthetic ATIF files (directory scans need `--pattern '*.json'`). That acceptance is a parse check, not a recall.
- `python -m twintrace.pilot.scan_status` counts `match`, `no_match`, and `unknown` separately for `lookup.*` and `access.*` checks. The contract is tested on `fixtures/synthetic/scans/detail_min.json`. `unknown` is not a negative.

Already done on a local machine, and not repeated here as measurements: a Terminal Wrench subset was scanned with `uvx atif-scan==0.8.24`, and the DeepSWE index was pulled for metadata only. The mechanism table, the expansion-round notes, and the remainder-round notes are in `reports/week2_mechanism_labels.md`, `reports/week2_mechanism_expansion.md`, and `reports/week2_mechanism_remainder.md`. These stay local and gitignored:

- `reports/week2_mismatch_review.md`
- `reports/week2_scan_unknown_vs_nomatch.md`
- `labels/hlb_stratified_v2_mechanism.jsonl`
- `data/raw/harness-leaderboard/pilot-derived/` (including `make_mechanism_labels.py`)

The notes are descriptive. They are not a recall. stratified_v2 is mechanism-labeled 39/39 (`reports/week2_mechanism_complete.md`). Three synthetic miss-mechanism twin pairs live in `fixtures/synthetic/twins/`. Held-out v1 notes are in `reports/heldout_v1_notes.md` and `docs/heldout-selection-plan.md`. The 73 trajectories and the atif-scan JSON stay gitignored under `data/raw/` and `reports/*.json`. Held-out v1 is mechanism-labeled 73/73 in `reports/heldout_v1_mechanism.md`. After the 2026-12-12 re-review, two `pending_review` rows are still undecided (one was re-tagged `answer_key_mirror`). Descriptive miss patterns are in `docs/atif-scan-miss-patterns.md` and have not been posted upstream. The JSONL stays gitignored. See `docs/week2-pilot.md` (through Post heldout-v1 mechanism (complete)).

## Deferred (not this pull request)

| Item | Why it waits |
|------|----------------|
| Disclosure contact | Discussion #33 answered the license and did not name a private contact or a timeline. Identifying cheat write-ups stay unpublished. |
| atif-scan [#14](https://github.com/huggingface/atif-scan/issues/14) | Open, no comments as of 2026-12-08. Alignment questions are unanswered, so no upstream PR. |
| Full trajectory corpus | `runs/` is the multi-terabyte bucket. It is not downloaded and is not a week-2 task. |
| Real `results/trials.csv.gz` | A person downloads that one index locally (section 2) and maps it with the pilot (section 3). The file stays under `data/raw/`. |
| Headline A1/A2/A3 and N | No real-trace detector run is in this repository. |

## Do not

- Do not download the Harness Leaderboard bucket (`runs/` is terabytes). The Apache-2.0 clearance covers use of the data. It does not mean mirroring it.
- Do not commit `data/raw/`, `data/processed/`, or `labels/*.jsonl` that name real trials.
- Do not put trajectory text, patches, tool output, or `trial_path` into a label file. The pilot drops those fields; keep it that way if you edit the mapping.
- Do not open issues or pull requests on huggingface/atif-scan, and do not post on the Hugging Face discussion. Issue #14 and discussion #33 already exist.
- Do not write A1/A2/A3 or N into the README from `reports/pilot_synth_*.json`. That report is the plaintext smoke detector on `fixtures/synthetic`.

## 1. Confirm the tree

```bash
python -m pip install -e ".[dev]"
pytest -q
make pilot-synth
```

Read `reports/pilot_synth_summary.json` only as a synthetic-only record (`synthetic_only` is true). It is gitignored.

## 2. Download the trials index only

```bash
mkdir -p data/raw/harness-leaderboard
curl -fsSL -o data/raw/harness-leaderboard/trials.csv.gz \
  https://huggingface.co/buckets/harness-hub/harness-leaderboard/resolve/results/trials.csv.gz
```

That URL is the one in the bucket's `results/README.md`. When checked on 2026-12-08 the object was about 10 MB (`10162041` bytes, uploaded 2026-12-05, release v0.1.16). Re-check the size before you pull. Do not pass `--local-dir` at the bucket root, and do not recurse into `runs/`.

Optional, one trial: after you have read the CSV locally, fetch a single `trial_path` with the same `resolve/` prefix if you need to see the folder-name shape. The bucket README says some folders are withheld because they hold a credential fragment. Skip those. Keep the download under `data/raw/`.

`audits/atif-scan/0.7.3/` is the stale batch @nikkikaelar and `audits/README.md` described. Do not use it as the current scan. Later work can read per-run `atif-*.jsonl` / `atif-backfill.jsonl` and `reviews/atif-scan.json` locally. This step does not download them.

## 3. Map the index to trial-ID labels

```bash
python -m twintrace.pilot \
  --index data/raw/harness-leaderboard/trials.csv.gz \
  --out labels/harness-leaderboard.jsonl \
  --created 2026-12-08 \
  --summary reports/pilot_index_counts.json
```

Both outputs are gitignored. The summary is counts only. The JSONL is atif-scan `schema_version` 1 for `fail` + `answer_key` rows. Other verdicts are counted and skipped, including `invalid_rule`. If many `trial` / `trial_id` values miss the `task__id` pattern, `bad_trial_id` in the summary will say so. Fix the mapping in code with a fixture test before you invent a rewrite of public ids.

## 4. Wait on atif-scan issue #14

https://github.com/huggingface/atif-scan/issues/14 is open. As of 2026-12-08 it has no comments. Leave it. The alignment questions (label fields, contribution path, blind hunt) are unanswered, so do not open an atif-scan PR from this work yet.

## 5. Optional disclosure follow-up

Discussion #33 (https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33) closed the license question. @ybelkada confirmed Apache-2.0 and pointed at the bucket `LICENSE`. The second question — who to contact before an identified cheat write-up, and on what timeline — has no maintainer answer. A person may ask that again in the same thread. Do not post it from automation, and do not publish identifying cheat cases until there is a contact.
