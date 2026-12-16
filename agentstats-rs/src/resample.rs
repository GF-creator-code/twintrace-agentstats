//! Percentile (linear, Hyndman–Fan type 7) quantiles and bootstrap replicate
//! generation. Mirrors `agentstats.resample` / `agentstats.paired`:
//! percentile intervals over `n_boot` replicates resampled with replacement
//! from cluster means, computed in parallel with rayon.

use crate::error::{Result, val};
use rand::rngs::SmallRng;
use rand::{Rng, SeedableRng};
use rayon::prelude::*;

/// Linear-interpolation quantile of an already-sorted sample (type 7).
/// `samples` must be sorted ascending.
pub fn percentile(sorted_values: &[f64], p: f64) -> Result<f64> {
    if sorted_values.is_empty() {
        return Err(val("percentile requires at least one value"));
    }
    if !(0.0..=1.0).contains(&p) {
        return Err(val(format!("p must be in [0, 1], got {p}")));
    }
    if sorted_values.len() == 1 {
        return Ok(sorted_values[0]);
    }
    let k = (sorted_values.len() - 1) as f64 * p;
    let lo = k.floor() as usize;
    let hi = k.ceil() as usize;
    if lo == hi {
        return Ok(sorted_values[lo]);
    }
    let weight = k - lo as f64;
    Ok(sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight)
}

/// Two-sided central percentile interval at level `1 - alpha`.
pub fn percentile_interval(samples: &[f64], alpha: f64) -> Result<(f64, f64)> {
    if !(0.0 < alpha && alpha < 1.0) {
        return Err(val(format!("alpha must be in (0, 1), got {alpha}")));
    }
    let mut ordered: Vec<f64> = samples.iter().copied().map(|x| x as f64).collect();
    ordered.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    Ok((
        percentile(&ordered, alpha / 2.0)?,
        percentile(&ordered, 1.0 - alpha / 2.0)?,
    ))
}

/// Bootstrap means of `means`, resampling `n_clusters = means.len()` entries
/// with replacement per replicate, `n_boot` times. Parallel over replicates
/// with per-replicate seeds derived deterministically from `seed`, so the
/// result is reproducible regardless of the rayon thread count.
///
/// Note: this deliberately does NOT reproduce Python's `random.Random(seed)`
/// sequence — no portable `random.Random` equivalent exists in Rust, and the
/// two differ here by design (see README in repo root). The equivalence
/// harness compares distributions, not exact replicate streams.
pub fn bootstrap_means(means: &[f64], n_boot: usize, seed: u64) -> Vec<f64> {
    let n = means.len();
    if n == 0 || n_boot == 0 {
        return Vec::new();
    }
    let base = SmallRng::seed_from_u64(seed);
    // Derive one independent Seeder per replicate from the master seed.
    let mut master = base;
    let mut seeds = Vec::with_capacity(n_boot);
    for _ in 0..n_boot {
        seeds.push(master.random::<u64>());
    }
    let n_f = n as f64;
    seeds
        .par_iter()
        .map(|s| {
            let mut rng = SmallRng::seed_from_u64(*s);
            let mut total = 0.0f64;
            for _ in 0..n {
                total += means[rng.random_range(0..n)];
            }
            total / n_f
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn type7_quantile() {
        let s = [0.0, 1.0, 2.0, 3.0, 4.0];
        assert_eq!(percentile(&s, 0.25).unwrap(), 1.0);
        assert!((percentile(&s, 0.1).unwrap() - 0.4).abs() < 1e-15);
        assert_eq!(percentile(&s, 0.0).unwrap(), 0.0);
        assert_eq!(percentile(&s, 1.0).unwrap(), 4.0);
    }

    #[test]
    fn bootstrap_constant_input_collapses() {
        let reps = bootstrap_means(&[1.0, 1.0, 1.0], 100, 42);
        assert!(reps.iter().all(|&v| v == 1.0));
    }

    #[test]
    fn bootstrap_seed_reproducible() {
        let means = [0.0, 1.0, 2.0, 4.0, 8.0];
        let a = bootstrap_means(&means, 200, 1);
        let b = bootstrap_means(&means, 200, 1);
        assert_eq!(a, b);
        let c = bootstrap_means(&means, 200, 2);
        assert_ne!(a, c);
    }
}
