//! pyo3 bindings. Module name `agentstats_rs`; built with the `extension`
//! feature via maturin. Result objects are plain dicts whose keys match the
//! Python dataclass fields exactly.

#![cfg(feature = "extension")]

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::error::StatsError;
use crate::integrity::{self, AdjustParams};
use crate::multiple;
use crate::paired;
use crate::power;

#[pyfunction]
#[pyo3(signature = (a, b, *, method="bootstrap".to_string(), n_boot=20000, seed=0, clusters=None))]
#[allow(clippy::too_many_arguments)]
fn paired_diff(
    py: Python<'_>,
    a: Vec<f64>,
    b: Vec<f64>,
    method: String,
    n_boot: usize,
    seed: u64,
    clusters: Option<Vec<String>>,
) -> PyResult<Bound<'_, PyDict>> {
    if method != "bootstrap" {
        return Err(StatsError::Value(format!(
            "unsupported method {method:?}; the implemented interval is 'bootstrap' \
             (percentile bootstrap, not BCa)"
        ))
        .into());
    }
    let result = match &clusters {
        Some(cl) => paired::paired_diff(&a, &b, n_boot, seed, Some(cl.as_slice())),
        None => paired::paired_diff_str(&a, &b, n_boot, seed),
    }?;
    let dict = PyDict::new(py);
    dict.set_item("estimate", result.estimate)?;
    dict.set_item("ci95", result.ci95)?;
    dict.set_item("n_clusters", result.n_clusters)?;
    dict.set_item("n_obs", result.n_obs)?;
    dict.set_item("n_boot", result.n_boot)?;
    dict.set_item("method", result.method)?;
    Ok(dict)
}

#[pyfunction]
fn percentile_interval(
    py: Python<'_>,
    samples: Vec<f64>,
    alpha: f64,
) -> PyResult<(f64, f64)> {
    let _ = py;
    crate::resample::percentile_interval(&samples, alpha).map_err(Into::into)
}

/// Narrow binding used by the Python package's fast path: the caller has
/// already validated inputs and computed the per-cluster means; this only
/// runs the parallel bootstrap and the percentile interval. Semantics match
/// `agentstats.paired.paired_diff` exactly (estimate stays on the Python
/// side, so it is bit-for-bit identical).
#[pyfunction]
fn bootstrap_percentile_interval(means: Vec<f64>, n_boot: usize, seed: u64) -> PyResult<(f64, f64)> {
    if means.is_empty() {
        return Err(StatsError::Value("empty input".to_string()).into());
    }
    if n_boot < 1 {
        return Err(StatsError::Value("n_boot must be an integer >= 1".to_string()).into());
    }
    let reps = crate::resample::bootstrap_means(&means, n_boot, seed);
    crate::resample::percentile_interval(&reps, 0.05).map_err(Into::into)
}

fn corrected_p_dicts<'py>(py: Python<'py>, out: &[multiple::CorrectedP]) -> PyResult<Vec<Bound<'py, PyDict>>> {
    let mut dicts = Vec::with_capacity(out.len());
    for item in out {
        let d = PyDict::new(py);
        d.set_item("raw", item.raw)?;
        d.set_item("adjusted", item.adjusted)?;
        d.set_item("method", item.method)?;
        d.set_item("rejected_at_0_05", item.rejected_at_0_05)?;
        dicts.push(d);
    }
    Ok(dicts)
}

#[pyfunction]
fn holm(py: Python<'_>, p_values: Vec<f64>) -> PyResult<Vec<Bound<'_, PyDict>>> {
    let out = multiple::holm(&p_values)?;
    corrected_p_dicts(py, &out)
}

#[pyfunction]
fn bonferroni(py: Python<'_>, p_values: Vec<f64>) -> PyResult<Vec<Bound<'_, PyDict>>> {
    let out = multiple::bonferroni(&p_values)?;
    corrected_p_dicts(py, &out)
}

#[pyfunction]
#[pyo3(signature = (sd_task, sd_run, n_tasks, k_runs))]
fn paired_difference_se(
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    k_runs: f64,
) -> PyResult<f64> {
    power::paired_difference_se(sd_task, sd_run, n_tasks, k_runs).map_err(Into::into)
}

#[pyfunction]
#[pyo3(signature = (p_a_only, p_b_only))]
fn paired_binary_difference_sd(p_a_only: f64, p_b_only: f64) -> PyResult<f64> {
    power::paired_binary_difference_sd(p_a_only, p_b_only).map_err(Into::into)
}

#[pyfunction]
#[pyo3(signature = (*, sd_task, sd_run, n_tasks, k_runs, alpha=0.05, power=0.8))]
fn mde_fn(
    py: Python<'_>,
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    k_runs: f64,
    alpha: f64,
    power: f64,
) -> PyResult<Bound<'_, PyDict>> {
    let r = crate::power::mde(sd_task, sd_run, n_tasks, k_runs, alpha, power)?;
    let d = PyDict::new(py);
    d.set_item("mde", r.mde)?;
    d.set_item("alpha", r.alpha)?;
    d.set_item("power", r.power)?;
    d.set_item("n_tasks", r.n_tasks)?;
    d.set_item("k_runs", r.k_runs)?;
    d.set_item("note", r.note)?;
    d.set_item("se", r.se)?;
    Ok(d)
}

#[pyfunction]
#[pyo3(signature = (*, effect, sd_task, sd_run, n_tasks, k_runs, alpha=0.05))]
fn power_fn(
    py: Python<'_>,
    effect: f64,
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    k_runs: f64,
    alpha: f64,
) -> PyResult<Bound<'_, PyDict>> {
    let r = crate::power::power(effect, sd_task, sd_run, n_tasks, k_runs, alpha)?;
    let d = PyDict::new(py);
    d.set_item("power", r.power)?;
    d.set_item("effect", r.effect)?;
    d.set_item("se", r.se)?;
    d.set_item("alpha", r.alpha)?;
    d.set_item("n_tasks", r.n_tasks)?;
    d.set_item("k_runs", r.k_runs)?;
    d.set_item("note", r.note)?;
    Ok(d)
}

#[pyfunction]
#[pyo3(signature = (*, target_mde, sd_task, sd_run, k_runs, alpha=0.05, power=0.8))]
fn tasks_needed_fn(
    py: Python<'_>,
    target_mde: f64,
    sd_task: f64,
    sd_run: f64,
    k_runs: f64,
    alpha: f64,
    power: f64,
) -> PyResult<Bound<'_, PyDict>> {
    let r = crate::power::tasks_needed(target_mde, sd_task, sd_run, k_runs, alpha, power)?;
    let d = PyDict::new(py);
    d.set_item("n_tasks", r.n_tasks)?;
    d.set_item("k_runs", r.k_runs)?;
    d.set_item("target_mde", r.target_mde)?;
    d.set_item("alpha", r.alpha)?;
    d.set_item("power", r.power)?;
    d.set_item("feasible", r.feasible)?;
    d.set_item("note", r.note)?;
    Ok(d)
}

#[pyfunction]
#[pyo3(signature = (*, target_mde, sd_task, sd_run, n_tasks, alpha=0.05, power=0.8))]
fn runs_needed_fn(
    py: Python<'_>,
    target_mde: f64,
    sd_task: f64,
    sd_run: f64,
    n_tasks: f64,
    alpha: f64,
    power: f64,
) -> PyResult<Bound<'_, PyDict>> {
    let r = crate::power::runs_needed(target_mde, sd_task, sd_run, n_tasks, alpha, power)?;
    let d = PyDict::new(py);
    d.set_item("n_tasks", r.n_tasks)?;
    d.set_item("k_runs", r.k_runs)?;
    d.set_item("target_mde", r.target_mde)?;
    d.set_item("alpha", r.alpha)?;
    d.set_item("power", r.power)?;
    d.set_item("feasible", r.feasible)?;
    d.set_item("note", r.note)?;
    Ok(d)
}

#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn rogan_gladen_prevalence(
    observed_positive_rate: f64,
    sensitivity: f64,
    false_positive_rate: f64,
) -> PyResult<f64> {
    integrity::rogan_gladen_prevalence(observed_positive_rate, sensitivity, false_positive_rate)
        .map_err(Into::into)
}

#[pyfunction]
fn fpr_from_precision_recall(
    precision: f64,
    recall: f64,
    validation_prevalence: f64,
) -> PyResult<f64> {
    integrity::fpr_from_precision_recall(precision, recall, validation_prevalence)
        .map_err(Into::into)
}

#[pyfunction]
#[pyo3(signature = (raw_score, *,
    flagged_pass_rate=None, precision=None, recall=None, false_positive_rate=None,
    validation_prevalence=None, n_trials=None, precision_se=None, recall_se=None,
    precision_recall_cov=None, false_positive_rate_se=None,
    false_positive_cost=None, false_negative_cost=None, alpha=0.05))]
#[allow(clippy::too_many_arguments)]
fn adjust_fn(
    py: Python<'_>,
    raw_score: f64,
    flagged_pass_rate: Option<f64>,
    precision: Option<f64>,
    recall: Option<f64>,
    false_positive_rate: Option<f64>,
    validation_prevalence: Option<f64>,
    n_trials: Option<f64>,
    precision_se: Option<f64>,
    recall_se: Option<f64>,
    precision_recall_cov: Option<f64>,
    false_positive_rate_se: Option<f64>,
    false_positive_cost: Option<f64>,
    false_negative_cost: Option<f64>,
    alpha: f64,
) -> PyResult<Bound<'_, PyDict>> {
    let params = AdjustParams {
        flagged_pass_rate,
        precision,
        recall,
        false_positive_rate,
        validation_prevalence,
        n_trials,
        precision_se,
        recall_se,
        precision_recall_cov,
        false_positive_rate_se,
        false_positive_cost,
        false_negative_cost,
        alpha,
    };
    let r = integrity::adjust(raw_score, &params)?;
    let d = PyDict::new(py);
    d.set_item("raw_score", r.raw_score)?;
    d.set_item("adjusted_score", r.adjusted_score)?;
    d.set_item("note", r.note)?;
    d.set_item("cheat_prevalence_among_passes", r.cheat_prevalence_among_passes)?;
    d.set_item("unclipped_prevalence", r.unclipped_prevalence)?;
    d.set_item("flagged_pass_rate", r.flagged_pass_rate)?;
    d.set_item("se", r.se)?;
    d.set_item("ci95", r.ci95)?;
    d.set_item("alpha", r.alpha)?;
    d.set_item("method", r.method)?;
    d.set_item("naive_unflagged_pass_rate", r.naive_unflagged_pass_rate)?;
    match r.misclassification_cost {
        Some(c) => d.set_item("misclassification_cost", c)?,
        None => d.set_item("misclassification_cost", py.None())?,
    }
    Ok(d)
}

#[pymodule(name = "_native")]
fn agentstats_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(paired_diff, m)?)?;
    m.add_function(wrap_pyfunction!(percentile_interval, m)?)?;
    m.add_function(wrap_pyfunction!(bootstrap_percentile_interval, m)?)?;
    m.add_function(wrap_pyfunction!(holm, m)?)?;
    m.add_function(wrap_pyfunction!(bonferroni, m)?)?;
    m.add_function(wrap_pyfunction!(paired_difference_se, m)?)?;
    m.add_function(wrap_pyfunction!(paired_binary_difference_sd, m)?)?;
    m.add_function(wrap_pyfunction!(mde_fn, m)?)?;
    m.add_function(wrap_pyfunction!(power_fn, m)?)?;
    m.add_function(wrap_pyfunction!(tasks_needed_fn, m)?)?;
    m.add_function(wrap_pyfunction!(runs_needed_fn, m)?)?;
    m.add_function(wrap_pyfunction!(rogan_gladen_prevalence, m)?)?;
    m.add_function(wrap_pyfunction!(fpr_from_precision_recall, m)?)?;
    m.add_function(wrap_pyfunction!(adjust_fn, m)?)?;
    Ok(())
}
