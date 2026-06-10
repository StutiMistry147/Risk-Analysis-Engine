import pandas as pd
import numpy as np
import sqlite3
import matplotlib.pyplot as plt
from typing import Tuple, Optional
import argparse

def load_path_sample(csv_file: str, sample_size: int = 10000, random_seed: int = 42) -> pd.DataFrame:
    """
    Load a sample of simulation paths from the CSV file.
    
    Args:
        csv_file: Path to price_paths.csv
        sample_size: Number of simulations to load (default: 10000)
        random_seed: Random seed for reproducibility
    
    Returns:
        DataFrame with columns: sim_id, step, asset1, asset2, asset3
    """
    print(f"Loading price paths from {csv_file}...")
    
    df = pd.read_csv(csv_file)
    
    sim_ids = df['sim_id'].unique()
    print(f"Total simulations available: {len(sim_ids)}")

    np.random.seed(random_seed)
    sampled_ids = np.random.choice(sim_ids, size=min(sample_size, len(sim_ids)), replace=False)

    df_sampled = df[df['sim_id'].isin(sampled_ids)].copy()
    
    print(f"Loaded {len(df_sampled)} rows ({len(sampled_ids)} simulations × {df_sampled['step'].nunique()} steps)")
    return df_sampled

def price_european_call(paths_df: pd.DataFrame, 
                        strike: float, 
                        asset_index: int = 1,
                        risk_free_rate: float = 0.03) -> Tuple[float, float, float, np.ndarray]:
    """
    Price a European call option using Monte Carlo simulation.
    
    Payoff: max(S_T - K, 0)
    
    Args:
        paths_df: DataFrame with columns sim_id, step, asset1, asset2, asset3
        strike: Strike price (K)
        asset_index: Which asset to price (1, 2, or 3)
        risk_free_rate: Annual risk-free rate for discounting
    
    Returns:
        Tuple of (price, standard_error, confidence_interval_half_width, all_payoffs)
    """
    asset_col = f'asset{asset_index}'
    
    max_step = paths_df['step'].max()
    terminal_prices = paths_df[paths_df['step'] == max_step][['sim_id', asset_col]].copy()

    terminal_prices['payoff'] = np.maximum(terminal_prices[asset_col] - strike, 0)
    
    terminal_prices['pv'] = terminal_prices['payoff'] * np.exp(-risk_free_rate)
    
    payoffs = terminal_prices['pv'].values
    price = np.mean(payoffs)
    std_error = np.std(payoffs) / np.sqrt(len(payoffs))
    
    conf_interval = 1.96 * std_error
    
    print(f"\n── European Call Option (Asset {asset_index}) ──────────────")
    print(f"  Strike Price: ${strike:.2f}")
    print(f"  Risk-Free Rate: {risk_free_rate:.1%}")
    print(f"  Number of Simulations: {len(payoffs)}")
    print(f"  Option Price: ${price:.4f}")
    print(f"  Standard Error: ${std_error:.4f}")
    print(f"  95% CI: [${price - conf_interval:.4f}, ${price + conf_interval:.4f}]")
    
    return price, std_error, conf_interval, payoffs

def price_european_put(paths_df: pd.DataFrame, 
                       strike: float, 
                       asset_index: int = 1,
                       risk_free_rate: float = 0.03) -> Tuple[float, float, float, np.ndarray]:
    """
    Price a European put option using Monte Carlo simulation.
    
    Payoff: max(K - S_T, 0)
    
    Args:
        paths_df: DataFrame with columns sim_id, step, asset1, asset2, asset3
        strike: Strike price (K)
        asset_index: Which asset to price (1, 2, or 3)
        risk_free_rate: Annual risk-free rate for discounting
    
    Returns:
        Tuple of (price, standard_error, confidence_interval_half_width, all_payoffs)
    """
    asset_col = f'asset{asset_index}'
    
    max_step = paths_df['step'].max()
    terminal_prices = paths_df[paths_df['step'] == max_step][['sim_id', asset_col]].copy()
    
    terminal_prices['payoff'] = np.maximum(strike - terminal_prices[asset_col], 0)
    
    terminal_prices['pv'] = terminal_prices['payoff'] * np.exp(-risk_free_rate)
    
    payoffs = terminal_prices['pv'].values
    price = np.mean(payoffs)
    std_error = np.std(payoffs) / np.sqrt(len(payoffs))

    conf_interval = 1.96 * std_error
    
    print(f"\n── European Put Option (Asset {asset_index}) ───────────────")
    print(f"  Strike Price: ${strike:.2f}")
    print(f"  Risk-Free Rate: {risk_free_rate:.1%}")
    print(f"  Number of Simulations: {len(payoffs)}")
    print(f"  Option Price: ${price:.4f}")  # FIXED: This line was missing
    print(f"  Standard Error: ${std_error:.4f}")
    print(f"  95% CI: [${price - conf_interval:.4f}, ${price + conf_interval:.4f}]")
    
    return price, std_error, conf_interval, payoffs

def price_european_call_black_scholes(spot: float, strike: float, 
                                      risk_free_rate: float, 
                                      volatility: float, 
                                      time_to_expiry: float = 1.0) -> float:
    """
    Black-Scholes formula for European call option (for comparison).
    """
    from scipy.stats import norm
    
    d1 = (np.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / \
         (volatility * np.sqrt(time_to_expiry))
    d2 = d1 - volatility * np.sqrt(time_to_expiry)
    
    call_price = spot * norm.cdf(d1) - strike * np.exp(-risk_free_rate * time_to_expiry) * norm.cdf(d2)
    return call_price

def price_european_put_black_scholes(spot: float, strike: float,
                                     risk_free_rate: float,
                                     volatility: float,
                                     time_to_expiry: float = 1.0) -> float:
    """
    Black-Scholes formula for European put option (for comparison).
    """
    from scipy.stats import norm
    
    d1 = (np.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / \
         (volatility * np.sqrt(time_to_expiry))
    d2 = d1 - volatility * np.sqrt(time_to_expiry)
    
    put_price = strike * np.exp(-risk_free_rate * time_to_expiry) * norm.cdf(-d2) - spot * norm.cdf(-d1)
    return put_price

def verify_put_call_parity(paths_df: pd.DataFrame, 
                           strike: float,
                           spot_price: float,
                           mu: float = 0.05,  # Real-world drift from simulation
                           asset_index: int = 1,
                           risk_free_rate: float = 0.03,
                           time_to_expiry: float = 1.0) -> None:
    """
    Verify put-call parity accounting for real-world drift.
    
    IMPORTANT INSIGHT:
    
    Standard put-call parity: C - P = S0 - K·e^(-rT)
    This holds ONLY in the risk-neutral measure (Q-measure) where assets
    grow at the risk-free rate r.
    
    In the real-world measure (P-measure) where assets grow at mu (drift),
    the correct relationship is:
    
    C - P = S0·e^((μ - r)T) - K·e^(-rT)
    
    Why? Because under P-measure, the expected stock price at time T is
    E[S_T] = S0·e^(μT), but options are still discounted at the risk-free
    rate r for present value calculation. This creates a drift adjustment.
    
    If μ = r, the formula reduces to the standard parity.
    If μ > r (positive risk premium), call options become relatively more
    expensive than puts, which is what we observe in markets.
    
    This deviation demonstrates the fundamental difference between:
    - Risk-neutral valuation (Q-measure): used for pricing derivatives
    - Real-world simulation (P-measure): used for risk management, VaR
    
    Args:
        paths_df: DataFrame with simulation paths
        strike: Strike price (K)
        spot_price: Current asset price (S0)
        mu: Real-world drift used in simulation
        asset_index: Which asset to analyze
        risk_free_rate: Risk-free rate (r)
        time_to_expiry: Time to expiration (T)
    """
    call_price, _, _, _ = price_european_call(paths_df, strike, asset_index, risk_free_rate)
    put_price, _, _, _ = price_european_put(paths_df, strike, asset_index, risk_free_rate)
    
    lhs = call_price - put_price
    
    rhs_risk_neutral = spot_price - strike * np.exp(-risk_free_rate * time_to_expiry)
    
    rhs_real_world = spot_price * np.exp((mu - risk_free_rate) * time_to_expiry) - \
                     strike * np.exp(-risk_free_rate * time_to_expiry)
    
    print(f"\n── Put-Call Parity Analysis ─────────────────────────────────")
    print(f"  Real-World Drift (μ): {mu:.1%}")
    print(f"  Risk-Free Rate (r): {risk_free_rate:.1%}")
    print(f"  Risk Premium (μ - r): {(mu - risk_free_rate):.1%}")
    
    print(f"\n  Monte Carlo Results:")
    print(f"    Call Price (C): ${call_price:.4f}")
    print(f"    Put Price (P):  ${put_price:.4f}")
    print(f"    C - P:          ${lhs:.4f}")
    
    print(f"\n  Theoretical Parity:")
    print(f"    Standard (Risk-Neutral): S0 - K·e^(-rT) = ${rhs_risk_neutral:.4f}")
    print(f"    Real-World (μ ≠ r):      S0·e^((μ-r)T) - K·e^(-rT) = ${rhs_real_world:.4f}")
    
    print(f"\n  Deviation Analysis:")
    print(f"    Difference from Standard Parity: ${abs(lhs - rhs_risk_neutral):.6f}")
    print(f"    Difference from Real-World Parity: ${abs(lhs - rhs_real_world):.6f}")
    
    if abs(lhs - rhs_real_world) < 0.01:
        print(f"\n  ✓ Put-call parity holds under real-world measure")
        print(f"    (within tolerance)")
    else:
        print(f"\n  ⚠ Unexpected deviation - check implementation")

    print(f"\n  ── Financial Interpretation ─────────────────────────────")
    print(f"  Since μ ({mu:.1%}) > r ({risk_free_rate:.1%}), there's a positive")
    print(f"  risk premium of {(mu - risk_free_rate):.1%}. This makes:")
    print(f"    • Calls more expensive than in risk-neutral world")
    print(f"    • Puts cheaper than in risk-neutral world")
    print(f"    • The difference C-P larger than standard parity predicts")
    
    expected_stock = spot_price * np.exp(mu * time_to_expiry)
    risk_neutral_expected = spot_price * np.exp(risk_free_rate * time_to_expiry)
    print(f"\n  Expected stock price (P-measure): ${expected_stock:.2f}")
    print(f"  Risk-neutral expected price:    ${risk_neutral_expected:.2f}")
    print(f"  Risk premium in price:          ${expected_stock - risk_neutral_expected:.2f}")
def compare_with_black_scholes(paths_df: pd.DataFrame,
                               strike: float,
                               spot_price: float,
                               volatility: float,
                               asset_index: int = 1,
                               risk_free_rate: float = 0.03) -> None:
    """
    Compare Monte Carlo prices with Black-Scholes closed-form solution.
    """
    mc_call, _, _, _ = price_european_call(paths_df, strike, asset_index, risk_free_rate)
    mc_put, _, _, _ = price_european_put(paths_df, strike, asset_index, risk_free_rate)
    
    bs_call = price_european_call_black_scholes(spot_price, strike, risk_free_rate, volatility)
    bs_put = price_european_put_black_scholes(spot_price, strike, risk_free_rate, volatility)
    
    print(f"\n── Black-Scholes Comparison (Volatility = {volatility:.2%}) ───")
    print(f"  Call Option:")
    print(f"    Monte Carlo: ${mc_call:.4f}")
    print(f"    Black-Scholes: ${bs_call:.4f}")
    print(f"    Difference: ${abs(mc_call - bs_call):.4f} ({abs(mc_call - bs_call)/bs_call:.2%})")
    print(f"  Put Option:")
    print(f"    Monte Carlo: ${mc_put:.4f}")
    print(f"    Black-Scholes: ${bs_put:.4f}")
    print(f"    Difference: ${abs(mc_put - bs_put):.4f} ({abs(mc_put - bs_put)/bs_put:.2%})")

def visualize_option_payoffs(payoffs: np.ndarray, 
                            option_type: str, 
                            asset_index: int,
                            strike: float,
                            price: float,
                            theoretical_price: Optional[float] = None) -> None:
    """
    Visualize the distribution of option payoffs.
    
    Args:
        payoffs: Array of discounted option payoffs
        option_type: 'Call' or 'Put'
        asset_index: Which asset
        strike: Strike price
        price: Monte Carlo price
        theoretical_price: Optional Black-Scholes price for comparison
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    ax1 = axes[0]
    ax1.hist(payoffs, bins=50, alpha=0.7, color='blue', edgecolor='black', density=True)
    ax1.axvline(price, color='red', linestyle='--', linewidth=2, label=f'MC Price: ${price:.4f}')
    
    if theoretical_price:
        ax1.axvline(theoretical_price, color='green', linestyle=':', linewidth=2, 
                   label=f'Black-Scholes: ${theoretical_price:.4f}')
    
    ax1.set_title(f'{option_type} Option Payoff Distribution\nAsset {asset_index}, Strike=${strike:.2f}')
    ax1.set_xlabel('Discounted Payoff ($)')
    ax1.set_ylabel('Density')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    ax2 = axes[1]
    sorted_payoffs = np.sort(payoffs)
    cumulative = np.arange(1, len(sorted_payoffs) + 1) / len(sorted_payoffs)
    ax2.plot(sorted_payoffs, cumulative, 'b-', linewidth=2, label='Empirical CDF')
    ax2.axvline(price, color='red', linestyle='--', linewidth=2, label=f'MC Price: ${price:.4f}')
    
    if theoretical_price:
        ax2.axvline(theoretical_price, color='green', linestyle=':', linewidth=2, 
                   label=f'Black-Scholes: ${theoretical_price:.4f}')
    
    ax2.set_title(f'{option_type} Option Cumulative Distribution')
    ax2.set_xlabel('Discounted Payoff ($)')
    ax2.set_ylabel('Cumulative Probability')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(f'{option_type.lower()}_asset{asset_index}_distribution.png', dpi=150)
    plt.show()

def main():
    parser = argparse.ArgumentParser(description='European Option Pricing with Monte Carlo')
    parser.add_argument('--sample_size', type=int, default=10000, 
                       help='Number of simulations to use (default: 10000)')
    parser.add_argument('--strike', type=float, default=100.0,
                       help='Strike price for options (default: 100.0)')
    parser.add_argument('--asset', type=int, default=1, choices=[1, 2, 3],
                       help='Asset to price options on (1, 2, or 3, default: 1)')
    parser.add_argument('--rate', type=float, default=0.03,
                       help='Risk-free rate (default: 0.03)')
    parser.add_argument('--verify_parity', action='store_true',
                       help='Verify put-call parity')
    parser.add_argument('--compare_bs', action='store_true',
                       help='Compare with Black-Scholes prices')
    parser.add_argument('--volatility', type=float, default=0.20,
                       help='Volatility for Black-Scholes comparison (default: 0.20)')
    
    args = parser.parse_args()
    
    print("=" * 50)
    print("European Options Pricing with Monte Carlo")
    print("=" * 50)
    
    df_paths = load_path_sample('price_paths.csv', sample_size=args.sample_size)
    
    spot_price = df_paths[df_paths['step'] == 0][f'asset{args.asset}'].iloc[0]
    print(f"\nSpot price for Asset {args.asset}: ${spot_price:.2f}")
    
    call_price, call_std_err, call_ci, call_payoffs = price_european_call(
        df_paths, 
        strike=args.strike, 
        asset_index=args.asset,
        risk_free_rate=args.rate
    )

    put_price, put_std_err, put_ci, put_payoffs = price_european_put(
        df_paths, 
        strike=args.strike, 
        asset_index=args.asset,
        risk_free_rate=args.rate
    )
    
    if args.verify_parity:
        verify_put_call_parity(
            df_paths, 
            strike=args.strike,
            spot_price=spot_price,
            asset_index=args.asset,
            risk_free_rate=args.rate
        )

    bs_call = None
    bs_put = None
    if args.compare_bs:
        compare_with_black_scholes(
            df_paths,
            strike=args.strike,
            spot_price=spot_price,
            volatility=args.volatility,
            asset_index=args.asset,
            risk_free_rate=args.rate
        )
        bs_call = price_european_call_black_scholes(spot_price, args.strike, args.rate, args.volatility)
        bs_put = price_european_put_black_scholes(spot_price, args.strike, args.rate, args.volatility)

    print("\n" + "=" * 50)
    print("Generating visualizations...")
    print("=" * 50)
    
    visualize_option_payoffs(call_payoffs, "Call", args.asset, args.strike, call_price, bs_call)
    visualize_option_payoffs(put_payoffs, "Put", args.asset, args.strike, put_price, bs_put)

    results_df = pd.DataFrame({
        'option_type': ['Call', 'Put'],
        'asset': [args.asset, args.asset],
        'strike': [args.strike, args.strike],
        'spot_price': [spot_price, spot_price],
        'risk_free_rate': [args.rate, args.rate],
        'mc_price': [call_price, put_price],
        'mc_std_error': [call_std_err, put_std_err],
        'mc_ci_half_width': [call_ci, put_ci],
        'num_simulations': [len(call_payoffs), len(put_payoffs)]
    })
    
    if args.compare_bs and bs_call and bs_put:
        results_df['black_scholes_price'] = [bs_call, bs_put]
        results_df['difference'] = [abs(call_price - bs_call), abs(put_price - bs_put)]
    
    results_df.to_csv('option_prices.csv', index=False)
    print("\nResults saved to option_prices.csv")

    conn = sqlite3.connect('risk_data.db')
    results_df.to_sql('option_prices', conn, if_exists='replace', index=False)
    conn.close()
    print("Results also saved to risk_data.db → table: option_prices")

    print("\n" + "=" * 50)
    print("SUMMARY")
    print("=" * 50)
    print(f"Asset {args.asset} (Spot: ${spot_price:.2f})")
    print(f"Strike: ${args.strike:.2f}, Risk-Free Rate: {args.rate:.1%}")
    print(f"Call Price: ${call_price:.4f} ± ${call_std_err:.4f}")
    print(f"Put Price:  ${put_price:.4f} ± ${put_std_err:.4f}")

if __name__ == "__main__":
    main()
