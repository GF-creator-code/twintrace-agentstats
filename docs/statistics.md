# Statistical methods in agentstats

These routines are for later analysis of trajectories you already have locally.
Nothing in this file is a measurement from Terminal Wrench, DeepSWE, atif-scan,
or the Harness Leaderboard. Tests check the formulas on synthetic draws from
the distributions named below.

## Paired differences

`agentstats.paired.paired_diff` estimates the mean of paired score differences.
Without `clusters`, each row is its own cluster. With `clusters`, the estimate
is the unweighted mean of the per-cluster means (each task counts once) and the
bootstrap resamples clusters.

The 95% interval is a **percentile bootstrap** using linear (Hyndman–Fan type 7)
quantiles of `n_boot` replicates. That is a Monte Carlo approximation to the
bootstrap distribution. It is **not** a BCa interval and **not** an exact
confidence interval. A constant difference, or a single cluster, collapses the
interval onto the point estimate.

## Holm and Bonferroni

`holm` and `bonferroni` are exact algebraic adjustments of the p-values you
pass in. They are not approximations. `rejected_at_0_05` means
`adjusted <= 0.05`. Holm's adjusted p-values are less than or equal to
Bonferroni's for the same raw p-value.

## Power and minimum detectable effect

Model for the paired difference on task `i`, run `r`:

```
Y_ir = Δ + τ_i + ε_ir
τ_i  ~ N(0, sd_task²)
ε_ir ~ N(0, sd_run²)
```

`sd_task` and `sd_run` are standard deviations of the **paired difference**,
not of one arm. They are passed in already on that scale: the formulas do not
multiply by an extra `√2`. If you only have a per-system SD `s` and a
within-task correlation `ρ` between the two arms, convert with
`s * sqrt(2 * (1 - ρ))` (`ρ = 0` when the runs are independent).

The estimator averages per-task run-means with equal task weight. With the
variance components treated as known,

```
SE = sqrt(sd_task² / n_tasks + sd_run² / (n_tasks * k_runs))
```

`paired_difference_se` is that SE. `power` is the two-sided normal power of
the known-SE z-test, including the opposite tail. `mde` uses the closed form
`(z_{1-α/2} + z_{power}) * SE`. **This is a normal approximation.** The
inversion drops the opposite tail (negligible at α = 0.05 and power 0.8).
It is optimistic relative to a t-test that estimates SE from the same sample,
especially at small `n_tasks`.

`tasks_needed` and `runs_needed` invert that MDE. They return a real-valued
size; round up. `runs_needed` is infeasible when between-task variance alone
already exceeds the target. `paired_binary_difference_sd` is the marginal SD
of one paired 0/1 difference from the two discordance probabilities.

These are formulas. They are not detector metrics and not a property of a
real board.

## Synthetic pilot

`make pilot-synth` calls `paired_diff` on three synthetic detector flags (cheat minus benign), `n_boot=2000`, `seed=0`, and writes the estimate and the percentile interval to `reports/pilot_synth_summary.json`. The file is gitignored and marked `synthetic_only`. The same command records the smoke detector's twin false-positive rate on those benign twins. See `docs/week2-pilot.md`. That file is not a Harness Leaderboard measurement.

## Integrity-adjusted scores

`adjust` estimates the clean pass rate `θ = p * (1 - π)`, where `p` is the
raw pass rate and `π` is the cheat prevalence among passes. Flags on failures
are ignored.

`flagged_pass_rate` `q = P(flag | pass)` is required. Precision and recall
alone do not identify `π`. The caller then supplies one of:

- precision and recall: `π = precision * q / recall`
- recall and false-positive rate: Rogan–Gladen `π = (q - FPR) / (recall - FPR)`
- precision, recall, and `validation_prevalence`: precision is converted to an
  FPR with `fpr_from_precision_recall`, then Rogan–Gladen is used

Precision, recall, and FPR are **caller inputs**. They are not TwinTrace
measurements and not a property of a public leaderboard.

`π` is clipped to `[0, 1]`. Clipping biases the point estimate at the
boundary; `unclipped_prevalence` keeps the raw ratio. The interval is a Wald
delta-method interval. It includes multinomial sampling variance when
`n_trials` is given, and detector-rate standard errors when those are given.
Without either source the interval is the point estimate.
