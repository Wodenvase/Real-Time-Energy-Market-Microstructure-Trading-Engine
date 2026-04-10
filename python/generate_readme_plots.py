"""Create optimized smaller plots for README documentation."""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from advanced_backtest import (
    MeanReversionStrategy,
    VolumeWeightedStrategy,
    MomentumStrategy,
    GridTradingStrategy,
    VolatilityStrategy,
    AdvancedBacktester,
)
from energy_simulator import EnergyMarketSimulator, MarketConfig


def generate_readme_plots():
    """Generate smaller optimized plots for README."""

    print("Generating optimized README plots...")

    # Quick backtest (30 days for faster generation)
    config = MarketConfig(mean_price=50.0, volatility=0.40, mean_reversion_speed=0.15, jump_intensity=8)
    simulator = EnergyMarketSimulator(config, seed=42)

    strategies = [
        MeanReversionStrategy(lookback=48, threshold=0.8),
        VolumeWeightedStrategy(),
        MomentumStrategy(lookback=12),
        GridTradingStrategy(),
        VolatilityStrategy(),
    ]

    backtester = AdvancedBacktester(simulator, strategies)
    results = backtester.run(num_hours=24 * 30)  # 30 days

    # Plot 1: Simple performance comparison
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle('Energy Trading Strategies - 30 Day Backtest', fontsize=14, fontweight='bold')

    # PnL comparison
    strategies_list = sorted(results.keys())
    pnls = [results[s].net_pnl for s in strategies_list]
    colors = ['green' if p > 0 else 'red' for p in pnls]

    axes[0].bar(range(len(strategies_list)), pnls, color=colors, alpha=0.7, edgecolor='black')
    axes[0].set_ylabel('Net PnL (€)')
    axes[0].set_title('Profitable Strategies')
    axes[0].set_xticks(range(len(strategies_list)))
    axes[0].set_xticklabels(strategies_list, rotation=45, ha='right', fontsize=9)
    axes[0].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    axes[0].grid(True, alpha=0.3, axis='y')
    axes[0].yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'€{x/1e3:.0f}K'))

    # Sharpe ratio comparison
    sharpes = [results[s].sharpe_ratio for s in strategies_list]
    colors = ['green' if s > 1 else 'orange' if s > 0 else 'red' for s in sharpes]

    axes[1].bar(range(len(strategies_list)), sharpes, color=colors, alpha=0.7, edgecolor='black')
    axes[1].axhline(y=1, color='blue', linestyle='--', linewidth=1.5, label='Good (>1.0)')
    axes[1].set_ylabel('Sharpe Ratio')
    axes[1].set_title('Risk-Adjusted Returns')
    axes[1].set_xticks(range(len(strategies_list)))
    axes[1].set_xticklabels(strategies_list, rotation=45, ha='right', fontsize=9)
    axes[1].grid(True, alpha=0.3, axis='y')
    axes[1].legend()

    plt.tight_layout()
    plt.savefig('backtest_results/README_performance.png', dpi=100, bbox_inches='tight')
    plt.close()

    # Plot 2: Equity curves (all strategies)
    fig, ax = plt.subplots(figsize=(12, 6))

    for strategy_name in sorted(results.keys()):
        perf = results[strategy_name]
        if perf.equity_curve:
            ax.plot(perf.equity_curve, label=strategy_name, linewidth=2, marker='', alpha=0.8)

    ax.set_title('Equity Curve Comparison - All Strategies', fontsize=13, fontweight='bold')
    ax.set_xlabel('Hours')
    ax.set_ylabel('Account Value (€)')
    ax.legend(loc='best', fontsize=10)
    ax.grid(True, alpha=0.3)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'€{x/1e6:.1f}M'))

    plt.tight_layout()
    plt.savefig('backtest_results/README_equity_curves.png', dpi=100, bbox_inches='tight')
    plt.close()

    # Plot 3: Summary metrics table
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.axis('tight')
    ax.axis('off')

    data = []
    for strategy_name in sorted(results.keys()):
        perf = results[strategy_name]
        data.append([
            strategy_name,
            f"{perf.total_trades}",
            f"{perf.win_rate:.1%}",
            f"€{perf.net_pnl:,.0f}",
            f"{perf.total_return:.1%}",
            f"{perf.sharpe_ratio:.2f}",
        ])

    columns = ['Strategy', 'Trades', 'Win %', 'Net PnL', 'Return', 'Sharpe']

    table = ax.table(
        cellText=data,
        colLabels=columns,
        cellLoc='center',
        loc='center',
        colWidths=[0.25, 0.12, 0.12, 0.18, 0.13, 0.12]
    )

    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 2.2)

    for i in range(len(columns)):
        table[(0, i)].set_facecolor('#4CAF50')
        table[(0, i)].set_text_props(weight='bold', color='white')

    for i in range(1, len(data) + 1):
        for j in range(len(columns)):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#f0f0f0')

    plt.title('Strategy Performance Summary', fontsize=13, fontweight='bold', pad=20)
    plt.savefig('backtest_results/README_summary.png', dpi=100, bbox_inches='tight')
    plt.close()

    print("✓ Optimized README plots generated:")
    print("  - backtest_results/README_performance.png")
    print("  - backtest_results/README_equity_curves.png")
    print("  - backtest_results/README_summary.png")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, '/Users/dipanta/EnergyTradingEngine')
    generate_readme_plots()
