//! Power and minimum detectable effect (MDE) for paired, task-clustered
//! comparisons. Two-sided Wald (normal/z) approximation; variance
//! components treated as known. SDs are SDs **of the paired difference**
//! (no sqrt(2) factor). Mirrors `agentstats.power` exactly:
//!
//!   SE  = sqrt(sd_task^2 / n_tasks + sd_run^2 / (n_tasks * k_runs))
//!   MDE = (z_{1-alpha/2} + z_power) * SE          (conventional closed form)
//!   power(effect) = Phi(lambda - z) + Phi(-lambda - z), lambda = |effect|/SE

use crate::error::{Result, val};
use crate::normal;

pub const NOTE: &str = "two-sided normal (z) approximation; sd_task/sd_run are SDs of the paired difference; variance components treated as known";

fn check_nonneg(name: &str, x: f64) -> Result<f64> {
    if !x.is_finite() || x < 0.0 {
        return Err(val(format!("{name} must be a finite number >= 0, got {x}")));
    }
    Ok(x)
}

fn check_positive(name: &str, x: f64) -> Result<f64> {
    if !x.is_finite() || x <= 0.0 {
        return Err(val(format!(
            "{name} must be a finite number > 0, got {x}"
        )));
    }
    Ok(x)
}

fn check_open_unit(name: &str, x: f64) -> Result<f64> {
    if !x.is_finite() || !(x > 0.0 && x < 1.0) {
        return Err(val(format!(
            "{name} must be strictly between 0 and 1, got {x}"
        )));
    }
    Ok(x)
}

fn z_multiplier(alpha: f64, power: f64) -> Result<f64> {
    let alpha = check_open_unit("alpha", alpha)?;
    let power = check_open_unit("power", power)?;
    Ok(normal::inv_cdf(1.0 - alpha / 2.0) + normal::inv_cdf(power))
}

#[derive(Debug, Clone, PartialEq)]
pub struct MdeResult {
    pub mde: f64,
    pub alpha: f64,
    pub power: f64,
    pub n_tasks: f64,
    pub k_runs: f64,
    pub note: String,
    pub se: f64,
}

#[derive(Debug, Clone, PartialEq)]
pub struct PowerResult {
    pub power: f64,
    pub effect: f64,
    pub se: f64,
    pub alpha: f64,
    pub n_tasks: f64,
    pub k_runs: f64,
    pub note: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct DesignSizeResult {
    pub n_tasks: f64,
    pub k_runs: f64,
    pub target_mde: f64,
    pub alpha: f64,
    pub power: f64,
    pub feasible: bool,
    pub note: String,
}

/// SE = sqrt(sd_task^2 / n_tasks + sd_run^2 / (n_tasks * k_runs)).
pub fn paired_difference_se(sd_task: f64, sd_run: f64, n_tasks: f64, k_runs: f64) -> Result<f64> {
    let sd_task = check_nonneg("sd_task", sd_task)?;
    let sd_run = check_nonneg("sd_run", sd_run)?;
    let n_tasks = check_positive("n_tasks", n_tasks)?;
    let k_runs = check_positive("k_runs", k_runs)?;
    Ok((sd_task * sd_task / n_tasks + sd_run * sd_run / (n_tasks * k_runs)).sqrt())
}

/// SD of one paired difference of binary outcomes: sqrt((p10+p01) - (p10-p01)^2).
pub fn paired_binary_difference_sd(p_a_only: f64, p_b_only: f64) -> Result<f64> {
    let p_a_only = check_nonneg("p_a_only", p_a_only)?;
    let p_b_only = check_nonneg("p_b_only", p_b_only)?;
    if p_a_only > 1.0 || p_b_only > 1.0 || p_a_only + p_b_only > 1.0 + 1e-12 {
        return Err(val(
            "p_a_only and p_b_only must be probabilities summing to <= 1",
        ));
    }
    let var = (p_a_only + p_b_only) - (p_a_only - p_b_only).powi(2);
    Ok(var.max(0.0).sqrt())
}

pub fn mde(
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    k_runs: f64,
    alpha: f64,
    power: f64,
) -> Result<MdeResult> {
    let mult = z_multiplier(alpha, power)?;
    let se = paired_difference_se(sd_task, sd_run, n_tasks, k_runs)?;
    Ok(MdeResult {
        mde: mult * se,
        alpha,
        power,
        n_tasks,
        k_runs,
        note: format!("{NOTE}; conventional MDE (opposite-tail rejection ignored)"),
        se,
    })
}

pub fn power(
    effect: f64,
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    k_runs: f64,
    alpha: f64,
) -> Result<PowerResult> {
    let alpha = check_open_unit("alpha", alpha)?;
    if !effect.is_finite() {
        return Err(val(format!("effect must be finite, got {effect}")));
    }
    let se = paired_difference_se(sd_task, sd_run, n_tasks, k_runs)?;
    let z = normal::inv_cdf(1.0 - alpha / 2.0);
    let p = if se == 0.0 {
        if effect != 0.0 { 1.0 } else { alpha }
    } else {
        let lam = effect.abs() / se;
        normal::cdf(lam - z) + normal::cdf(-lam - z)
    };
    Ok(PowerResult {
        power: p.clamp(0.0, 1.0),
        effect,
        se,
        alpha,
        n_tasks,
        k_runs,
        note: format!("{NOTE}; exact two-sided normal power (both tails)"),
    })
}

/// n_tasks = (sd_task^2 + sd_run^2 / k_runs) / (target_mde / mult)^2.
pub fn tasks_needed(
    target_mde: f64,
    sd_task: f64,
    sd_run: f64,
    k_runs: f64,
    alpha: f64,
    power: f64,
) -> Result<DesignSizeResult> {
    let mult = z_multiplier(alpha, power)?;
    let target_mde = check_positive("target_mde", target_mde)?;
    let sd_task = check_nonneg("sd_task", sd_task)?;
    let sd_run = check_nonneg("sd_run", sd_run)?;
    let k_runs = check_positive("k_runs", k_runs)?;
    let se_allowed_sq = (target_mde / mult).powi(2);
    let n = (sd_task * sd_task + sd_run * sd_run / k_runs) / se_allowed_sq;
    Ok(DesignSizeResult {
        n_tasks: n,
        k_runs,
        target_mde,
        alpha,
        power,
        feasible: true,
        note: format!("{NOTE}; real-valued task count, round up"),
    })
}

/// k_runs = (sd_run^2 / n_tasks) / ((target_mde/mult)^2 - sd_task^2/n_tasks).
/// Infeasible (returns inf) when the between-task term alone exceeds the
/// allowed SE^2 budget.
pub fn runs_needed(
    target_mde: f64,
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    alpha: f64,
    power: f64,
) -> Result<DesignSizeResult> {
    let mult = z_multiplier(alpha, power)?;
    let target_mde = check_positive("target_mde", target_mde)?;
    let sd_task = check_nonneg("sd_task", sd_task)?;
    let sd_run = check_nonneg("sd_run", sd_run)?;
    let n_tasks = check_positive("n_tasks", n_tasks)?;
    let budget = (target_mde / mult).powi(2) - sd_task * sd_task / n_tasks;
    let (k, feasible) = if sd_run == 0.0 {
        let feasible = budget >= 0.0;
        (if feasible { 1.0 } else { f64::INFINITY }, feasible)
    } else if budget <= 0.0 {
        (f64::INFINITY, false)
    } else {
        ((sd_run * sd_run / n_tasks) / budget, true)
    };
    Ok(DesignSizeResult {
        n_tasks,
        k_runs: k,
        target_mde,
        alpha,
        power,
        feasible,
        note: format!("{NOTE}; real-valued runs per task, round up"),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(a: f64, b: f64, rel: f64) -> bool {
        (a - b).abs() <= rel * b.abs().max(1.0)
    }

    #[test]
    fn se_hand_checked() {
        let se = paired_difference_se(0.2, 0.3, 50.0, 4.0).unwrap();
        assert!(close(se, 0.03535533905932738, 1e-12), "{se}");
    }

    #[test]
    fn mde_hand_checked() {
        let r = mde(0.2, 0.3, 50.0, 4.0, 0.05, 0.8).unwrap();
        assert!(close(r.mde, 0.09905099528998364, 1e-12), "{}", r.mde);
        assert!(close(r.se, 0.00125f64.sqrt(), 1e-12));
        assert_eq!((r.alpha, r.power, r.n_tasks, r.k_runs), (0.05, 0.8, 50.0, 4.0));
    }

    #[test]
    fn power_at_zero_equals_alpha() {
        for alpha in [0.05, 0.01, 0.1] {
            let p = power(0.0, 0.2, 0.3, 50.0, 4.0, alpha).unwrap();
            assert!((p.power - alpha).abs() < 1e-12, "{alpha} -> {}", p.power);
        }
    }

    #[test]
    fn power_at_mde_is_target_plus_tiny_tail() {
        let m = mde(0.2, 0.3, 50.0, 4.0, 0.05, 0.8).unwrap();
        let p = power(m.mde, 0.2, 0.3, 50.0, 4.0, 0.05).unwrap();
        assert!((p.power - 0.8000009605622266).abs() < 1e-9, "{}", p.power);
    }

    #[test]
    fn tasks_needed_roundtrip() {
        let r = tasks_needed(0.05, 0.2, 0.3, 4.0, 0.05, 0.8).unwrap();
        assert!(r.feasible);
        assert!(close(r.n_tasks, 196.22199335872713, 1e-12), "{}", r.n_tasks);
        let back = mde(0.2, 0.3, r.n_tasks, 4.0, 0.05, 0.8).unwrap();
        assert!(close(back.mde, 0.05, 1e-12), "{}", back.mde);
    }

    #[test]
    fn runs_needed_infeasible() {
        let r = runs_needed(0.05, 0.2, 0.3, 10.0, 0.05, 0.8).unwrap();
        assert!(!r.feasible);
        assert!(r.k_runs.is_infinite());
    }

    #[test]
    fn rejects_invalid() {
        assert!(mde(-0.1, 0.1, 10.0, 1.0, 0.05, 0.8).is_err());
        assert!(mde(0.1, 0.1, 0.0, 1.0, 0.05, 0.8).is_err());
        assert!(mde(0.1, 0.1, 10.0, 1.0, 0.0, 0.8).is_err());
        assert!(mde(0.1, 0.1, 10.0, 1.0, 0.05, 1.0).is_err());
    }
}
