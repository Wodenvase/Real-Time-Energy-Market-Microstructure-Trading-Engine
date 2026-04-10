#!/usr/bin/env python3
"""Run comprehensive backtests and generate visualizations."""

import sys
import os
import matplotlib.pyplot as plt
import numpy as np

import energy_engine as ee
from energy_simulator import EnergyMarketSimulator, MarketConfig
from advanced_backtest import (
    MeanReversionStrategy,
    VolumeWeightedStrategy,
    MomentumStrategy,
    GridTradingStrategy,
    VolatilityStrategy,
    AdvancedBacktester,
)
from visualizations import (
    plot_backtest_results,
    plot_strategy_comparison_table,
    plot_drawdown_analysis,
)


def run_full_backtest(num_days: int = 30):
    """Run full backtest and generate visualizations."""

    print("\n" + "="*70)
    print(f"ENERGY TRADING ENGINE - COMPREHENSIVE BACKTEST ({num_days} DAYS)")
    print("="*70)

    # Configure market with realistic parameters
    config = MarketConfig(
        mean_price=50.0,
        volatility=0.40,
        mean_reversion_speed=0.15,
        jump_intensity=8,
    )

    simulator = EnergyMarketSimulator(config, seed=42)

    # Create strategies
    strategies = [
        MeanReversionStrategy(lookback=48, threshold=0.8),
        VolumeWeightedStrategy(),
        MomentumStrategy(lookback=12),
        GridTradingStrategy(),
        VolatilityStrategy(),
    ]

    # Run backtest
    backtester = AdvancedBacktester(simulator, strategies)
    results = backtester.run(num_hours=24 * num_days)

    # Print results
    print("\n" + "="*70)
    print(f"BACKTEST RESULTS - {num_days} DAY PERIOD")
    print("="*70)

    summary_data = []
    for strategy_name, perf in sorted(results.items()):
        perf.print_summary()
        summary_data.append({
            'Strategy': strategy_name,
            'Trades': perf.total_trades,
            'Win Rate': f"{perf.win_rate:.1%}",
            'PnL': f"€{perf.net_pnl:,.0f}",
            'Return': f"{perf.total_return:.2%}",
            'Sharpe': f"{perf.sharpe_ratio:.2f}",
            'Max DD': f"{perf.max_drawdown:.2%}"
        })

    print("\n" + "="*70)
    print("STRATEGY COMPARISON")
    print("="*70)
    print(f"{'Strategy':<25} {'Trades':<8} {'Win%':<8} {'PnL':<18} {'Return':<12} {'Sharpe':<8} {'MaxDD':<10}")
    print("-" * 100)
    for data in summary_data:
        print(f"{data['Strategy']:<25} {data['Trades']:<8} {data['Win Rate']:<8} "
              f"{data['PnL']:<18} {data['Return']:<12} {data['Sharpe']:<8} {data['Max DD']:<10}")

    # Generate visualizations
    print("\n" + "="*70)
    print("GENERATING VISUALIZATIONS")
    print("="*70)

    output_dir = "backtest_results"
    os.makedirs(output_dir, exist_ok=True)

    # Plot 1: Comprehensive results
    print("  - Creating strategy backtest plot...")
    fig1 = plot_backtest_results(results, title=f"Energy Trading Strategies - {num_days} Day Backtest")
    fig1.savefig(f"{output_dir}/01_strategy_comparison.png", dpi=150, bbox_inches='tight')
    plt.close(fig1)

    # Plot 2: Comparison table
    print("  - Creating comparison table...")
    fig2 = plot_strategy_comparison_table(results)
    fig2.savefig(f"{output_dir}/02_comparison_table.png", dpi=150, bbox_inches='tight')
    plt.close(fig2)

    # Plot 3: Drawdown analysis
    print("  - Creating drawdown analysis...")
    fig3 = plot_drawdown_analysis(results)
    fig3.savefig(f"{output_dir}/03_drawdown_analysis.png", dpi=150, bbox_inches='tight')
    plt.close(fig3)

    # Plot 4: Price histogram and returns distribution
    fig4, axes = plt.subplots(2, 3, figsize=(18, 8))
    fig4.suptitle("Price and Returns Distribution", fontsize=16, fontweight='bold')

    for idx, (strategy_name, perf) in enumerate(sorted(results.items())):
        row = idx // 3
        col = idx % 3
        ax = axes[row, col]

        if perf.hourly_pnl:
            hourly_returns = np.array(perf.hourly_pnl)
            ax.hist(hourly_returns, bins=40, color='steelblue', alpha=0.7, edgecolor='black')
            ax.axvline(np.mean(hourly_returns), color='red', linestyle='--', linewidth=2, label=f'Mean: €{np.mean(hourly_returns):.0f}')
            ax.set_title(f'{strategy_name}', fontweight='bold')
            ax.set_xlabel('Hourly PnL (€)')
            ax.set_ylabel('Frequency')
            ax.legend()
            ax.grid(True, alpha=0.3)

    plt.tight_layout()
    fig4.savefig(f"{output_dir}/04_returns_distribution.png", dpi=150, bbox_inches='tight')
    plt.close(fig4)

    print(f"\n✓ Visualizations saved to: {output_dir}/")
    print(f"  - 01_strategy_comparison.png")
    print(f"  - 02_comparison_table.png")
    print(f"  - 03_drawdown_analysis.png")
    print(f"  - 04_returns_distribution.png")

    print("\n✓ Backtest complete!")

    return results


if __name__ == "__main__":
    # Parse arguments
    num_days = 90
    if len(sys.argv) > 1:
        try:
            num_days = int(sys.argv[1])
        except ValueError:
            print(f"Usage: python3 run_backtest.py [num_days]")
            sys.exit(1)

    results = run_full_backtest(num_days=num_days)
