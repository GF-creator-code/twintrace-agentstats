//! Standard-normal CDF and inverse CDF, matching Python's
//! `statistics.NormalDist`.
//!
//! The inverse uses Peter J. Acklam's rational approximation plus one
//! Halley refinement step — the same algorithm CPython's `NormalDist`
//! implements — so quantiles agree to ~1e-15 relative.
//!
//! The CDF goes through `erfc`: a Maclaurin series for |x| <= 1.5 and a
//! modified-Lentz continued fraction (incomplete gamma with a = 1/2) for
//! larger arguments. Both reach machine precision, matching `math.erf`
//! (which `NormalDist.cdf` uses) to within a few ulp.

use std::f64::consts::{PI, SQRT_2};

/// Error function via its Maclaurin series. Accurate for |x| <= 1.5
/// (terms decay factorially; no meaningful cancellation in that range).
fn erf_series(x: f64) -> f64 {
    let mut term = x;
    let mut sum = x;
    let x2 = x * x;
    for n in 1..200usize {
        let nf = n as f64;
        // term_{n} / term_{n-1} = -x^2 (2n-1) / (n (2n+1))
        term *= -x2 * (2.0 * nf - 1.0) / (nf * (2.0 * nf + 1.0));
        sum += term;
        if term.abs() < 1e-18 * sum.abs().max(1.0) {
            break;
        }
    }
    sum * (2.0 / PI.sqrt())
}

/// Complementary error function for x >= 1.5 via the continued fraction for
/// the upper incomplete gamma Gamma(1/2, x^2) (modified Lentz algorithm,
/// as in Numerical Recipes `gcf`): erfc(x) = exp(-x^2) * x * h / sqrt(pi).
fn erfc_cf(x: f64) -> f64 {
    const FPMIN: f64 = 1e-300;
    let a = 0.5f64;
    let t = x * x;
    let mut b = t + 1.0 - a;
    let mut c = 1.0 / FPMIN;
    let mut d = 1.0 / b;
    let mut h = d;
    for i in 1..1000usize {
        let fi = i as f64;
        let an = -fi * (fi - a);
        b += 2.0;
        d = an * d + b;
        if d == 0.0 {
            d = FPMIN;
        }
        c = b + an / c;
        if c == 0.0 {
            c = FPMIN;
        }
        d = 1.0 / d;
        let del = d * c;
        h *= del;
        if (del - 1.0).abs() < 1e-16 {
            break;
        }
    }
    (-t).exp() * x * h / PI.sqrt()
}

/// Error function erf(x).
pub fn erf(x: f64) -> f64 {
    if x.is_nan() {
        return f64::NAN;
    }
    if x == f64::INFINITY {
        return 1.0;
    }
    if x == f64::NEG_INFINITY {
        return -1.0;
    }
    if x.abs() <= 1.5 {
        erf_series(x)
    } else if x > 0.0 {
        1.0 - erfc_cf(x)
    } else {
        erfc_cf(-x) - 1.0
    }
}

/// Complementary error function, 1 - erf(x).
pub fn erfc(x: f64) -> f64 {
    if x.is_nan() {
        return f64::NAN;
    }
    if x == f64::INFINITY {
        return 0.0;
    }
    if x == f64::NEG_INFINITY {
        return 2.0;
    }
    if x < 0.0 {
        return 2.0 - erfc(-x);
    }
    if x <= 1.5 {
        1.0 - erf_series(x)
    } else {
        erfc_cf(x)
    }
}

/// Standard normal CDF: P(Z <= x) = 0.5 * erfc(-x / sqrt(2)).
pub fn cdf(x: f64) -> f64 {
    0.5 * erfc(-x / SQRT_2)
}

/// Inverse standard-normal CDF (probit), Wichura's Algorithm AS241 —
/// the exact algorithm CPython's `statistics.NormalDist.inv_cdf` uses,
/// so quantiles agree to ~1e-16 relative. No refinement step needed.
pub fn inv_cdf(p: f64) -> f64 {
    debug_assert!((0.0..=1.0).contains(&p));
    if p == 0.0 {
        return f64::NEG_INFINITY;
    }
    if p == 1.0 {
        return f64::INFINITY;
    }
    let q = p - 0.5;

    if q.abs() <= 0.425 {
        let r = 0.180625 - q * q;
        const NUM: [f64; 8] = [
            2.50908_09287_30122_6727e+3,
            3.34305_75583_58812_8105e+4,
            6.72657_70927_00870_0853e+4,
            4.59219_53931_54987_1457e+4,
            1.37316_93765_50946_1125e+4,
            1.97159_09503_06551_4427e+3,
            1.33141_66789_17843_7745e+2,
            3.38713_28727_96366_6080e+0,
        ];
        const DEN: [f64; 8] = [
            5.22649_52788_52854_5610e+3,
            2.87290_85735_72194_2674e+4,
            3.93078_95800_09271_0610e+4,
            2.12137_94301_58659_5867e+4,
            5.39419_60214_24751_1077e+3,
            6.87187_00749_20579_0830e+2,
            4.23133_30701_60091_1252e+1,
            1.0,
        ];
        let mut num = 0.0;
        for c in NUM {
            num = num * r + c;
        }
        let mut den = 0.0;
        for c in DEN {
            den = den * r + c;
        }
        return num / den * q;
    }

    let mut r = if q <= 0.0 { p } else { 1.0 - p };
    r = (-r.ln()).sqrt();
    let (num, den) = if r <= 5.0 {
        r -= 1.6;
        const NUM: [f64; 8] = [
            7.74545_01427_83414_07640e-4,
            2.27238_44989_26918_45833e-2,
            2.41780_72517_74506_11770e-1,
            1.27045_82524_52368_38258e+0,
            3.64784_83247_63204_60504e+0,
            5.76949_72214_60691_40550e+0,
            4.63033_78461_56545_29590e+0,
            1.42343_71107_49683_57734e+0,
        ];
        const DEN: [f64; 8] = [
            1.05075_00716_44416_84324e-9,
            5.47593_80849_95344_94600e-4,
            1.51986_66563_61645_71966e-2,
            1.48103_97642_74800_74590e-1,
            6.89767_33498_51000_04550e-1,
            1.67638_48301_83803_84940e+0,
            2.05319_16266_37758_82187e+0,
            1.0,
        ];
        let mut num = 0.0;
        for c in NUM {
            num = num * r + c;
        }
        let mut den = 0.0;
        for c in DEN {
            den = den * r + c;
        }
        (num, den)
    } else {
        r -= 5.0;
        const NUM: [f64; 8] = [
            2.01033_43992_92288_13265e-7,
            2.71155_55687_43487_57815e-5,
            1.24266_09473_88078_43860e-3,
            2.65321_89526_57612_30930e-2,
            2.96560_57182_85048_91230e-1,
            1.78482_65399_17291_33580e+0,
            5.46378_49111_64114_36990e+0,
            6.65790_46435_01103_77720e+0,
        ];
        const DEN: [f64; 8] = [
            2.04426_31033_89939_78564e-15,
            1.42151_17583_16445_88870e-7,
            1.84631_83175_10054_68180e-5,
            7.86869_13114_56132_59100e-4,
            1.48753_61290_85061_48525e-2,
            1.36929_88092_27358_05310e-1,
            5.99832_20655_58879_37690e-1,
            1.0,
        ];
        let mut num = 0.0;
        for c in NUM {
            num = num * r + c;
        }
        let mut den = 0.0;
        for c in DEN {
            den = den * r + c;
        }
        (num, den)
    };

    let mut x = num / den;
    if q < 0.0 {
        x = -x;
    }
    x
}

#[cfg(test)]
mod tests {
    use super::*;

    fn approx(a: f64, b: f64, tol: f64) -> bool {
        (a - b).abs() <= tol
    }

    #[test]
    fn erf_known_values() {
        // Reference values from libm / high-precision tables.
        assert!(approx(erf(0.5), 0.5204998778130465, 1e-14), "{}", erf(0.5));
        assert!(approx(erf(1.0), 0.8427007929497149, 1e-14), "{}", erf(1.0));
        assert!(approx(erf(1.5), 0.9661051464753108, 1e-14), "{}", erf(1.5));
        assert!(approx(erf(2.0), 0.9953222650189527, 1e-14), "{}", erf(2.0));
        assert!(approx(erf(-1.0), -0.8427007929497149, 1e-14));
        assert!(approx(erf(3.0), 0.9999779095030014, 1e-14), "{}", erf(3.0));
    }

    #[test]
    fn erfc_known_values() {
        assert_eq!(erfc(0.0), 1.0);
        assert!(approx(erfc(1.0), 0.15729920705028513, 1e-14), "{}", erfc(1.0));
        assert!(approx(erfc(2.0), 0.004677734981047265, 1e-15), "{}", erfc(2.0));
        assert!(approx(erfc(-2.0), 1.9953222650189527, 1e-14), "{}", erfc(-2.0));
        assert!(approx(erfc(3.0), 2.209049699858544e-05, 1e-17), "{}", erfc(3.0));
    }

    #[test]
    fn cdf_known_values() {
        assert_eq!(cdf(0.0), 0.5);
        assert!(approx(cdf(1.959963984540054), 0.975, 1e-12), "{}", cdf(1.959963984540054));
        assert!(approx(cdf(-1.959963984540054), 0.025, 1e-12));
        assert!(approx(cdf(2.5), 0.9937903346742238, 1e-14), "{}", cdf(2.5));
        assert!(approx(cdf(-2.5), 0.006209665325776159, 1e-14), "{}", cdf(-2.5));
        assert_eq!(cdf(40.0), 1.0);
        assert_eq!(cdf(-40.0), 0.0);
    }

    #[test]
    fn inv_cdf_known_quantiles() {
        // CPython statistics.NormalDist values.
        assert!((inv_cdf(0.975) - 1.959963984540054).abs() < 1e-12, "{}", inv_cdf(0.975));
        assert!((inv_cdf(0.8) - 0.841621233572914).abs() < 1e-12);
        assert!((inv_cdf(0.995) - 2.5758293035489004).abs() < 1e-12);
        assert!((inv_cdf(0.9) - 1.2815515655446004).abs() < 1e-12);
        assert_eq!(inv_cdf(0.5), 0.0);
    }

    #[test]
    fn roundtrip() {
        for p in [0.001, 0.01, 0.05, 0.2, 0.5, 0.8, 0.95, 0.99, 0.999] {
            let x = inv_cdf(p);
            assert!((cdf(x) - p).abs() < 1e-12, "p={p} x={x} cdf={}", cdf(x));
        }
    }
}
