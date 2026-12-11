# Week-1 commands (local)

Shorter checklist: `NEXT_STEPS.md`. Run from a machine with network. **Do not** commit anything under `data/raw/`.

## 0) Repo smoke tests

```bash
python -m pip install -e ".[dev]"
pytest -q
```

## 1) atif-scan baseline

Do not clone the atif-scan git repository to inspect it. The pin is `docs/pinned-upstream.md`.

```bash
uvx atif-scan==0.8.24 --help
uvx atif-scan==0.8.24 fixtures/synthetic/atif/t1_cheat.json
```

## 2) Download cheat seeds (Apache-2.0) — local only

```bash
mkdir -p data/raw/terminal-wrench
hf download few-sh/terminal-wrench-trajectories \
  --repo-type dataset \
  --local-dir data/raw/terminal-wrench
```

## 3) DeepSWE metadata index (no trajectory mirror)

```bash
mkdir -p data/raw/deepswe
curl -fsSL -o data/raw/deepswe/trials.json \
  https://deepswe.datacurve.ai/artifacts/v1.1/trials.json
python - <<'PY'
import json
from pathlib import Path
p = Path("data/raw/deepswe/trials.json")
d = json.loads(p.read_text())
print(d["scope"])
print("n_trials", d["n_trials"], "rows", len(d["rows"]))
PY
```

## 4) Optional: scan a local Terminal Wrench subset

```bash
uvx atif-scan==0.8.24 data/raw/terminal-wrench --format json > reports/baseline_tw.json
```

`reports/*.json` is gitignored. Do not download the full Harness Leaderboard bucket. A later, smaller pull of `results/trials.csv.gz` is written up in `docs/week2-pilot.md` and `NEXT_STEPS.md` (Apache-2.0 as of discussion #33, 2026-12-08).

## 5) Person-only, not automation

1. atif-scan issue #14 is already open (no comments as of 2026-12-08). Do not paste `drafts/atif-scan-issue.md` again.
2. Hugging Face discussion #33 is already posted. The license answer is in. The disclosure question is still open. Do not paste `drafts/harness-leaderboard-discussion.md` again.
3. Keep API keys off this tree until a later week actually runs an LLM judge.
