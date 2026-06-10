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
std::ofstream   paths("price_paths.csv");
int             global_sim_counter = 0;  // Unique simulation ID across threads

// ── Per-thread argument block ────────────────────────────────────────────────
struct SimArgs {
    int    thread_id;
    int    num_sims;
    std::vector<double> S0;        // initial prices for multiple assets
    std::vector<double> mu;         // per-asset drift
    std::vector<double> sigma;      // per-asset volatility
    double T;                       // time horizon (years)
    int    n_assets;                // number of assets
    int    n_steps;                 // number of time steps for path simulation
};

// ── Worker: fully parallel compute, single lock only at merge ────────────────
void* simulate_paths(void* arg) {
    SimArgs* a = static_cast<SimArgs*>(arg);
    
    // Each thread gets a unique seed → independent random streams
    std::default_random_engine       gen(a->thread_id * 12345ULL);
    std::normal_distribution<double> dist(0.0, 1.0);
    
    // ── Hot path: no locking, purely local computation ───────────────────────
    // Store as: [sim_index][step][asset_index]
    std::vector<std::vector<std::vector<double>>> local_paths;
    std::vector<std::vector<double>> local_final_prices;
    
    local_paths.reserve(a->num_sims);
    local_final_prices.reserve(a->num_sims);
    
    double dt = a->T / a->n_steps;
    
    // Precompute drift and diffusion terms per asset
    std::vector<double> drift_terms(a->n_assets);
    std::vector<double> diffusion_coeffs(a->n_assets);
    
    for (int asset = 0; asset < a->n_assets; ++asset) {
        drift_terms[asset] = (a->mu[asset] - 0.5 * a->sigma[asset] * a->sigma[asset]) * dt;
        diffusion_coeffs[asset] = a->sigma[asset] * std::sqrt(dt);
    }
    
    for (int sim = 0; sim < a->num_sims; ++sim) {
        // Initialize prices for this simulation path
        std::vector<double> current_prices = a->S0;
        std::vector<std::vector<double>> path;
        path.reserve(a->n_steps + 1);
        path.push_back(current_prices);  // record t=0 prices
        
        // Simulate through time steps
        for (int step = 0; step < a->n_steps; ++step) {
            std::vector<double> new_prices(a->n_assets);
            
            for (int asset = 0; asset < a->n_assets; ++asset) {
                double z = dist(gen);
                new_prices[asset] = current_prices[asset] * 
                                   std::exp(drift_terms[asset] + diffusion_coeffs[asset] * z);
            }
            
            current_prices = new_prices;
            path.push_back(current_prices);
        }
        
        // Store final prices and full path
        local_final_prices.push_back(current_prices);
        local_paths.push_back(path);
    }
    
    // ── Cold path: one lock per thread, batch-write the local buffer ─────────
    {
        std::lock_guard<std::mutex> lock(mtx);
        
        // Write final outcomes (for risk_plot.py) - one row per simulation
        for (const auto& final_prices : local_final_prices) {
            for (int i = 0; i < a->n_assets; ++i) {
                results << final_prices[i];
                if (i < a->n_assets - 1) results << ",";
            }
            results << "\n";
        }
        
        // Write full paths - one row per (simulation, time step)
        for (const auto& path : local_paths) {
            int sim_id = global_sim_counter++;
            
            for (int step = 0; step <= a->n_steps; ++step) {
                paths << sim_id << "," << step;
                for (int asset = 0; asset < a->n_assets; ++asset) {
                    paths << "," << path[step][asset];
                }
                paths << "\n";
            }
        }
    }
    
    return nullptr;
}

// ── Entry point ──────────────────────────────────────────────────────────────
int main() {
    const int    TOTAL_SIMS  = 100000;
    const int    NUM_THREADS = 4;
    const int    N_ASSETS    = 3;
    const int    N_STEPS     = 252;    // daily steps for one year
    
    // Multi-asset initial prices
    std::vector<double> S0 = {100.0, 150.0, 75.0};
    
    // Per-asset drifts (different expected returns)
    std::vector<double> mu = {0.05, 0.07, 0.04};    // Asset 2 has higher expected return
    
    // Per-asset volatilities (different risk levels)
    std::vector<double> sigma = {0.20, 0.25, 0.15};  // Asset 2 is more volatile, Asset 3 is safer
    
    const double T = 1.0;     // time horizon (years)
    
    // Write CSV headers
    results << "asset1,asset2,asset3\n";
    paths << "sim_id,step,asset1,asset2,asset3\n";
    
    // ── Divide work evenly across threads ────────────────────────────────────
    pthread_t thread_handles[NUM_THREADS];
    SimArgs   thread_args[NUM_THREADS];
    
    for (int i = 0; i < NUM_THREADS; ++i) {
        thread_args[i] = {i, TOTAL_SIMS / NUM_THREADS, S0, mu, sigma, T, 
                         N_ASSETS, N_STEPS};
        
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
    paths.close();
    
    std::cout << "Simulation complete — "
              << TOTAL_SIMS << " paths written to sim_outcomes.csv\n";
    std::cout << "Full price paths (" << (TOTAL_SIMS * (N_STEPS + 1)) 
              << " rows) written to price_paths.csv\n";
    std::cout << "\nAsset Parameters:\n";
    for (int i = 0; i < N_ASSETS; ++i) {
        std::cout << "  Asset " << i+1 << ": S0=" << S0[i] 
                  << ", μ=" << mu[i] << ", σ=" << sigma[i] << "\n";
    }
    
    return 0;
}
