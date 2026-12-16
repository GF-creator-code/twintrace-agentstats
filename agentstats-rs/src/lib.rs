//! agentstats-rs: ATIF-native statistics for coding-agent / harness
//! evaluations — a Rust port of the Python `agentstats` package in
//! twintrace-agentstats.
//!
//! Paired intervals are percentile bootstrap (parallel over replicates via
//! rayon). Holm and Bonferroni are exact p-value adjustments. Power and MDE
//! are the documented normal approximation for a paired two-level model.
//! `adjust` needs a flagged pass rate plus precision and recall, or recall
//! and a false-positive rate. These functions do not ship measured
//! leaderboard results.

pub mod error;
pub mod integrity;
pub mod multiple;
pub mod normal;
pub mod paired;
pub mod power;
pub mod resample;

pub use error::{Result, StatsError};

#[cfg(feature = "extension")]
pub mod py;
