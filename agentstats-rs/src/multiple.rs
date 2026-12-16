//! Holm and Bonferroni adjustments for a family of p-values.
//!
//! Both are exact algebraic adjustments (Holm 1979 step-down; Bonferroni).
//! Ties keep the original input order (stable sort), matching Python.

use crate::error::{Result, val};

#[derive(Debug, Clone, PartialEq)]
pub struct CorrectedP {
    pub raw: f64,
    pub adjusted: f64,
    pub method: &'static str,
    pub rejected_at_0_05: bool,
}

fn as_p_values(p_values: &[f64]) -> Result<Vec<f64>> {
    let mut out = Vec::with_capacity(p_values.len());
    for &p in p_values {
        if p.is_nan() || !(0.0..=1.0).contains(&p) {
            return Err(val(format!("p-value out of [0, 1]: {p}")));
        }
        out.push(p);
    }
    Ok(out)
}

/// Holm–Bonferroni step-down adjusted p-values, in input order.
/// `adj_(i) = max_{j <= i} min(1, (n - j + 1) * p_(j))` over the sorted order.
pub fn holm(p_values: &[f64]) -> Result<Vec<CorrectedP>> {
    let raw = as_p_values(p_values)?;
    let n = raw.len();
    let mut order: Vec<usize> = (0..n).collect();
    // stable sort by raw value: ties keep original index order
    order.sort_by(|&i, &j| raw[i].partial_cmp(&raw[j]).unwrap_or(std::cmp::Ordering::Equal));
    let mut adjusted = vec![0.0; n];
    let mut running = 0.0f64;
    for (rank, &i) in order.iter().enumerate() {
        let factor = (n - rank) as f64;
        let cand = (raw[i] * factor).min(1.0);
        running = running.max(cand);
        adjusted[i] = running;
    }
    Ok((0..n)
        .map(|i| CorrectedP {
            raw: raw[i],
            adjusted: adjusted[i],
            method: "holm",
            rejected_at_0_05: adjusted[i] <= 0.05,
        })
        .collect())
}

/// Bonferroni adjusted p-values: `min(1, n * p)`, in input order.
pub fn bonferroni(p_values: &[f64]) -> Result<Vec<CorrectedP>> {
    let raw = as_p_values(p_values)?;
    let n = raw.len() as f64;
    Ok(raw
        .iter()
        .map(|&p| {
            let adj = (p * n).min(1.0);
            CorrectedP {
                raw: p,
                adjusted: adj,
                method: "bonferroni",
                rejected_at_0_05: adj <= 0.05,
            }
        })
        .collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn holm_hand_calc() {
        let out = holm(&[0.01, 0.04, 0.03]).unwrap();
        assert!((out[0].adjusted - 0.03).abs() < 1e-12);
        assert!((out[1].adjusted - 0.06).abs() < 1e-12);
        assert!((out[2].adjusted - 0.06).abs() < 1e-12);
        assert!(out[0].rejected_at_0_05);
        assert!(!out[1].rejected_at_0_05);
        assert!(!out[2].rejected_at_0_05);
    }

    #[test]
    fn bonferroni_cap() {
        let out = bonferroni(&[0.6, 0.6]).unwrap();
        assert_eq!(out[0].adjusted, 1.0);
        assert!(!out[0].rejected_at_0_05);
    }

    #[test]
    fn boundary_and_empty() {
        assert!(holm(&[]).unwrap().is_empty());
        assert!(bonferroni(&[]).unwrap().is_empty());
        let single = holm(&[0.05]).unwrap();
        assert!((single[0].adjusted - 0.05).abs() < 1e-15);
        assert!(single[0].rejected_at_0_05);
    }

    #[test]
    fn rejects_out_of_range() {
        assert!(holm(&[1.2]).is_err());
        assert!(bonferroni(&[-0.01]).is_err());
        assert!(holm(&[f64::NAN]).is_err());
    }
}
