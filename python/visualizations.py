"""Visualization module for backtest results."""

import matplotlib.pyplot as plt
import numpy as np
from typing import Dict
from advanced_backtest import StrategyResults


def plot_backtest_results(results: Dict[str, StrategyResults], title: str = "Strategy Backtest Results"):
    """Create comprehensive visualization of backtest results."""

    strategies = list(results.keys())
    num_strategies = len(strategies)

    fig = plt.figure(figsize=(20, 12))

    # 1. Equity Curves
    ax1 = plt.subplot(2, 3, 1)
    for strategy_name, perf in results.items():
        if perf.equity_curve:
            ax1.plot(perf.equity_curve, label=strategy_name, linewidth=2)
    ax1.set_title("Equity Curves", fontsize=14, fontweight='bold')
    ax1.set_xlabel("Hours")
    ax1.set_ylabel("Account Value (€)")
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'€{x/1e6:.0f}M'))

    # 2. Price History
    ax2 = plt.subplot(2, 3, 2)
    for strategy_name, perf in results.items():
        if perf.price_history and len(perf.price_history) > 0:
            ax2.plot(perf.price_history, label=strategy_name, linewidth=1, alpha=0.7)
    ax2.set_title("Market Price History", fontsize=14, fontweight='bold')
    ax2.set_xlabel("Hours")
    ax2.set_ylabel("Price (€/MWh)")
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    # 3. Win Rate Comparison
    ax3 = plt.subplot(2, 3, 3)
    win_rates = [results[s].win_rate * 100 for s in strategies]
    colors = ['green' if wr > 50 else 'red' for wr in win_rates]
    ax3.bar(range(len(strategies)), win_rates, color=colors, alpha=0.7)
    ax3.axhline(y=50, color='black', linestyle='--', linewidth=1, label='50% baseline')
    ax3.set_ylabel("Win Rate (%)")
    ax3.set_title("Win Rate by Strategy", fontsize=14, fontweight='bold')
    ax3.set_xticks(range(len(strategies)))
    ax3.set_xticklabels(strategies, rotation=45, ha='right')
    ax3.grid(True, alpha=0.3, axis='y')
    ax3.legend()

    # 4. Total Return
    ax4 = plt.subplot(2, 3, 4)
    returns = [results[s].total_return * 100 for s in strategies]
    colors = ['green' if r > 0 else 'red' for r in returns]
    ax4.bar(range(len(strategies)), returns, color=colors, alpha=0.7)
    ax4.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    ax4.set_ylabel("Total Return (%)")
    ax4.set_title("Total Return by Strategy", fontsize=14, fontweight='bold')
    ax4.set_xticks(range(len(strategies)))
    ax4.set_xticklabels(strategies, rotation=45, ha='right')
    ax4.grid(True, alpha=0.3, axis='y')

    # 5. Sharpe Ratio
    ax5 = plt.subplot(2, 3, 5)
    sharpes = [results[s].sharpe_ratio for s in strategies]
    colors = ['green' if s > 1 else 'orange' if s > 0 else 'red' for s in sharpes]
    ax5.bar(range(len(strategies)), sharpes, color=colors, alpha=0.7)
    ax5.axhline(y=1, color='black', linestyle='--', linewidth=1, label='Good (>1.0)')
    ax5.set_ylabel("Sharpe Ratio")
    ax5.set_title("Risk-Adjusted Returns (Sharpe)", fontsize=14, fontweight='bold')
    ax5.set_xticks(range(len(strategies)))
    ax5.set_xticklabels(strategies, rotation=45, ha='right')
    ax5.grid(True, alpha=0.3, axis='y')
    ax5.legend()

    # 6. Max Drawdown
    ax6 = plt.subplot(2, 3, 6)
    maxdds = [results[s].max_drawdown * 100 for s in strategies]
    colors = ['green' if abs(dd) < 50 else 'orange' if abs(dd) < 100 else 'red' for dd in maxdds]
    ax6.bar(range(len(strategies)), maxdds, color=colors, alpha=0.7)
    ax6.set_ylabel("Max Drawdown (%)")
    ax6.set_title("Risk: Max Drawdown", fontsize=14, fontweight='bold')
    ax6.set_xticks(range(len(strategies)))
    ax6.set_xticklabels(strategies, rotation=45, ha='right')
    ax6.grid(True, alpha=0.3, axis='y')

    plt.suptitle(title, fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    return fig


def plot_strategy_comparison_table(results: Dict[str, StrategyResults]):
    """Create a detailed comparison table."""

    fig, ax = plt.subplots(figsize=(16, 8))
    ax.axis('tight')
    ax.axis('off')

    # Prepare data
    data = []
    for strategy_name in sorted(results.keys()):
        perf = results[strategy_name]
        data.append([
            strategy_name,
            f"{perf.total_trades}",
            f"{perf.total_volume:,.0f}",
            f"{perf.win_rate:.1%}",
            f"€{perf.realized_pnl:,.0f}",
            f"€{perf.unrealized_pnl:,.0f}",
            f"€{perf.net_pnl:,.0f}",
            f"{perf.total_return:.2%}",
            f"{perf.sharpe_ratio:.2f}",
            f"{perf.max_drawdown:.2%}",
        ])

    columns = [
        'Strategy',
        'Trades',
        'Volume (MW)',
        'Win Rate',
        'Realized PnL',
        'Unrealized PnL',
        'Net PnL',
        'Total Return',
        'Sharpe',
        'Max DD'
    ]

    table = ax.table(
        cellText=data,
        colLabels=columns,
        cellLoc='center',
        loc='center',
        colWidths=[0.15, 0.08, 0.12, 0.10, 0.14, 0.14, 0.14, 0.10, 0.08, 0.10]
    )

    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 2.5)

    # Style header
    for i in range(len(columns)):
        table[(0, i)].set_facecolor('#4CAF50')
        table[(0, i)].set_text_props(weight='bold', color='white')

    # Alternate row colors
    for i in range(1, len(data) + 1):
        for j in range(len(columns)):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#f0f0f0')
            else:
                table[(i, j)].set_facecolor('#ffffff')

    plt.title('Strategy Comparison Table', fontsize=16, fontweight='bold', pad=20)

    return fig


def plot_drawdown_analysis(results: Dict[str, StrategyResults]):
    """Plot drawdown analysis for each strategy."""

    num_strategies = len(results)
    cols = 3
    rows = (num_strategies + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(18, 4 * rows))
    if rows == 1:
        axes = axes.reshape(1, -1)

    for idx, (strategy_name, perf) in enumerate(sorted(results.items())):
        row = idx // cols
        col = idx % cols
        ax = axes[row, col]

        if perf.equity_curve and len(perf.equity_curve) > 0:
            equity = np.array(perf.equity_curve)
            running_max = np.maximum.accumulate(equity)
            drawdown = (equity - running_max) / running_max * 100

            ax.fill_between(range(len(drawdown)), drawdown, 0, color='red', alpha=0.3)
            ax.plot(drawdown, color='darkred', linewidth=1.5)
            ax.set_title(f'{strategy_name} - Drawdown', fontweight='bold')
            ax.set_xlabel('Hours')
            ax.set_ylabel('Drawdown (%)')
            ax.grid(True, alpha=0.3)
            ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

    # Hide unused subplots
    for idx in range(num_strategies, rows * cols):
        row = idx // cols
        col = idx % cols
        axes[row, col].axis('off')

    plt.suptitle('Drawdown Analysis by Strategy', fontsize=16, fontweight='bold')
    plt.tight_layout()

    return fig


if __name__ == "__main__":
    # Example usage - run backtest first
    print("Run advanced_backtest.py first to generate results")
