//! Benchmark harness: parallel Rust bootstrap vs Python `random.Random`.
//! Usage: cargo run --release --bin bench -- [n] [n_boot]

use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(200);
    let n_boot: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(20_000);

    // Deterministic pseudo-data: a_i - b_i with a known spread.
    let mut diffs = Vec::with_capacity(n);
    let mut state: u64 = 0x2545_F491_4F6C_DD1D;
    let mut next = move || {
        // xorshift64*
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        let v = state.wrapping_mul(0x2545_F491_4F6C_DD1D);
        (v >> 11) as f64 / (1u64 << 53) as f64 - 0.5 // uniform on [-0.5, 0.5)
    };
    for _ in 0..n {
        diffs.push(next());
    }

    let t0 = Instant::now();
    let reps = agentstats_rs::resample::bootstrap_means(&diffs, n_boot, 0);
    let rust_elapsed = t0.elapsed();
    let (lo, hi) = agentstats_rs::resample::percentile_interval(&reps, 0.05).unwrap();
    println!(
        "rust  n={n} n_boot={n_boot} time={:.3}s ci95=({lo:.6}, {hi:.6})",
        rust_elapsed.as_secs_f64()
    );
}
