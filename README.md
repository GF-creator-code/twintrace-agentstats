# TwinTrace × agentstats

**Benign twins, hidden cheats: stress-testing the referees of agent evals.**

Student research monorepo for:

1. **TwinTrace** — a held-out set of ATIF trajectories with **paired cheating / benign twins**, used to measure cheat detectors (atif-scan + LLM judges) by obfuscation tier.
2. **agentstats** — an ATIF-native statistics toolkit (paired CIs, power / MDE, multiple-comparison correction, integrity-adjusted scores).


## 中文摘要

本仓库用逐条配对的作弊 / 良性孪生轨迹（显式、混淆、多步）来准备对 atif-scan 和 LLM 裁判的检验，并只准备把合成 fixture 贡献给上游。agentstats 提供配对自助法置信区间、Holm / Bonferroni、带文档的功效与最小可检测效应，以及把检测器误差折进分数区间的完整性校正。下面的头条符号都是**目标，不是已测结果**。原始第三方轨迹不入库、不重传。

## Status

As of 2026-12-12 (Asia/Shanghai). Stage summary: `docs/status-2026-12-12.md`; aggregate counts: `docs/stage-results.md`.

| Piece | State |
|-------|--------|
| atif-scan `SCHEMA_VERSION` 1 labels, T1–T3 taxonomy, twin pairing | in tree, tested |
| Synthetic T1–T3 fixtures | in `fixtures/synthetic/` (no third-party text) |
| Synthetic twins | 3 cheat/benign pairs under `fixtures/synthetic/twins` (trajectory replay, reference PR, mirror solution patch) |
| Paired percentile-bootstrap CIs, Holm / Bonferroni | implemented, tested on synthetic samples |
| Power / MDE | documented **normal approximation**, tested on the stated Gaussian model |
| Integrity-adjusted scores | Rogan–Gladen + bootstrap; detector-rate uncertainty only if you pass SEs |
| Harness Leaderboard bucket license | **Apache-2.0**, confirmed by @ybelkada in [discussion #33](https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33) on 2026-12-08. Responsible-disclosure contact is still open |
| Trial-index → trial-ID labels | `python -m twintrace.pilot`, atif-scan `SCHEMA_VERSION` 1, tested on a synthetic CSV. No trajectory text |
| Synthetic smoke metrics | `make pilot-synth` writes gitignored `reports/pilot_synth_*.json` (plaintext detector on toy fixtures) |
| Stratified dev sample (Harness Leaderboard) | 39/39 mechanism-labeled, **local only** (labels gitignored) |
| Held-out v1 sample (task-disjoint from dev) | 73/73 downloaded, scanned and mechanism-labeled, **local only**; 2 rows still `pending_review` after the 2026-12-12 re-review |
| Measured detector metrics on real traces | **not started** (targets only; the synthetic report does not fill them) |
| Maintainer outreach | HF discussion #33 posted; atif-scan issue #14 still open with no comments. Drafts stay in `drafts/` |

## Layout

```
twintrace/          # label schema, taxonomy, synthetic twins, count harness
twintrace/pilot/    # trials-index labels and the synthetic pilot report
agentstats/         # statistics package (src layout)
agentstats-rs/      # Rust port of the agentstats computational core (+ pyo3 bindings)
drafts/             # maintainer post drafts (do not post from automation)
docs/               # pinned upstream links, license memo, week-2 pilot, statistics
data/               # local only — raw third-party traces are gitignored
labels/             # local JSONL naming real trials — gitignored except README
fixtures/synthetic/ # only synthetic ATIF / labels / index samples in git
```

## Headline metric targets (not results)

Do **not** treat these symbols as measurements, and do not put them on a resume until a real run produces them with intervals:

| Symbol | Meaning |
|--------|---------|
| A1 / A2 / A3 | atif-scan recall on T1 / T2 / T3 |
| A → B at ≤ C% FPR | recall lift after added detectors, twin FPR cap |
| D%, $E/trial | best LLM judge T3 recall and cost |
| N | newly confirmed missed cheats on public traces (may be 0) |
| F / G | adjacent leaderboard pairs indistinguishable at 95% CI |
| H | rank moves after integrity adjustment |

No cell above has a number in this repository.

## Quick start

```bash
python -m pip install -e ".[dev]"
pytest -q
make pilot-synth
```

`make pilot-synth` writes `reports/pilot_synth_summary.json` and
`reports/pilot_synth_pairs.json`. Both are gitignored. They record the in-repo
plaintext smoke detector on `fixtures/synthetic`, including a paired percentile
bootstrap and the twin false-positive rate on those three pairs. Commands and
column meanings: `docs/week2-pilot.md`.

`agentstats` is also its own package:

```bash
python -m pip install -e "agentstats[dev]"
```

### agentstats-rs (Rust port)

`agentstats-rs/` is a Rust reimplementation of the `agentstats` computational
core (bootstrap resampling is rayon-parallel; ≈400× on the reference
benchmark). It ships pyo3 bindings that return plain dicts keyed exactly like
the Python dataclass fields, so it can serve as a drop-in fast path.
Equivalence is enforced, not assumed: `python equivalence_check.py` compares
the Rust port against the Python original — deterministic functions within
1e-12 relative (including every `note` string), bootstrap within Monte Carlo
error, error paths raising `ValueError` on both sides (172 checks).
Details, build steps and the Windows toolchain note:
`agentstats-rs/README.md`.

```bash
cargo test                       # in agentstats-rs/
python equivalence_check.py      # at repo root
```

The package uses the Rust core automatically: `agentstats.paired_diff`
routes the replicate loop through it when `agentstats_rs` is importable
(validation, the paired differences, the per-cluster means and the point
estimate stay in Python, so the estimate is bit-for-bit identical and every
error message is unchanged). Without the extension — or with
`AGENTSTATS_PURE_PYTHON=1` — the original pure-Python path runs. `pytest`
covers both paths (`agentstats/tests/test_rust_path.py`); package-level
fast-vs-pure comparison is Layer 4 of `equivalence_check.py` (177 checks
total). Reference benchmark through the package API: 1.14 s → 0.003 s
(≈370×).

Local data work: `NEXT_STEPS.md`. Week-2 pilot commands: `docs/week2-pilot.md`. Methods and the approximations they still contain: `docs/statistics.md`.

## Upstream rules we follow

- **atif-scan** (MIT): real labels / traces stay out of their repo; contribute synthetic fixtures + detectors only (`SECURITY.md`, `docs/improvement-loop.md`). Do not clone that repo just to read it; the pin is in `docs/pinned-upstream.md`. Run `uvx atif-scan==0.8.24` when you want the tool.
- **Harness Leaderboard** bucket `harness-hub/harness-leaderboard`: **Apache-2.0** as of 2026-12-08. @ybelkada confirmed that in [discussion #33](https://huggingface.co/spaces/harness-hub/harness-leaderboard/discussions/33) and the bucket root now has an Apache-2.0 `LICENSE`. Small local pulls of `results/trials.csv.gz` (and a single trial, if you need the folder-name shape) are allowed. Do not download the full bucket. Do not commit or republish raw trajectories. `python -m twintrace.pilot` emits trial-ID labels only; `labels/*.jsonl` that name real trials stay gitignored. The responsible-disclosure question in that thread is still unanswered.
- **Terminal Wrench** (Apache-2.0): allowed cheat-seed source for local use. Do not commit trajectory dumps; keep them under `data/raw/`.

## License

MIT for original code in this repository (`LICENSE`). Third-party data remains under its own terms (`docs/data-sources-and-licenses.md`).
