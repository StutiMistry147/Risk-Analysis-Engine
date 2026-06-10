import pandas as pd
import matplotlib.pyplot as plt
import sqlite3
import numpy as np
from scipy import stats

# ── 1. Load CSV (now with 3 asset columns) ───────────────────────────────────
df = pd.read_csv('sim_outcomes.csv')
print(f"Loaded {len(df)} simulation outcomes for {len(df.columns)} assets")

# ── 2. Persist to SQLite ─────────────────────────────────────────────────────
conn = sqlite3.connect('risk_data.db')
df.to_sql('outcomes', conn, if_exists='replace', index=False)
print("Data written to risk_data.db → table: outcomes")

# ── 3. SQL-level descriptive stats for each asset ───────────────────────────
cursor = conn.execute("""
    SELECT 
        AVG(asset1), MIN(asset1), MAX(asset1),
        AVG(asset2), MIN(asset2), MAX(asset2),
        AVG(asset3), MIN(asset3), MAX(asset3)
    FROM outcomes
""")
stats_sql = cursor.fetchone()

print(f"\n── SQL Query Results ──────────────────────────────")
print(f"Asset 1 - Avg: ${stats_sql[0]:.2f}, Min: ${stats_sql[1]:.2f}, Max: ${stats_sql[2]:.2f}")
print(f"Asset 2 - Avg: ${stats_sql[3]:.2f}, Min: ${stats_sql[4]:.2f}, Max: ${stats_sql[5]:.2f}")
print(f"Asset 3 - Avg: ${stats_sql[6]:.2f}, Min: ${stats_sql[7]:.2f}, Max: ${stats_sql[8]:.2f}")

conn.close()

# ── 4. Portfolio Calculation ─────────────────────────────────────────────────
initial_prices = {'asset1': 100.0, 'asset2': 150.0, 'asset3': 75.0}
initial_investment = 100.0
initial_portfolio = initial_investment

# Equal-weighted portfolio (1/3 each)
df['portfolio'] = (df['asset1'] + df['asset2'] + df['asset3']) / 3

# Calculate returns correctly using initial prices
for asset in ['asset1', 'asset2', 'asset3']:
    df[f'{asset}_return'] = (df[asset] - initial_prices[asset]) / initial_prices[asset]

df['portfolio_return'] = (df['portfolio'] - initial_portfolio) / initial_portfolio

# ── 5. Risk Metrics on Portfolio ─────────────────────────────────────────────
var_95 = df['portfolio'].quantile(0.05)
potential_loss = initial_portfolio - var_95

cvar_95 = df[df['portfolio'] <= var_95]['portfolio'].mean()
expected_shortfall = initial_portfolio - cvar_95

# Corrected Sharpe ratio calculation
risk_free_rate = 0.03  # 3% annual risk-free rate
expected_return = df['portfolio_return'].mean()
portfolio_volatility = df['portfolio_return'].std()
sharpe_ratio = (expected_return - risk_free_rate) / portfolio_volatility if portfolio_volatility > 0 else 0

print(f"\n── Portfolio Risk Metrics (Equal-Weighted) ───────────────────")
print(f"  95% Confidence Portfolio Level : ${var_95:.2f}")
print(f"  Value at Risk (VaR-95)          : ${potential_loss:.2f}")
print(f"  CVaR / Expected Shortfall       : ${expected_shortfall:.2f}")

print(f"\n── Portfolio Return Statistics ───────────────────────────────")
print(f"  Expected Return (1-year): {expected_return:.2%}")
print(f"  Portfolio Volatility: {portfolio_volatility:.2%}")
print(f"  Sharpe Ratio (r_f = {risk_free_rate:.1%}): {sharpe_ratio:.2f}")

# Additional metrics
print(f"\n  Portfolio Mean Value: ${df['portfolio'].mean():.2f}")
print(f"  Portfolio Std Value: ${df['portfolio'].std():.2f}")
print(f"  Probability of Loss: {(df['portfolio_return'] < 0).mean():.2%}")

# ── 6. Correlation Analysis (Fixed: use returns, not prices) ─────────────────
# Calculate correlation on returns to remove scale effects
correlation_matrix_returns = df[['asset1_return', 'asset2_return', 'asset3_return']].corr()
print(f"\n── Asset Correlation Matrix (on returns) ────────────────────")
print(correlation_matrix_returns.round(3))

# Also show why price correlation is misleading
correlation_matrix_prices = df[['asset1', 'asset2', 'asset3']].corr()
print(f"\n── Asset Correlation Matrix (on prices - MISLEADING) ─────────")
print(correlation_matrix_prices.round(3))
print("Note: Price correlation is inflated due to different starting points!")

# Diversification benefit
avg_asset_vol = df[['asset1_return', 'asset2_return', 'asset3_return']].std().mean()
diversification_ratio = avg_asset_vol / portfolio_volatility
print(f"\n── Diversification Analysis ───────────────────────────────")
print(f"  Average Single Asset Volatility: {avg_asset_vol:.2%}")
print(f"  Portfolio Volatility: {portfolio_volatility:.2%}")
print(f"  Diversification Ratio: {diversification_ratio:.2f}")

# ── 7. Asset Performance Summary ─────────────────────────────────────────────
print(f"\n── Individual Asset Performance ───────────────────────────")
for asset in ['asset1', 'asset2', 'asset3']:
    print(f"{asset}:")
    print(f"  Mean Return: {df[f'{asset}_return'].mean():.2%}")
    print(f"  Volatility: {df[f'{asset}_return'].std():.2%}")
    print(f"  Sharpe: {(df[f'{asset}_return'].mean() - risk_free_rate) / df[f'{asset}_return'].std():.2f}")

# ── 8. Plots ─────────────────────────────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(15, 10))

# Plot 1: Portfolio value distribution with VaR/CVaR
ax1 = axes[0, 0]
ax1.hist(df['portfolio'], bins=100, color='lightblue', 
         edgecolor='black', alpha=0.85, density=True, label='Portfolio Values')
ax1.axvline(var_95, color='red', linestyle='dashed', linewidth=2,
            label=f'VaR 95%: ${var_95:.2f}')
ax1.axvline(cvar_95, color='darkred', linestyle='dotted', linewidth=2,
            label=f'CVaR 95%: ${cvar_95:.2f}')
ax1.axvline(initial_portfolio, color='green', linestyle='solid', linewidth=1.5,
            label=f'Initial: ${initial_portfolio:.2f}')
ax1.set_title("Portfolio Distribution — Equal Weighted", fontsize=12, fontweight='bold')
ax1.set_xlabel("Portfolio Value ($)", fontsize=10)
ax1.set_ylabel("Density", fontsize=10)
ax1.legend(fontsize=9)
ax1.grid(True, alpha=0.3)

# Plot 2: Individual asset returns distributions
ax2 = axes[0, 1]
colors = ['blue', 'orange', 'green']
for i, asset in enumerate(['asset1', 'asset2', 'asset3']):
    ax2.hist(df[f'{asset}_return'], bins=100, alpha=0.5, 
             label=f'{asset} (μ={df[f"{asset}_return"].mean():.1%})', 
             density=True, color=colors[i])
ax2.set_title("Individual Asset Return Distributions", fontsize=12, fontweight='bold')
ax2.set_xlabel("Return", fontsize=10)
ax2.set_ylabel("Density", fontsize=10)
ax2.legend(fontsize=9)
ax2.grid(True, alpha=0.3)

# Plot 3: Correlation heatmap (on returns)
ax3 = axes[1, 0]
im = ax3.imshow(correlation_matrix_returns, cmap='coolwarm', vmin=-1, vmax=1)
ax3.set_xticks(range(len(correlation_matrix_returns.columns)))
ax3.set_yticks(range(len(correlation_matrix_returns.columns)))
ax3.set_xticklabels(['Asset 1', 'Asset 2', 'Asset 3'])
ax3.set_yticklabels(['Asset 1', 'Asset 2', 'Asset 3'])
plt.colorbar(im, ax=ax3, label='Correlation')
ax3.set_title("Asset Correlation Matrix (on returns)", fontsize=12, fontweight='bold')

# Add correlation values in cells
for i in range(len(correlation_matrix_returns)):
    for j in range(len(correlation_matrix_returns)):
        text = ax3.text(j, i, f'{correlation_matrix_returns.iloc[i, j]:.2f}',
                       ha="center", va="center", 
                       color="black" if abs(correlation_matrix_returns.iloc[i, j]) < 0.7 else "white", 
                       fontsize=9, fontweight='bold')

# Plot 4: Portfolio returns vs. normal distribution
ax4 = axes[1, 1]
# Histogram of returns
ax4.hist(df['portfolio_return'], bins=100, density=True, alpha=0.7, 
         color='lightblue', edgecolor='black', label='Portfolio Returns')
# Overlay normal distribution
x = np.linspace(df['portfolio_return'].min(), df['portfolio_return'].max(), 100)
mu, std = stats.norm.fit(df['portfolio_return'])
pdf = stats.norm.pdf(x, mu, std)
ax4.plot(x, pdf, 'r-', linewidth=2, label=f'Normal (μ={mu:.2%}, σ={std:.2%})')
ax4.set_title("Portfolio Returns Distribution", fontsize=12, fontweight='bold')
ax4.set_xlabel("Return", fontsize=10)
ax4.set_ylabel("Density", fontsize=10)
ax4.legend(fontsize=9)
ax4.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('risk_distribution.png', dpi=150)
plt.show()

print("\nPlot saved → risk_distribution.png")

# ── 9. Export Portfolio Data ─────────────────────────────────────────────────
df[['asset1', 'asset2', 'asset3', 'portfolio', 'portfolio_return',
    'asset1_return', 'asset2_return', 'asset3_return']].to_csv('portfolio_analysis.csv', index=False)
print("Portfolio analysis data saved → portfolio_analysis.csv")
