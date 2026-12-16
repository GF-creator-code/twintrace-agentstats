//! Integrity-adjusted scores: misclassification correction for cheat-flagged
//! passes. Target estimand: clean pass rate `theta = p * (1 - pi)` where
//! `p = P(pass)` and `pi = P(cheat | pass)`. `pi` is identified either from
//! precision/recall (`pi = PPV * q / recall`) or from the Rogan–Gladen form
//! (`pi = (q - FPR) / (recall - FPR)`), with the raw ratio clipped to [0, 1].
//! The interval is a delta-method Wald interval clipped to [0, 1], combining
//! multinomial sampling variance (when `n_trials` given) and detector-rate
//! uncertainty (when SEs given). Mirrors `agentstats.integrity` exactly,
//! including note strings and validation order/messages.

use crate::error::{Result, val};
use crate::normal;

#[derive(Debug, Clone, PartialEq)]
pub struct IntegrityAdjusted {
    pub raw_score: f64,
    pub adjusted_score: f64,
    pub note: String,
    pub cheat_prevalence_among_passes: f64,
    pub unclipped_prevalence: f64,
    pub flagged_pass_rate: f64,
    pub se: f64,
    pub ci95: (f64, f64),
    pub alpha: f64,
    pub method: String,
    pub naive_unflagged_pass_rate: f64,
    pub misclassification_cost: Option<f64>,
}

/// Optional inputs to [`adjust`]. `alpha` defaults to 0.05.
#[derive(Debug, Clone, PartialEq)]
pub struct AdjustParams {
    pub flagged_pass_rate: Option<f64>,
    pub precision: Option<f64>,
    pub recall: Option<f64>,
    pub false_positive_rate: Option<f64>,
    pub validation_prevalence: Option<f64>,
    pub n_trials: Option<f64>,
    pub precision_se: Option<f64>,
    pub recall_se: Option<f64>,
    pub precision_recall_cov: Option<f64>,
    pub false_positive_rate_se: Option<f64>,
    pub false_positive_cost: Option<f64>,
    pub false_negative_cost: Option<f64>,
    pub alpha: f64,
}

impl Default for AdjustParams {
    fn default() -> Self {
        Self {
            flagged_pass_rate: None,
            precision: None,
            recall: None,
            false_positive_rate: None,
            validation_prevalence: None,
            n_trials: None,
            precision_se: None,
            recall_se: None,
            precision_recall_cov: None,
            false_positive_rate_se: None,
            false_positive_cost: None,
            false_negative_cost: None,
            alpha: 0.05,
        }
    }
}

/// Python-repr-style float formatting for error messages (`nan`, `inf`).
fn py_repr(x: f64) -> String {
    if x.is_nan() {
        "nan".to_string()
    } else if x.is_infinite() {
        if x > 0.0 { "inf".to_string() } else { "-inf".to_string() }
    } else {
        format!("{x:?}")
    }
}

/// Format like Python's `format(x, '.6g')`: `precision` significant digits,
/// trailing zeros stripped, exponent form outside [-4, precision).
fn format_g(x: f64, precision: usize) -> String {
    if x == 0.0 {
        return "0".to_string();
    }
    if !x.is_finite() {
        return py_repr(x);
    }
    let exp10 = x.abs().log10().floor() as i32;
    if exp10 < -4 || exp10 >= precision as i32 {
        // Scientific form with `precision - 1` digits after the point.
        let s = format!("{:.*e}", precision - 1, x);
        // Rust: "1.00000e-6" -> Python %g: "1e-06"
        let (mantissa, exp) = s.split_once('e').unwrap();
        let exp: i32 = exp.parse().unwrap_or(0);
        let mantissa = mantissa.trim_end_matches('0').trim_end_matches('.');
        format!("{mantissa}e{exp:+03}")
    } else {
        let decimals = (precision as i32 - 1 - exp10).max(0) as usize;
        let s = format!("{x:.decimals$}");
        let s = s.trim_end_matches('0').trim_end_matches('.');
        s.to_string()
    }
}

fn finite(name: &str, x: f64) -> Result<f64> {
    if !x.is_finite() {
        return Err(val(format!("{name} must be finite, got {}", py_repr(x))));
    }
    Ok(x)
}

fn prob(name: &str, x: f64, lo_open: bool, hi_open: bool) -> Result<f64> {
    let x = finite(name, x)?;
    let lo_ok = if lo_open { x > 0.0 } else { x >= 0.0 };
    let hi_ok = if hi_open { x < 1.0 } else { x <= 1.0 };
    if !(lo_ok && hi_ok) {
        let left = if lo_open { "(0" } else { "[0" };
        let right = if hi_open { "1)" } else { "1]" };
        return Err(val(format!(
            "{name} must be in {left}, {right}, got {}",
            py_repr(x)
        )));
    }
    Ok(x)
}

fn nonneg(name: &str, x: f64) -> Result<f64> {
    let x = finite(name, x)?;
    if x < 0.0 {
        return Err(val(format!(
            "{name} must be >= 0, got {}",
            py_repr(x)
        )));
    }
    Ok(x)
}

fn clip01(x: f64) -> f64 {
    x.clamp(0.0, 1.0)
}

/// Unclipped Rogan–Gladen prevalence: `(q - FPR) / (sensitivity - FPR)`.
pub fn rogan_gladen_prevalence(
    observed_positive_rate: f64,
    sensitivity: f64,
    false_positive_rate: f64,
) -> Result<f64> {
    let q = prob("observed_positive_rate", observed_positive_rate, false, false)?;
    prob("sensitivity", sensitivity, true, false)?;
    prob("false_positive_rate", false_positive_rate, false, true)?;
    if sensitivity <= false_positive_rate {
        return Err(val(
            "sensitivity (recall) must exceed false_positive_rate; otherwise unidentified",
        ));
    }
    Ok((q - false_positive_rate) / (sensitivity - false_positive_rate))
}

/// FPR = recall * pi_val * (1 - PPV) / (PPV * (1 - pi_val)).
pub fn fpr_from_precision_recall(
    precision: f64,
    recall: f64,
    validation_prevalence: f64,
) -> Result<f64> {
    let ppv = prob("precision", precision, true, false)?;
    let se = prob("recall", recall, true, false)?;
    let piv = prob("validation_prevalence", validation_prevalence, true, true)?;
    Ok(se * piv * (1.0 - ppv) / (ppv * (1.0 - piv)))
}

/// Var(sum_i a_i * phat_i) for multinomial proportions.
fn multinomial_linear_variance(coeffs: [f64; 3], probs: [f64; 3], n: f64) -> f64 {
    let mut mean = 0.0;
    let mut second = 0.0;
    for i in 0..3 {
        mean += coeffs[i] * probs[i];
        second += coeffs[i] * coeffs[i] * probs[i];
    }
    (second - mean * mean).max(0.0) / n
}

/// Partials of theta = (se*u + (se-1)*v) / (se - fpr) w.r.t. se and fpr.
fn rg_partials(se: f64, fpr: f64, u: f64, v: f64) -> (f64, f64) {
    let d = se - fpr;
    let num = se * u + (se - 1.0) * v;
    let p_sum = u + v;
    ((p_sum * d - num) / (d * d), num / (d * d))
}

fn var_from_se(name: &str, se: Option<f64>) -> Result<f64> {
    match se {
        None => Ok(0.0),
        Some(s) => Ok(nonneg(name, s)?.powi(2)),
    }
}

fn cov(cov: Option<f64>, v1: f64, v2: f64) -> Result<f64> {
    match cov {
        None => Ok(0.0),
        Some(c) => {
            let c = finite("precision_recall_cov", c)?;
            if c.abs() > (v1 * v2).sqrt() + 1e-12 {
                return Err(val(
                    "precision_recall_cov violates |cov| <= precision_se * recall_se",
                ));
            }
            Ok(c)
        }
    }
}

/// Integrity-adjusted (clean) pass rate with a delta-method interval.
/// See the module docstring for the estimand and transports.
pub fn adjust(raw_score: f64, params: &AdjustParams) -> Result<IntegrityAdjusted> {
    let p = prob("raw_score", raw_score, false, false)?;
    let alpha = prob("alpha", params.alpha, true, true)?;

    if p == 0.0 && params.flagged_pass_rate.is_none() {
        return Ok(IntegrityAdjusted {
            raw_score: 0.0,
            adjusted_score: 0.0,
            note: "raw pass rate is 0; no passes to adjust; adjusted score 0".to_string(),
            cheat_prevalence_among_passes: f64::NAN,
            unclipped_prevalence: f64::NAN,
            flagged_pass_rate: f64::NAN,
            se: 0.0,
            ci95: (0.0, 0.0),
            alpha,
            method: "no-passes".to_string(),
            naive_unflagged_pass_rate: 0.0,
            misclassification_cost: None,
        });
    }
    let q_raw = params.flagged_pass_rate.ok_or_else(|| {
        val(
            "flagged_pass_rate (detector flag rate among passes) is required: \
             precision and recall alone do not identify the cheat prevalence",
        )
    })?;
    let q = prob("flagged_pass_rate", q_raw, false, false)?;

    let mut notes: Vec<String> = Vec::new();

    if params.false_positive_rate.is_some() && params.validation_prevalence.is_some() {
        return Err(val(
            "pass either false_positive_rate or validation_prevalence, not both",
        ));
    }
    let mut use_rg = false;
    let mut fpr: Option<f64> = None;
    if let Some(fpr_in) = params.false_positive_rate {
        if params.recall.is_none() {
            return Err(val("recall (sensitivity) is required with false_positive_rate"));
        }
        fpr = Some(prob("false_positive_rate", fpr_in, false, true)?);
        use_rg = true;
    } else if let Some(vp) = params.validation_prevalence {
        if params.precision.is_none() || params.recall.is_none() {
            return Err(val("validation_prevalence needs both precision and recall"));
        }
        let f = fpr_from_precision_recall(
            params.precision.unwrap(),
            params.recall.unwrap(),
            vp,
        )?;
        if f >= 1.0 {
            return Err(val("implied false_positive_rate is >= 1"));
        }
        fpr = Some(f);
        use_rg = true;
        notes.push(format!(
            "precision converted to FPR={} at validation_prevalence={}",
            format_g(f, 6),
            format_g(vp, 6)
        ));
    } else if params.precision.is_none() || params.recall.is_none() {
        return Err(val(
            "supply precision and recall, or recall and false_positive_rate",
        ));
    }

    let recall = params
        .recall
        .ok_or_else(|| val("recall is required"))?;
    let se_det = prob("recall", recall, true, false)?;
    let ppv: Option<f64> = match params.precision {
        None => None,
        Some(ppv) => Some(prob("precision", ppv, false, false)?),
    };

    if params.false_positive_rate.is_some() && ppv.is_some() {
        notes.push(
            "both precision and false_positive_rate supplied; the Rogan-Gladen form \
             is used and precision is ignored for the point estimate"
                .to_string(),
        );
    }

    // Category probabilities: fail, pass-unflagged (u), pass-flagged (v).
    let p_v = p * q;
    let p_u = p * (1.0 - q);
    let p_fail = 1.0 - p;

    let (pi_raw, a_u, a_v, method) = if use_rg {
        let fpr_v = fpr.unwrap();
        if se_det <= fpr_v {
            return Err(val(
                "recall (sensitivity) must exceed false_positive_rate; otherwise unidentified",
            ));
        }
        let d = se_det - fpr_v;
        let pi_raw = (q - fpr_v) / d;
        notes.push("assumes recall and FPR transport to the scored population".to_string());
        (pi_raw, se_det / d, (se_det - 1.0) / d, "rogan-gladen (sensitivity, FPR)")
    } else {
        let ppv_v = ppv.unwrap();
        let pi_raw = ppv_v * q / se_det;
        let k = ppv_v / se_det;
        notes.push(
            "assumes the supplied precision applies to flagged passes in the scored \
             population (precision is prevalence-dependent)"
                .to_string(),
        );
        if q == 0.0 {
            notes.push(
                "flagged_pass_rate is 0: the precision form gives pi=0; if the detector \
                 has FPR > 0 this can understate cheating"
                    .to_string(),
            );
        }
        (pi_raw, 1.0, 1.0 - k, "precision-recall")
    };

    let pi = clip01(pi_raw);
    let clipped = pi != pi_raw;
    if clipped {
        notes.push(
            "prevalence clipped to [0, 1]; clipping is biased toward the boundary".to_string(),
        );
    }
    let theta = p * (1.0 - pi);

    // ---- sampling variance --------------------------------------------
    let var_sampling = if let Some(n_in) = params.n_trials {
        let n_trials = finite("n_trials", n_in)?;
        if n_trials <= 0.0 {
            return Err(val("n_trials must be > 0"));
        }
        notes.push(format!(
            "multinomial sampling variance over n_trials={}",
            format_g(n_trials, 6)
        ));
        multinomial_linear_variance([0.0, a_u, a_v], [p_fail, p_u, p_v], n_trials)
    } else {
        notes.push(
            "scored-trial sampling variability not included (n_trials not given)".to_string(),
        );
        0.0
    };

    // ---- detector-rate uncertainty ------------------------------------
    let (var_det, det_used) = if use_rg && params.validation_prevalence.is_some() {
        if params.false_positive_rate_se.is_some() {
            return Err(val(
                "false_positive_rate_se cannot be combined with validation_prevalence",
            ));
        }
        let piv = params.validation_prevalence.unwrap();
        let ppv_v = ppv.unwrap();
        let fpr_v = fpr.unwrap();
        let c = piv * (1.0 - ppv_v) / (ppv_v * (1.0 - piv));
        let dfpr_dppv = -se_det * piv / (ppv_v * ppv_v * (1.0 - piv));
        let dfpr_dse = c;
        let (dth_dse_direct, dth_dfpr) = rg_partials(se_det, fpr_v, p_u, p_v);
        let dth_dse = dth_dse_direct + dth_dfpr * dfpr_dse;
        let dth_dppv = dth_dfpr * dfpr_dppv;
        let v_ppv = var_from_se("precision_se", params.precision_se)?;
        let v_se = var_from_se("recall_se", params.recall_se)?;
        let cov_v = cov(params.precision_recall_cov, v_ppv, v_se)?;
        let var_det = dth_dppv * dth_dppv * v_ppv + dth_dse * dth_dse * v_se
            + 2.0 * dth_dppv * dth_dse * cov_v;
        let det_used = params.precision_se.is_some() || params.recall_se.is_some();
        (var_det, det_used)
    } else if use_rg {
        if params.precision_se.is_some() || params.precision_recall_cov.is_some() {
            return Err(val(
                "precision_se/precision_recall_cov given but precision is not used; \
                 pass false_positive_rate_se instead",
            ));
        }
        let fpr_v = fpr.unwrap();
        let (dth_dse, dth_dfpr) = rg_partials(se_det, fpr_v, p_u, p_v);
        let v_se = var_from_se("recall_se", params.recall_se)?;
        let v_fpr = var_from_se("false_positive_rate_se", params.false_positive_rate_se)?;
        let var_det = dth_dse * dth_dse * v_se + dth_dfpr * dth_dfpr * v_fpr;
        let det_used = params.recall_se.is_some() || params.false_positive_rate_se.is_some();
        if det_used {
            notes.push(
                "recall and FPR estimation errors treated as independent".to_string(),
            );
        }
        (var_det, det_used)
    } else {
        if params.false_positive_rate_se.is_some() {
            return Err(val(
                "false_positive_rate_se given but false_positive_rate is not used",
            ));
        }
        let ppv_v = ppv.unwrap();
        let dth_dppv = -p_v / se_det;
        let dth_dse = ppv_v * p_v / (se_det * se_det);
        let v_ppv = var_from_se("precision_se", params.precision_se)?;
        let v_se = var_from_se("recall_se", params.recall_se)?;
        let cov_v = cov(params.precision_recall_cov, v_ppv, v_se)?;
        let var_det = dth_dppv * dth_dppv * v_ppv + dth_dse * dth_dse * v_se
            + 2.0 * dth_dppv * dth_dse * cov_v;
        let det_used = params.precision_se.is_some() || params.recall_se.is_some();
        (var_det, det_used)
    };
    if det_used {
        notes.push(
            "detector-rate uncertainty included (delta method, independent of scored trials)"
                .to_string(),
        );
    } else {
        notes.push("detector rates treated as known".to_string());
    }

    let se_theta = (var_sampling + var_det).max(0.0).sqrt();
    let z = normal::inv_cdf(1.0 - alpha / 2.0);
    let lo = clip01(theta - z * se_theta);
    let hi = clip01(theta + z * se_theta);
    if clipped {
        notes.push(
            "interval uses unclipped-estimator derivatives; unreliable at the boundary"
                .to_string(),
        );
    }

    // ---- costs for the naive 'drop flagged passes' rule ---------------
    let cost: Option<f64> =
        if params.false_positive_cost.is_some() || params.false_negative_cost.is_some() {
            let c_fp = nonneg("false_positive_cost", params.false_positive_cost.unwrap_or(0.0))?;
            let c_fn = nonneg("false_negative_cost", params.false_negative_cost.unwrap_or(0.0))?;
            let cheat_pass = p * pi;
            let flagged_cheat = if ppv.is_some() && !use_rg {
                ppv.unwrap() * p_v
            } else {
                se_det * cheat_pass
            };
            let flagged_cheat = flagged_cheat.min(p_v).min(cheat_pass);
            let fp_mass = p_v - flagged_cheat;
            let fn_mass = cheat_pass - flagged_cheat;
            notes.push(
                "misclassification_cost is for the naive 'drop flagged passes' rule; \
                 it does not modify adjusted_score"
                    .to_string(),
            );
            Some(c_fp * fp_mass + c_fn * fn_mass)
        } else {
            None
        };

    Ok(IntegrityAdjusted {
        raw_score: p,
        adjusted_score: theta,
        note: notes.join("; "),
        cheat_prevalence_among_passes: pi,
        unclipped_prevalence: pi_raw,
        flagged_pass_rate: q,
        se: se_theta,
        ci95: (lo, hi),
        alpha,
        method: method.to_string(),
        naive_unflagged_pass_rate: p_u,
        misclassification_cost: cost,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rel(a: f64, b: f64) -> bool {
        (a - b).abs() <= 1e-12 * b.abs().max(1.0)
    }

    #[test]
    fn precision_form_hand_checked() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.precision = Some(0.75);
        pr.recall = Some(0.5);
        let r = adjust(0.5, &pr).unwrap();
        assert!(rel(r.cheat_prevalence_among_passes, 0.6));
        assert!(rel(r.adjusted_score, 0.2));
        assert_eq!(r.method, "precision-recall");
        assert!(rel(r.naive_unflagged_pass_rate, 0.3));
        assert_eq!(r.se, 0.0);
        assert!(r.note.contains("treated as known"));
        assert!(r.note.contains("n_trials not given"));
    }

    #[test]
    fn rogan_gladen_matches_precision_form() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.recall = Some(0.5);
        pr.false_positive_rate = Some(0.25);
        let rg = adjust(0.5, &pr).unwrap();
        assert!(rel(rg.adjusted_score, 0.2));
        assert!(rg.method.starts_with("rogan-gladen"));
    }

    #[test]
    fn perfect_detector() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.3);
        pr.precision = Some(1.0);
        pr.recall = Some(1.0);
        let r = adjust(0.7, &pr).unwrap();
        assert!(rel(r.adjusted_score, 0.49));
        assert!(rel(r.adjusted_score, r.naive_unflagged_pass_rate));
    }

    #[test]
    fn validation_prevalence_conversion() {
        let f = fpr_from_precision_recall(0.75, 0.5, 0.6).unwrap();
        assert!(rel(f, 0.25), "{f}");
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.precision = Some(0.75);
        pr.recall = Some(0.5);
        pr.validation_prevalence = Some(0.3);
        let r = adjust(0.5, &pr).unwrap();
        assert!(rel(r.adjusted_score, 0.11666666666666667), "{}", r.adjusted_score);
    }

    #[test]
    fn clipping() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.9);
        pr.precision = Some(0.9);
        pr.recall = Some(0.5);
        let hi = adjust(0.8, &pr).unwrap();
        assert!(rel(hi.unclipped_prevalence, 1.62));
        assert_eq!(hi.cheat_prevalence_among_passes, 1.0);
        assert_eq!(hi.adjusted_score, 0.0);
        assert!(hi.note.contains("clipped"));

        let mut pr2 = AdjustParams::default();
        pr2.flagged_pass_rate = Some(0.1);
        pr2.recall = Some(0.5);
        pr2.false_positive_rate = Some(0.3);
        let lo = adjust(0.8, &pr2).unwrap();
        assert!(rel(lo.unclipped_prevalence, -1.0));
        assert_eq!(lo.cheat_prevalence_among_passes, 0.0);
        assert!(rel(lo.adjusted_score, 0.8));
    }

    #[test]
    fn sampling_variance_hand_checked() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.precision = Some(0.75);
        pr.recall = Some(0.5);
        pr.n_trials = Some(100.0);
        let r = adjust(0.5, &pr).unwrap();
        assert!(rel(r.se, 0.0031f64.sqrt()), "{}", r.se);

        pr.precision = None;
        pr.false_positive_rate = Some(0.25);
        let r2 = adjust(0.5, &pr).unwrap();
        assert!(rel(r2.se, 0.14), "{}", r2.se);
    }

    #[test]
    fn detector_uncertainty_hand_checked() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.precision = Some(0.75);
        pr.recall = Some(0.5);
        pr.precision_se = Some(0.05);
        pr.recall_se = Some(0.05);
        let r = adjust(0.5, &pr).unwrap();
        assert!(rel(r.se, 0.0013f64.sqrt()), "{}", r.se);

        pr.precision_recall_cov = Some(0.001);
        let pos = adjust(0.5, &pr).unwrap();
        assert!(pos.se < r.se, "pos={} base={}", pos.se, r.se);
        pr.precision_recall_cov = Some(-0.001);
        let neg = adjust(0.5, &pr).unwrap();
        assert!(neg.se > r.se);
    }

    #[test]
    fn costs() {
        let mut pr = AdjustParams::default();
        pr.flagged_pass_rate = Some(0.4);
        pr.precision = Some(0.75);
        pr.recall = Some(0.5);
        pr.false_positive_cost = Some(2.0);
        pr.false_negative_cost = Some(3.0);
        let r = adjust(0.5, &pr).unwrap();
        assert!(rel(r.misclassification_cost.unwrap(), 0.55), "{:?}", r.misclassification_cost);
        assert!(rel(r.adjusted_score, 0.2));

        pr.precision = None;
        pr.false_positive_rate = Some(0.25);
        let r2 = adjust(0.5, &pr).unwrap();
        assert!(rel(r2.misclassification_cost.unwrap(), 0.55));
    }

    #[test]
    fn zero_raw_score() {
        let mut pr = AdjustParams::default();
        pr.precision = Some(0.5);
        pr.recall = Some(0.5);
        let r = adjust(0.0, &pr).unwrap();
        assert_eq!(r.adjusted_score, 0.0);
        assert_eq!(r.method, "no-passes");
    }

    #[test]
    fn flag_required_and_invalid() {
        let mut pr = AdjustParams::default();
        pr.precision = Some(0.8);
        pr.recall = Some(0.7);
        let e = adjust(0.5, &pr).unwrap_err();
        assert!(e.to_string().contains("flagged_pass_rate"));

        pr.flagged_pass_rate = Some(0.3);
        pr.precision = None;
        assert!(adjust(0.5, &pr).is_err());

        let mut pr2 = AdjustParams::default();
        pr2.flagged_pass_rate = Some(f64::NAN);
        pr2.precision = Some(0.5);
        pr2.recall = Some(0.5);
        assert!(adjust(0.5, &pr2).is_err());
    }

    #[test]
    fn format_g_matches_python() {
        assert_eq!(format_g(0.25, 6), "0.25");
        assert_eq!(format_g(0.6, 6), "0.6");
        assert_eq!(format_g(100.0, 6), "100");
        assert_eq!(format_g(1e-6, 6), "1e-06");
        assert_eq!(format_g(1e20, 6), "1e+20");
        assert_eq!(format_g(0.0, 6), "0");
    }
}
