# agentstats-rs

Rust port of the `agentstats` Python package (from
[twintrace-agentstats](https://github.com/GF-creator-code/twintrace-agentstats)):
ATIF-native statistics for coding-agent / harness evaluations.

Paired intervals are percentile bootstrap (parallel over replicates via
rayon). Holm and Bonferroni are exact p-value adjustments. Power and MDE
are the documented normal approximation for a paired two-level model.
`adjust` (integrity) is the Rogan–Gladen / precision-recall misclassification
correction with a delta-method interval. None of these functions ship
measured leaderboard results.

## Modules

| Rust module | Python source | Notes |
|---|---|---|
| `normal` | `statistics.NormalDist` | erf (series + continued fraction), **Wichura AS241** `inv_cdf` — the same algorithm CPython uses, quantiles agree to ~1e-16 |
| `resample` | `agentstats.resample` | type-7 quantiles, rayon-parallel bootstrap with per-replicate seeded RNG (reproducible across thread counts) |
| `paired` | `agentstats.paired` | paired/clustered mean difference, percentile bootstrap CI |
| `multiple` | `agentstats.multiple` | Holm / Bonferroni, stable sort on ties |
| `power` | `agentstats.power` | SE / MDE / power / tasks_needed / runs_needed, exact note strings |
| `integrity` | `agentstats.integrity` | `adjust` with delta-method variance, clipping notes, costs |

## Tests and equivalence

- `cargo test` — 34 unit tests, including every hand-checked constant from
  the original Python test suite (holm hand-calc, `mde = 0.09905099528998364`,
  `tasks_needed = 196.22199335872713`, Rogan–Gladen finite differences, …).
- `python equivalence_check.py` (repo root) — 172 checks against the Python
  original: deterministic functions within 1e-12 relative (including every
  `note` string), bootstrap within Monte Carlo error (independent RNG
  streams), error paths raising `ValueError` on both sides.

Benchmark (n=200 diffs, n_boot=20 000, Windows, 18 threads):
Python `paired_diff` 1.20 s → Rust 0.003 s (**≈400×**).

## Build

Requires Rust ≥ 1.85 and Python ≥ 3.11.

```bash
# pure Rust tests
cargo test

# Python extension (maturin; wheel lands in target/wheels/)
maturin build --release
pip install target/wheels/agentstats_rs-*.whl

# equivalence harness against the Python original
# (expects ../agentstats/src on the path — i.e. run from a checkout of
#  twintrace-agentstats with this repo cloned alongside)
python ../equivalence_check.py
```

### Toolchain note (Windows)

This workspace builds with the **GNU toolchain** (`x86_64-pc-windows-gnu`)
via a directory-level `rustup override` — the machine's MSVC environment is
missing the Windows SDK (`kernel32.lib` not found by `link.exe`). Fix the SDK
and remove the override if you prefer MSVC:

```bash
rustup override unset            # back to the default msvc toolchain
```

GNU builds link with mingw-w64 (WinLibs UCRT); the produced `.pyd` loads
fine under CPython 3.14.

## API

The pyo3 module is `agentstats_rs`. `agentstats.paired_diff` in the parent
repo imports the narrow binding `bootstrap_percentile_interval` (parallel
replicate loop + percentile interval only) and uses it as an optional fast
path — input validation and the point estimate stay in Python, so estimates
are bit-for-bit identical and errors unchanged; set `AGENTSTATS_PURE_PYTHON=1`
to disable. The general functions return plain dicts keyed
exactly like the Python dataclass fields (`estimate`, `ci95`, `n_clusters`,
`method`, `adjusted_score`, `misclassification_cost`, …), so the Rust port
is a drop-in computational core for callers of the Python package.

Not ported (deliberately): the ATIF/Harbor JSON readers in
`agentstats.load` — IO-bound path handling, no statistics.
