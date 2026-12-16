//! Input-validation error. The message mirrors the wording of the Python
//! original so callers switching runtimes see identical diagnostics. When the
//! `extension` feature is enabled the error converts to Python `ValueError`.

use std::fmt;

#[derive(Debug, Clone, PartialEq)]
pub enum StatsError {
    Value(String),
}

impl fmt::Display for StatsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            StatsError::Value(msg) => write!(f, "{msg}"),
        }
    }
}

impl std::error::Error for StatsError {}

pub type Result<T> = std::result::Result<T, StatsError>;

pub fn val<T: fmt::Display>(msg: T) -> StatsError {
    StatsError::Value(msg.to_string())
}

#[cfg(feature = "extension")]
impl From<StatsError> for pyo3::PyErr {
    fn from(err: StatsError) -> Self {
        pyo3::exceptions::PyValueError::new_err(err.to_string())
    }
}
