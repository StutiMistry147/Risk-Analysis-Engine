#include <iostream>
#include <fstream>
#include <vector>
#include <random>
#include <cmath>
#include <mutex>
#include <pthread.h>

// ── Shared state ────────────────────────────────────────────────────────────
std::mutex      mtx;
std::ofstream   results("sim_outcomes.csv");

// ── Per-thread argument block ────────────────────────────────────────────────
struct SimArgs {
    int    thread_id;
    int    num_sims;
    double S0;
    double mu;
    double sigma;
    double T;
};

// ── Worker: fully parallel compute, single lock only at merge ────────────────
void* simulate_paths(void* arg) {
    SimArgs* a = static_cast<SimArgs*>(arg);

    // Each thread gets a unique seed → independent random streams
    std::default_random_engine       gen(a->thread_id * 12345ULL);
    std::normal_distribution<double> dist(0.0, 1.0);

    // ── Hot path: no locking, purely local computation ───────────────────────
    std::vector<double> local_results;
    local_results.reserve(a->num_sims);

    for (int i = 0; i < a->num_sims; ++i) {
        // Geometric Brownian Motion  →  S_T = S0 · exp((μ - σ²/2)T + σ√T · Z)
        double drift     = (a->mu - 0.5 * a->sigma * a->sigma) * a->T;
        double diffusion = a->sigma * std::sqrt(a->T) * dist(gen);
        local_results.push_back(a->S0 * std::exp(drift + diffusion));
    }

    // ── Cold path: one lock per thread, batch-write the local buffer ─────────
    {
        std::lock_guard<std::mutex> lock(mtx);
        for (double price : local_results) {
            results << price << "\n";
        }
    }

    return nullptr;
}

// ── Entry point ──────────────────────────────────────────────────────────────
int main() {
    const int    TOTAL_SIMS  = 100000;
    const int    NUM_THREADS = 4;
    const double S0    = 100.0;   // initial stock price
    const double MU    = 0.05;    // annual drift
    const double SIGMA = 0.20;    // annual volatility
    const double T     = 1.0;     // time horizon (years)

    results << "final_price\n";   // CSV header

    // ── Divide work evenly across threads ────────────────────────────────────
    pthread_t thread_handles[NUM_THREADS];
    SimArgs   thread_args[NUM_THREADS];

    for (int i = 0; i < NUM_THREADS; ++i) {
        thread_args[i] = { i, TOTAL_SIMS / NUM_THREADS, S0, MU, SIGMA, T };

        if (pthread_create(&thread_handles[i], nullptr,
                           simulate_paths, &thread_args[i]) != 0) {
            std::cerr << "Error: failed to create thread " << i << "\n";
            return 1;
        }
    }

    // ── Join all threads before closing the file ─────────────────────────────
    for (int i = 0; i < NUM_THREADS; ++i) {
        pthread_join(thread_handles[i], nullptr);
    }

    results.close();
    std::cout << "Simulation complete — "
              << TOTAL_SIMS << " paths written to sim_outcomes.csv\n";
    return 0;
}
