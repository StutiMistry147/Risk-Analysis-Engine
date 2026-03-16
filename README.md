# Risk Analysis Engine

A high-performance Monte Carlo simulation engine for computing
portfolio Value at Risk (VaR) and Expected Shortfall (CVaR) across
100,000 parallel price paths, with formal verification of concurrent
thread safety using the SPIN model checker.

---

## Overview

The Risk Analysis Engine simulates a stock portfolio across 100,000
price paths using Geometric Brownian Motion, distributed across 4
Pthreads running fully in parallel. Each thread performs its entire
GBM computation locally with no locking, then acquires a single mutex
once to batch-merge results — minimizing contention while guaranteeing
write safety.

The system computes VaR and CVaR at the 95% confidence level, persists
all simulation outputs to SQLite, and generates a price distribution
histogram with risk thresholds marked.

The thread safety protocol is formally verified using Promela and the
SPIN model checker, which performs exhaustive state-space search to
prove three properties: mutual exclusion, deadlock-freedom, and
starvation-freedom under weak fairness.

---

## Architecture
```
threads.pml  (Promela + SPIN)
    └── Exhaustive verification of mutex protocol
        ├── Mutual exclusion  →  assert(in_cs == 1)
        ├── Deadlock-freedom  →  ./pan
        └── Starvation-freedom → ./pan -f  (LTL: [] <> done == N)

monte_carlo.cpp  (C++ Pthreads)
    ├── 4 parallel threads, unique RNG seeds per thread
    ├── Hot path: lock-free GBM computation per thread
    ├── Cold path: single mutex lock for batch buffer merge
    └── sim_outcomes.csv  (100,000 simulated price paths)
            │
            ▼
    risk_data.db  (SQLite)
        └── outcomes table  (AVG, MIN, MAX via SQL queries)
            │
            ▼
    risk_plot.py  (Python)
        ├── VaR at 95% confidence
        ├── CVaR / Expected Shortfall
        └── risk_distribution.png
```

---

## Tech Stack

| Component | Technology |
|---|---|
| Simulation Engine | C++ with Pthreads |
| Formal Verification | Promela + SPIN Model Checker |
| Data Persistence | SQLite |
| Risk Analysis | Python, Pandas |
| Visualization | Matplotlib |

---

## Key Concepts

**Geometric Brownian Motion**

Each simulation path models stock price evolution using:
```
S(T) = S₀ · exp((μ - σ²/2)T + σ√T · Z)    where Z ~ N(0,1)
```

Parameters: S₀ = 100, μ = 0.05 (drift), σ = 0.20 (volatility), T = 1.0 year.

**Parallelism Design**

Each thread receives a unique seed (`thread_id × 12345`) ensuring
statistically independent random streams. The hot path runs entirely
lock-free. The mutex is acquired exactly once per thread, only for
the final batch write — not per simulation step.

**Value at Risk (VaR)**

The 5th percentile of the simulated price distribution. Represents
the worst expected outcome at 95% confidence.

**CVaR / Expected Shortfall**

The mean of all outcomes below the VaR threshold. A more conservative
risk measure capturing tail risk beyond VaR.

**Formal Verification**

`threads.pml` models N concurrent simulation threads (N=4, matching
`monte_carlo.cpp`) competing for the shared write mutex. SPIN performs
full state-space enumeration to prove:

- Mutual exclusion — `assert(in_cs == 1)` holds in every reachable state
- Deadlock-freedom — no execution cycle, verified by `./pan`
- Starvation-freedom — LTL property `[] <> (done == N)` verified
  under weak fairness with `./pan -f`

---

## Getting Started

### Prerequisites

- GCC / G++ with Pthread support (Linux / macOS)
- Python 3.8+
- SQLite3
- SPIN model checker
```bash
# Install SPIN on Ubuntu
sudo apt install spin

# Install Python dependencies
pip install pandas matplotlib
```

---

## Running the Pipeline

### Step 1 — Formal Verification

Prove the mutex protocol is safe and live before running:
```bash
spin -a threads.pml
gcc -o pan pan.c
./pan          # safety: deadlock + mutual exclusion
./pan -f       # liveness: starvation-freedom
```

Expected: `errors: 0` on both runs.

### Step 2 — Run Simulation
```bash
g++ -pthread monte_carlo.cpp -o monte_carlo
./monte_carlo
```

Output: `sim_outcomes.csv` with 100,000 simulated final prices.

### Step 3 — Load into SQLite
```bash
sqlite3 risk_data.db ".mode csv" ".import sim_outcomes.csv outcomes"
```

### Step 4 — Risk Analysis and Visualization
```bash
python3 risk_plot.py
```

Output: risk metrics printed to terminal + `risk_distribution.png`.

---

## Sample Output
```
── SQL Query Results ──────────────────────────────
  Average Final Price : $105.18
  Min Final Price     : $49.32
  Max Final Price     : $221.67

── Risk Metrics ───────────────────────────────────
  95% Confidence Price Level  : $74.81
  Value at Risk (VaR-95)      : $25.19
  CVaR / Expected Shortfall   : $30.44
```

---

## Project Structure
```
risk-analysis-engine/
├── monte_carlo.cpp        # Multithreaded Pthread simulation engine
├── threads.pml            # Promela formal verification model
├── risk_plot.py           # VaR, CVaR analysis and visualization
├── sim_outcomes.csv       # Generated simulation output
├── risk_data.db           # SQLite database (auto-created)
├── risk_distribution.png  # Output histogram (auto-created)
└── README.md
```

---

## Author

Stuti Mistry — Computer Science Student, Constructor University
[LinkedIn](your-linkedin-url) | [GitHub](https://github.com/StutiMistry147)
