# Risk Analysis Engine

A multi-asset quantitative risk engine that simulates GBM price paths across a 3-asset portfolio, prices European derivatives via Monte Carlo, and formally verifies the concurrency model using SPIN/Promela.

---

## Architecture

```
monte_carlo.cpp      → parallel GBM simulation (pthreads)
        │
        ├── sim_outcomes.csv   (terminal prices, 100k rows)
        └── price_paths.csv    (full paths, 25.3M rows)
                │
                ├── risk_plot.py        → portfolio risk metrics + plots
                └── options_pricer.py  → European call/put pricing
                        │
                        └── risk_data.db   (SQLite, persists all results)

threads.pml  → SPIN model verifying the pthread mutex pattern
```

---

## Components

### `monte_carlo.cpp` — Parallel GBM Simulation

Simulates 100,000 price paths across 3 assets using Geometric Brownian Motion, distributed across 4 POSIX threads.

**Asset parameters:**

| Asset | S₀ | μ | σ |
|---|---|---|---|
| 1 | $100 | 5% | 20% |
| 2 | $150 | 7% | 25% |
| 3 | $75  | 4% | 15% |

- **252 daily time steps** (1 trading year), `dt = T/252`
- Drift and diffusion terms are precomputed per asset before the hot loop
- Each thread gets a unique seed (`thread_id × 12345`) for independent RNG streams — no shared state during computation
- A single `std::mutex` lock is acquired **once per thread** at the end to batch-write local buffers to CSV — not per simulation
- Outputs: `sim_outcomes.csv` (terminal prices) and `price_paths.csv` (full step-by-step paths)

**Build & run:**
```bash
g++ -std=c++17 -O2 -pthread monte_carlo.cpp -o monte_carlo
./monte_carlo
```

---

### `risk_plot.py` — Portfolio Risk Analysis

Loads simulation outcomes and computes risk metrics on an equal-weighted (1/3 each) portfolio.

**Risk metrics computed:**
- **VaR-95**: 5th percentile of simulated portfolio values
- **CVaR / Expected Shortfall**: mean of outcomes below the VaR threshold
- **Sharpe Ratio**: `(E[R] − r_f) / σ_R`, with `r_f = 3%`
- **Diversification Ratio**: avg single-asset vol / portfolio vol
- **Asset correlation matrix** (computed on returns, not prices — price correlation is flagged as misleading due to different initial levels)

**Outputs:** `risk_distribution.png`, `portfolio_analysis.csv`, `risk_data.db → table: outcomes`

```bash
python risk_plot.py
```

---

### `options_pricer.py` — European Option Pricing

Prices European calls and puts via Monte Carlo on any of the 3 simulated assets. Supports Black-Scholes comparison and put-call parity verification.

**Key features:**

- Samples from `price_paths.csv` (default 10,000 paths)
- Discounts payoffs at the risk-free rate: `PV = payoff × e^(−rT)`
- Reports price, standard error, and 95% confidence interval
- **Black-Scholes comparison** via closed-form d1/d2 — quantifies MC convergence error
- **Put-call parity verification** under the real-world measure (P-measure):

  Standard parity (`C − P = S₀ − Ke^(−rT)`) holds only in the risk-neutral Q-measure. Since the simulation uses real-world drift μ ≠ r, the corrected relation is:

  ```
  C − P = S₀ · e^((μ−r)T) − K · e^(−rT)
  ```

  The engine verifies against this adjusted formula and explains the deviation in terms of the risk premium `μ − r`.

**Outputs:** `option_prices.csv`, `risk_data.db → table: option_prices`, payoff distribution plots

```bash
# Basic pricing
python options_pricer.py --asset 1 --strike 100

# Full analysis: parity check + BS comparison
python options_pricer.py --asset 1 --strike 100 --verify_parity --compare_bs --volatility 0.20

# Asset 2, OTM call
python options_pricer.py --asset 2 --strike 160 --rate 0.03
```

**CLI flags:**

| Flag | Default | Description |
|---|---|---|
| `--asset` | 1 | Asset to price on (1, 2, 3) |
| `--strike` | 100.0 | Strike price K |
| `--rate` | 0.03 | Risk-free rate r |
| `--sample_size` | 10000 | Paths to sample |
| `--volatility` | 0.20 | σ for BS comparison |
| `--verify_parity` | off | Run put-call parity check |
| `--compare_bs` | off | Compare with Black-Scholes |

---

### `threads.pml` — Formal Verification (SPIN/Promela)

Models the pthread mutex pattern from `monte_carlo.cpp` and verifies three properties:

| Property | Type | Verified by |
|---|---|---|
| Mutual exclusion | Safety | `assert(in_cs == 1)` inside CS |
| Deadlock freedom | Safety | `./pan` (exhaustive state search) |
| Starvation freedom | Liveness | `ltl all_threads_finish { [] <> (done == N) }` + `./pan -f` |

The model mirrors the two-phase structure of the C++ worker: an unguarded compute phase (`skip`) followed by an atomic mutex acquire before the critical section.

```bash
spin -a threads.pml
gcc -o pan pan.c
./pan          # safety checks
./pan -f       # liveness: weak fairness
```

---

## Dependencies

```bash
pip install pandas numpy matplotlib scipy
```

C++ requires a POSIX-compliant compiler (`g++ -pthread`) and SPIN for formal verification.

---
