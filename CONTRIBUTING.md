# Contributing

## Scope

This is a student research monorepo. Prefer small, reviewed changes:

- schema / taxonomy clarifications
- pipeline code and statistical routines with tests against known values
- synthetic fixtures under `fixtures/synthetic/`
- agentstats statistical routines with tests against known values

## Hard rules

1. **Never commit** third-party raw trajectories (DeepSWE, Harness Leaderboard, Terminal Wrench dumps, Harbor job archives).
2. **Never commit** labels that name real external trials under `labels/` (gitignored). Demo labels belong in `fixtures/synthetic/`. `python -m twintrace.pilot` may write a real JSONL only under that gitignored path, and the file must stay trial ids plus the atif-scan fields (no trajectory text, no `trial_path`).
3. Upstream PRs to **atif-scan** must use **synthetic fixtures only** and match their detector plugin style (`examples/demo_pack.py`).
4. Do not invent evaluation numbers. Leave metrics as targets until computed.
5. Do not open issues/PRs/discussions on upstream projects from automation; humans paste drafts from `drafts/`.

## Dev checks

```bash
python -m pip install -e ".[dev]"
pytest -q
```

## Code style

Python 3.11+. Keep modules small; prefer typed dataclasses for schemas.
