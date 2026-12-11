# data/

Local workspace for downloaded or generated artifacts.

## Do not commit

- `data/raw/**` — third-party trajectories and large dumps (DeepSWE mirrors, Harness Leaderboard syncs, Terminal Wrench trajectory trees, Harbor jobs)
- `data/processed/**` — derived ATIF copies that still contain tool outputs / patches

`.gitignore` already excludes these paths.

## What stays local even after the 2026-12-08 Apache-2.0 reply

- Raw trajectories, including a Harness Leaderboard trial sample and `results/trials.csv.gz`
- `labels/*.jsonl` that name public trials (the pilot writes these here on purpose; git ignores them)
- Identifying cheat write-ups, until discussion #33's disclosure question has an answer

Synthetic fixtures stay under `fixtures/synthetic/`. Aggregate metrics from a real run can be published later by a person; `reports/pilot_synth_*.json` is the toy detector only.

See `docs/data-sources-and-licenses.md`.
