# Risk Analysis Engine 

A multithreaded Monte Carlo simulation engine in C++ that computes portfolio
Value at Risk (VaR) and Expected Shortfall (CVaR) across 100,000 parallel
price paths — with thread safety formally verified using Promela and SPIN.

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

## Design

**Parallelism** — each thread receives a unique seed (`thread_id × 12345`)
for statistically independent random streams. The hot path runs entirely
lock-free. The mutex is acquired exactly once per thread for the final
batch write — not per simulation step — minimizing contention while
guaranteeing write safety.

**Simulation** — each path models stock price evolution via Geometric
Brownian Motion:
```
S(T) = S₀ · exp((μ - σ²/2)T + σ√T · Z)    where Z ~ N(0,1)
```

Parameters: S₀ = 100, μ = 0.05, σ = 0.20, T = 1.0 year.

**Formal Verification** — `threads.pml` models N=4 concurrent threads
competing for the shared write mutex. SPIN performs full state-space
enumeration proving mutual exclusion, deadlock-freedom, and
starvation-freedom under weak fairness.

**Stack:** C++17 · Pthreads · Promela · SPIN · SQLite · Python · Matplotlib

---

## Running the pipeline

### 1 — Verify first
```bash
spin -a threads.pml
gcc -o pan pan.c
./pan        # safety: mutual exclusion + deadlock-freedom
./pan -f     # liveness: starvation-freedom
```

Expected: `errors: 0` on both runs.

### 2 — Run simulation
```bash
g++ -pthread monte_carlo.cpp -o monte_carlo
./monte_carlo
```

### 3 — Load into SQLite
```bash
sqlite3 risk_data.db ".mode csv" ".import sim_outcomes.csv outcomes"
```

### 4 — Risk analysis
```bash
python3 risk_plot.py
```

---

## Sample output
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
