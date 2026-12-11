# reports/

Local scan and pilot outputs. Generated JSON and HTML are gitignored.

`make pilot-synth` writes `pilot_synth_summary.json` and `pilot_synth_pairs.json`. Those files are the in-repo plaintext detector on `fixtures/synthetic` (`synthetic_only: true`). They are not README headline metrics. `python -m twintrace.pilot --summary` can also write a counts-only `pilot_index_counts.json` here.

`reports/heldout_v1_notes.md` is a committed descriptive download and scan tally for held-out v1. `reports/heldout_v1_mechanism.md` is the mechanism table for all 73 trials. Neither is recall or precision. `reports/heldout_v1_atif_scan.json` stays gitignored with the other `reports/*.json` files.

`reports/week2_mechanism_labels.md`, `reports/week2_mechanism_expansion.md`, `reports/week2_mechanism_remainder.md`, and `reports/week2_mechanism_complete.md` are committed trial-ID notes. They do not contain trajectory bodies, and they are not recall or precision. `reports/week2_mismatch_review.md` and `reports/week2_scan_unknown_vs_nomatch.md` stay gitignored. `labels/*.jsonl` stays gitignored.

## Public copy

Reports that list real harness-leaderboard trial IDs are kept out of this public repository. Aggregate descriptive counts are in `docs/stage-results.md`. References elsewhere to `reports/week2_*.md` or `reports/heldout_v1_mechanism.md` point to those local-only reports.
