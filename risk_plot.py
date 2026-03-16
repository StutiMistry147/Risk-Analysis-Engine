import pandas as pd
import matplotlib.pyplot as plt
import sqlite3

# ── 1. Load CSV ───────────────────────────────────────────────────────────────
df = pd.read_csv('sim_outcomes.csv')

# ── 2. Persist to SQLite (actually used, not just imported) ───────────────────
conn = sqlite3.connect('risk_data.db')
df.to_sql('outcomes', conn, if_exists='replace', index=False)
print("Data written to risk_data.db → table: outcomes")

# ── 3. SQL-level descriptive stats ───────────────────────────────────────────
cursor = conn.execute(
    "SELECT AVG(final_price), MIN(final_price), MAX(final_price) FROM outcomes"
)
avg_price, min_price, max_price = cursor.fetchone()
print(f"\n── SQL Query Results ──────────────────────────────")
print(f"  Average Final Price : ${avg_price:.2f}")
print(f"  Min Final Price     : ${min_price:.2f}")
print(f"  Max Final Price     : ${max_price:.2f}")
conn.close()

# ── 4. Risk Metrics ───────────────────────────────────────────────────────────
initial_investment = 100.0

# Value at Risk (VaR) — worst 5 % outcome
var_95           = df['final_price'].quantile(0.05)
potential_loss   = initial_investment - var_95

# Conditional VaR (CVaR / Expected Shortfall) — mean of the worst 5 %
cvar_95          = df[df['final_price'] <= var_95]['final_price'].mean()
expected_shortfall = initial_investment - cvar_95

print(f"\n── Risk Metrics ───────────────────────────────────")
print(f"  95 % Confidence Price Level : ${var_95:.2f}")
print(f"  Value at Risk (VaR-95)      : ${potential_loss:.2f}")
print(f"  CVaR / Expected Shortfall   : ${expected_shortfall:.2f}")

# ── 5. Plot ───────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 6))

ax.hist(df['final_price'], bins=100, color='skyblue',
        edgecolor='black', alpha=0.85, label='Simulated Prices')

ax.axvline(var_95, color='red', linestyle='dashed', linewidth=2,
           label=f'VaR 95%: ${var_95:.2f}  (loss: ${potential_loss:.2f})')

ax.axvline(cvar_95, color='darkred', linestyle='dotted', linewidth=2,
           label=f'CVaR 95%: ${cvar_95:.2f}  (ES: ${expected_shortfall:.2f})')

ax.set_title("Monte Carlo Price Distribution — 100,000 Simulated Paths",
             fontsize=13, fontweight='bold')
ax.set_xlabel("Final Stock Price ($)", fontsize=11)
ax.set_ylabel("Frequency", fontsize=11)
ax.legend(fontsize=10)
plt.tight_layout()
plt.savefig('risk_distribution.png', dpi=150)
plt.show()
print("\nPlot saved → risk_distribution.png")
