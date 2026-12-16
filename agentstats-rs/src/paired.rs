//! Paired mean differences with a percentile bootstrap confidence interval.
//!
//! Each row is one paired difference `a_i - b_i`. Without `clusters`, the
//! estimate is the ordinary mean and the bootstrap resamples rows. With
//! `clusters`, rows sharing an id are one task: the estimate is the
//! unweighted mean of per-cluster means and the bootstrap resamples clusters.
//! The interval is the 95% percentile bootstrap (linear type-7 quantiles of
//! `n_boot` replicates), exactly as in the Python original.

use crate::error::{Result, val};
use crate::resample::{bootstrap_means, percentile_interval};
use std::collections::HashMap;
use std::hash::Hash;

#[derive(Debug, Clone, PartialEq)]
pub struct PairedResult {
    pub estimate: f64,
    pub ci95: (f64, f64),
    pub n_clusters: usize,
    pub n_obs: usize,
    pub n_boot: usize,
    pub method: &'static str,
}

/// 95% percentile bootstrap CI for the paired mean difference `a - b`.
///
/// `clusters`, when `Some`, gives a cluster id per observation; ids are
/// grouped preserving first-appearance order (matching the Python
/// implementation, which preserves insertion order).
pub fn paired_diff<C: Eq + Hash + Clone>(
    a: &[f64],
    b: &[f64],
    n_boot: usize,
    seed: u64,
    clusters: Option<&[C]>,
) -> Result<PairedResult> {
    if a.len() != b.len() {
        return Err(val("a and b must have the same length"));
    }
    if a.is_empty() {
        return Err(val("empty input"));
    }
    if n_boot < 1 {
        return Err(val("n_boot must be an integer >= 1"));
    }
    if let Some(cl) = clusters {
        if cl.len() != a.len() {
            return Err(val("clusters must have the same length as a and b"));
        }
    }

    let mut diffs = Vec::with_capacity(a.len());
    for (x, y) in a.iter().zip(b.iter()) {
        let d = x - y;
        if !d.is_finite() {
            return Err(val("paired differences must be finite"));
        }
        diffs.push(d);
    }

    // Per-cluster means (equal weight per cluster, first-appearance order).
    // Without clusters each row is its own cluster.
    let means: Vec<f64> = match clusters {
        Some(cl) => {
            let mut groups: HashMap<C, Vec<usize>> = HashMap::new();
            let mut order: Vec<C> = Vec::new();
            for (i, cid) in cl.iter().enumerate() {
                if !groups.contains_key(cid) {
                    order.push(cid.clone());
                    groups.insert(cid.clone(), Vec::new());
                }
                groups.get_mut(cid).unwrap().push(i);
            }
            order
                .iter()
                .map(|cid| {
                    let idxs = &groups[cid];
                    idxs.iter().map(|&i| diffs[i]).sum::<f64>() / idxs.len() as f64
                })
                .collect()
        }
        None => diffs.clone(),
    };
    let estimate = means.iter().sum::<f64>() / means.len() as f64;

    let replicates = bootstrap_means(&means, n_boot, seed);
    let (lo, hi) = percentile_interval(&replicates, 0.05)?;
    let method = if clusters.is_none() {
        "percentile_bootstrap"
    } else {
        "cluster_percentile_bootstrap"
    };
    Ok(PairedResult {
        estimate,
        ci95: (lo, hi),
        n_clusters: means.len(),
        n_obs: diffs.len(),
        n_boot,
        method,
    })
}

/// Convenience wrapper for the common no-cluster call, with cluster ids
/// supplied as strings (the Python API accepts any hashable).
pub fn paired_diff_str(
    a: &[f64],
    b: &[f64],
    n_boot: usize,
    seed: u64,
) -> Result<PairedResult> {
    paired_diff(a, b, n_boot, seed, None::<&[String]>)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn estimate_is_mean_difference() {
        let r = paired_diff_str(&[1.0, 0.0, 1.0], &[0.0, 0.0, 0.0], 50, 1).unwrap();
        assert!((r.estimate - 2.0 / 3.0).abs() < 1e-15);
        assert_eq!(r.n_obs, 3);
        assert_eq!(r.n_clusters, 3);
        assert_eq!(r.method, "percentile_bootstrap");
    }

    #[test]
    fn constant_difference_collapses() {
        let r = paired_diff_str(&[1.0, 2.0, 3.0], &[0.0, 1.0, 2.0], 30, 0).unwrap();
        assert_eq!(r.ci95, (1.0, 1.0));
    }

    #[test]
    fn clusters_equally_weighted() {
        let r = paired_diff(
            &[0.0, 0.0, 0.0, 3.0],
            &[0.0, 0.0, 0.0, 0.0],
            40,
            0,
            Some(&["a", "a", "a", "b"]),
        )
        .unwrap();
        assert!((r.estimate - 1.5).abs() < 1e-15);
        assert_eq!(r.n_clusters, 2);
        assert_eq!(r.method, "cluster_percentile_bootstrap");
    }

    #[test]
    fn rejects_bad_input() {
        assert!(paired_diff_str(&[1.0], &[1.0, 2.0], 10, 0).is_err());
        assert!(paired_diff_str(&[], &[], 10, 0).is_err());
        assert!(paired_diff_str(&[1.0], &[f64::NAN], 10, 0).is_err());
    }
}
