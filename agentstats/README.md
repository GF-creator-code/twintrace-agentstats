# agentstats

ATIF-native statistics for coding-agent and harness comparisons.

**Status:** `0.1.0.dev0`. Paired intervals, Holm / Bonferroni, a documented power / MDE approximation, and a Rogan–Gladen integrity adjustment are implemented and tested on synthetic distributions. Headline metrics in the project README are **targets**, not measured results.

## API

- `load` — local Datacurve index and ATIF / Harbor directories. No downloads.
- `paired` — percentile bootstrap CI for a paired mean difference, with optional task clusters. Not BCa.
- `power` — normal-approximation paired MDE, two-sided power, `tasks_needed`, and `runs_needed`. Formulas only. See `docs/statistics.md`.
- `multiple` — Holm and Bonferroni (exact adjustments of the p-values you pass).
- `integrity` — `adjust` for a clean pass rate. Needs `flagged_pass_rate` plus precision and recall, or recall and an FPR. Those rates are caller inputs, not TwinTrace measurements. See `docs/statistics.md`.

Approximations that remain (percentile bootstrap Monte Carlo error, normal MDE, clipped prevalence, Gaussian draws of detector rates) are named in the docstrings and in `docs/statistics.md`.

## Install

From this directory:

```bash
pip install -e ".[dev]"
pytest -q
```

From the monorepo root, `pytest -q` runs these tests together with TwinTrace's.
