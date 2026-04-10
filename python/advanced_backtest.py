"""
Advanced backtester with multiple trading strategies and proper PnL tracking.
"""

import sys
import numpy as np
import matplotlib.pyplot as plt
from dataclasses import dataclass, field
from typing import List, Dict, Tuple
from abc import ABC, abstractmethod
from collections import defaultdict

import energy_engine as ee
from energy_simulator import EnergyMarketSimulator, MarketConfig, MarketState


@dataclass
class Position:
    """Track position in a commodity."""
    quantity: float = 0.0
    cost_basis: float = 0.0
    num_shares: int = 0

    def average_price(self) -> float:
        if self.num_shares == 0:
            return 0.0
        return self.cost_basis / self.num_shares

    def unrealized_pnl(self, current_price: float) -> float:
        if self.quantity == 0:
            return 0.0
        return self.quantity * (current_price - self.average_price())


@dataclass
class TradeExecution:
    """Record of executed trade."""
    hour: int
    side: str
    price: float
    quantity: float
    timestamp: int
    pnl: float = 0.0


@dataclass
class StrategyResults:
    """Performance metrics for a strategy."""
    name: str
    total_trades: int = 0
    total_volume: float = 0.0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    net_pnl: float = 0.0
    cash: float = 0.0

    total_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0

    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0

    equity_curve: List[float] = field(default_factory=list)
    trade_executions: List[TradeExecution] = field(default_factory=list)
    price_history: List[float] = field(default_factory=list)
    hourly_pnl: List[float] = field(default_factory=list)

    def print_summary(self):
        print(f"\n{'='*70}")
        print(f"Strategy: {self.name}")
        print(f"{'='*70}")
        print(f"Total trades:          {self.total_trades}")
        print(f"Total volume:          {self.total_volume:,.0f} MW")
        print(f"Winning trades:        {self.winning_trades}/{self.total_trades} ({self.win_rate:.1%})")
        print(f"\nPnL:")
        print(f"  Realized:            €{self.realized_pnl:,.2f}")
        print(f"  Unrealized:          €{self.unrealized_pnl:,.2f}")
        print(f"  Net:                 €{self.net_pnl:,.2f}")
        print(f"\nRisk-Adjusted Returns:")
        print(f"  Total return:        {self.total_return:.2%}")
        print(f"  Sharpe ratio:        {self.sharpe_ratio:.2f}")
        print(f"  Max drawdown:        {self.max_drawdown:.2%}")
        print(f"{'='*70}")


class TradingStrategy(ABC):
    """Base class for trading strategies."""

    def __init__(self, name: str, initial_position: float = 0.0):
        self.name = name
        self.position = Position(quantity=initial_position)
        self.trade_history: List[TradeExecution] = []
        self.price_history: List[float] = []

    @abstractmethod
    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        """Generate buy and sell orders. Returns (buy_orders, sell_orders)."""
        pass

    def execute_trade(self, side: str, price: float, quantity: float,
                     hour: int) -> float:
        """Execute a trade and update position. Returns realized PnL."""
        realized_pnl = 0.0

        if side == "BUY":
            # Add to position (accumulate cost basis)
            self.position.cost_basis += price * quantity
            self.position.quantity += quantity
            self.position.num_shares += 1

        else:  # SELL
            # Calculate PnL on this leg
            if self.position.quantity > quantity:
                avg_cost = self.position.cost_basis / self.position.quantity
                realized_pnl = (price - avg_cost) * quantity
                self.position.quantity -= quantity
                self.position.cost_basis -= avg_cost * quantity
            elif self.position.quantity > 0:
                # Partial close of remaining position
                avg_cost = self.position.cost_basis / self.position.quantity
                realized_pnl = (price - avg_cost) * self.position.quantity
                self.position.cost_basis = 0.0
                self.position.quantity = 0.0

        trade = TradeExecution(
            hour=hour,
            side=side,
            price=price,
            quantity=quantity,
            timestamp=ee.now_ns(),
            pnl=realized_pnl
        )
        self.trade_history.append(trade)

        return realized_pnl


class MeanReversionStrategy(TradingStrategy):
    """Buy when price drops below mean, sell when above mean."""

    def __init__(self, lookback: int = 48, threshold: float = 0.8):
        super().__init__(f"MeanReversion(LB={lookback})")
        self.lookback = lookback
        self.threshold = threshold
        self.price_window = []

    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        self.price_window.append(market_state.power_price)
        if len(self.price_window) > self.lookback:
            self.price_window.pop(0)
        self.price_history.append(market_state.power_price)

        buy_orders, sell_orders = [], []

        if len(self.price_window) >= 10:
            mean_price = np.mean(self.price_window)
            std_price = np.std(self.price_window) + 0.1  # Avoid division issues

            z_score = (market_state.power_price - mean_price) / std_price

            # Buy when z-score < -threshold (price significantly below mean)
            if z_score < -self.threshold:
                order = ee.Order(
                    order_id=1000 + int(market_state.hour),
                    side=ee.OrderSide.BUY,
                    price=market_state.power_price * 1.01,
                    quantity=200.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                buy_orders.append(order)

            # Sell when z-score > threshold (price significantly above mean)
            if z_score > self.threshold and self.position.quantity > 0:
                order = ee.Order(
                    order_id=2000 + int(market_state.hour),
                    side=ee.OrderSide.SELL,
                    price=market_state.power_price * 0.99,
                    quantity=min(200.0, self.position.quantity),
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                sell_orders.append(order)

        return buy_orders, sell_orders


class VolumeWeightedStrategy(TradingStrategy):
    """Trade based on demand shocks."""

    def __init__(self):
        super().__init__("DemandTrading")
        self.demand_history = []

    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        self.price_history.append(market_state.power_price)
        self.demand_history.append(market_state.demand)

        buy_orders, sell_orders = [], []

        if len(self.demand_history) >= 10:
            avg_demand = np.mean(self.demand_history[-10:])

            # High demand relative to average -> expect high prices -> sell forward
            if market_state.demand > avg_demand * 1.15 and self.position.quantity > 0:
                order = ee.Order(
                    order_id=3000 + int(market_state.hour),
                    side=ee.OrderSide.SELL,
                    price=market_state.power_price * 1.01,
                    quantity=min(150.0, self.position.quantity),
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                sell_orders.append(order)

            # Low demand relative to average -> expect low prices -> buy
            elif market_state.demand < avg_demand * 0.85 and self.position.quantity < 400:
                order = ee.Order(
                    order_id=3100 + int(market_state.hour),
                    side=ee.OrderSide.BUY,
                    price=market_state.power_price * 0.99,
                    quantity=150.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                buy_orders.append(order)

        return buy_orders, sell_orders


class MomentumStrategy(TradingStrategy):
    """Trade based on price momentum."""

    def __init__(self, lookback: int = 12):
        super().__init__(f"Momentum(LB={lookback})")
        self.lookback = lookback
        self.price_window = []

    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        self.price_window.append(market_state.power_price)
        if len(self.price_window) > self.lookback:
            self.price_window.pop(0)
        self.price_history.append(market_state.power_price)

        buy_orders, sell_orders = [], []

        if len(self.price_window) >= 6:
            # Calculate momentum (recent return relative to older price)
            recent_avg = np.mean(self.price_window[-3:])
            older_avg = np.mean(self.price_window[:3]) if len(self.price_window) >= 3 else recent_avg
            momentum = (recent_avg - older_avg) / (older_avg + 0.1)

            # Positive momentum -> buy
            if momentum > 0.03 and self.position.quantity < 300:
                order = ee.Order(
                    order_id=4000 + int(market_state.hour),
                    side=ee.OrderSide.BUY,
                    price=market_state.power_price * 1.005,
                    quantity=100.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                buy_orders.append(order)

            # Negative momentum -> sell
            elif momentum < -0.03 and self.position.quantity > 0:
                order = ee.Order(
                    order_id=4100 + int(market_state.hour),
                    side=ee.OrderSide.SELL,
                    price=market_state.power_price * 0.995,
                    quantity=min(100.0, self.position.quantity),
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                sell_orders.append(order)

        return buy_orders, sell_orders


class GridTradingStrategy(TradingStrategy):
    """Buy when price is low, sell when price is high."""

    def __init__(self):
        super().__init__("GridTrading")
        self.price_history_internal = []

    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        self.price_history.append(market_state.power_price)
        self.price_history_internal.append(market_state.power_price)

        buy_orders, sell_orders = [], []

        if len(self.price_history_internal) >= 24:
            # Use 24-hour window for support/resistance
            window = self.price_history_internal[-24:]
            low = np.percentile(window, 25)
            high = np.percentile(window, 75)

            # Buy near support level
            if market_state.power_price < low + 5 and self.position.quantity < 500:
                order = ee.Order(
                    order_id=5000 + int(market_state.hour),
                    side=ee.OrderSide.BUY,
                    price=market_state.power_price + 1.0,
                    quantity=200.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                buy_orders.append(order)

            # Sell near resistance level
            if market_state.power_price > high - 5 and self.position.quantity > 0:
                order = ee.Order(
                    order_id=5100 + int(market_state.hour),
                    side=ee.OrderSide.SELL,
                    price=market_state.power_price - 1.0,
                    quantity=min(200.0, self.position.quantity),
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                sell_orders.append(order)

        return buy_orders, sell_orders


class VolatilityStrategy(TradingStrategy):
    """Trade mean-reversion when volatility spikes."""

    def __init__(self):
        super().__init__("VolatilityMR")
        self.price_window = []

    def generate_orders(self, market_state: MarketState,
                       constraints=None) -> Tuple[List[ee.Order], List[ee.Order]]:
        self.price_window.append(market_state.power_price)
        if len(self.price_window) > 24:
            self.price_window.pop(0)
        self.price_history.append(market_state.power_price)

        buy_orders, sell_orders = [], []

        if len(self.price_window) >= 12:
            # Calculate volatility (std dev as % of mean)
            mean_price = np.mean(self.price_window)
            volatility = np.std(self.price_window) / (mean_price + 0.1)

            # High volatility
            if volatility > 0.25:
                # Contrarian: buy dips, sell rallies
                if market_state.power_price < np.percentile(self.price_window, 30) and \
                   self.position.quantity < 300:
                    order = ee.Order(
                        order_id=6000 + int(market_state.hour),
                        side=ee.OrderSide.BUY,
                        price=market_state.power_price,
                        quantity=150.0,
                        timestamp_ns=ee.now_ns(),
                        trader_id=self.name,
                        commodity="POWER",
                        delivery_zone=1
                    )
                    buy_orders.append(order)
                elif market_state.power_price > np.percentile(self.price_window, 70) and \
                     self.position.quantity > 0:
                    order = ee.Order(
                        order_id=6100 + int(market_state.hour),
                        side=ee.OrderSide.SELL,
                        price=market_state.power_price,
                        quantity=min(150.0, self.position.quantity),
                        timestamp_ns=ee.now_ns(),
                        trader_id=self.name,
                        commodity="POWER",
                        delivery_zone=1
                    )
                    sell_orders.append(order)

        return buy_orders, sell_orders


class AdvancedBacktester:
    """Advanced backtester with proper trade execution and PnL tracking."""

    def __init__(self, simulator: EnergyMarketSimulator,
                 strategies: List[TradingStrategy],
                 initial_cash: float = 1_000_000.0):
        self.simulator = simulator
        self.strategies = strategies
        self.initial_cash = initial_cash

    def run(self, num_hours: int) -> Dict[str, StrategyResults]:
        """Run backtest and return results."""
        print(f"\nRunning {num_hours}-hour backtest ({num_hours/24:.1f} days)...")

        states = self.simulator.run_simulation(num_hours)
        results = {}

        for strategy in self.strategies:
            results[strategy.name] = self._backtest_strategy(strategy, states)

        return results

    def _backtest_strategy(self, strategy: TradingStrategy,
                          states: List[MarketState]) -> StrategyResults:
        """Run backtest for a single strategy."""
        realized_pnl = 0.0
        hourly_pnls = []
        equity_curve = []

        for hour, state in enumerate(states):
            # Generate orders
            buy_orders, sell_orders = strategy.generate_orders(state)

            # Execute buy orders (assume filled at market price)
            for order in buy_orders:
                if order.price >= state.power_price * 0.98:  # Realistic fill condition
                    trade_pnl = strategy.execute_trade(
                        "BUY", state.power_price, order.quantity, hour
                    )
                    realized_pnl += trade_pnl

            # Execute sell orders (assume filled at market price)
            for order in sell_orders:
                if order.price <= state.power_price * 1.02:  # Realistic fill condition
                    trade_pnl = strategy.execute_trade(
                        "SELL", state.power_price, order.quantity, hour
                    )
                    realized_pnl += trade_pnl

            # Calculate hourly PnL
            unrealized = strategy.position.unrealized_pnl(state.power_price)
            total_pnl = realized_pnl + unrealized
            hourly_pnls.append(total_pnl)

            equity = self.initial_cash + total_pnl
            equity_curve.append(equity)

        # Calculate metrics
        metrics = self._calculate_metrics(
            strategy, realized_pnl, hourly_pnls, equity_curve, states
        )

        return metrics

    def _calculate_metrics(self, strategy: TradingStrategy, realized_pnl: float,
                          hourly_pnls: List[float], equity_curve: List[float],
                          states: List[MarketState]) -> StrategyResults:
        """Calculate performance metrics."""
        total_volume = sum(t.quantity for t in strategy.trade_history)
        num_trades = len(strategy.trade_history)

        # Calculate Sharpe ratio
        daily_pnls = np.array(hourly_pnls).reshape(-1, 24).sum(axis=1) if len(hourly_pnls) >= 24 else np.array(hourly_pnls)
        sharpe = 0.0
        if len(daily_pnls) > 1 and np.std(daily_pnls) > 0:
            sharpe = np.mean(daily_pnls) / np.std(daily_pnls) * np.sqrt(252)

        # Calculate max drawdown
        max_dd = 0.0
        if equity_curve:
            cumulative = np.array(equity_curve)
            running_max = np.maximum.accumulate(cumulative)
            drawdown = (cumulative - running_max) / running_max
            max_dd = np.min(drawdown)

        # Calculate win rate
        winning_trades = sum(1 for t in strategy.trade_history if t.pnl > 1e-6)
        win_rate = winning_trades / num_trades if num_trades > 0 else 0.0

        unrealized = strategy.position.unrealized_pnl(states[-1].power_price) if states else 0.0

        return StrategyResults(
            name=strategy.name,
            total_trades=num_trades,
            total_volume=total_volume,
            realized_pnl=realized_pnl,
            unrealized_pnl=unrealized,
            net_pnl=realized_pnl + unrealized,
            cash=self.initial_cash - realized_pnl,
            total_return=(realized_pnl + unrealized) / self.initial_cash,
            sharpe_ratio=sharpe,
            max_drawdown=max_dd,
            winning_trades=winning_trades,
            losing_trades=num_trades - winning_trades,
            win_rate=win_rate,
            equity_curve=equity_curve,
            trade_executions=strategy.trade_history,
            price_history=strategy.price_history,
            hourly_pnl=hourly_pnls
        )


if __name__ == "__main__":
    print("\n" + "="*70)
    print("ADVANCED ENERGY TRADING BACKTEST")
    print("="*70)

    # Configure market
    config = MarketConfig(
        mean_price=50.0,
        volatility=0.40,
        mean_reversion_speed=0.15,
        jump_intensity=8,
    )

    simulator = EnergyMarketSimulator(config, seed=42)

    # Create strategies
    strategies_list = [
        MeanReversionStrategy(lookback=48, threshold=0.8),
        VolumeWeightedStrategy(),
        MomentumStrategy(lookback=12),
        GridTradingStrategy(),
        VolatilityStrategy(),
    ]

    # Run backtest
    backtester = AdvancedBacktester(simulator, strategies_list)
    results = backtester.run(num_hours=24 * 90)  # 90 days

    # Print results
    print("\n" + "="*70)
    print("BACKTEST RESULTS - 90 DAY PERIOD")
    print("="*70)

    summary_data = []
    for strategy_name, perf in results.items():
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
    print(f"{'Strategy':<25} {'Trades':<8} {'Win%':<8} {'PnL':<15} {'Return':<10} {'Sharpe':<8} {'MaxDD':<10}")
    print("-" * 90)
    for data in summary_data:
        print(f"{data['Strategy']:<25} {data['Trades']:<8} {data['Win Rate']:<8} "
              f"{data['PnL']:<15} {data['Return']:<10} {data['Sharpe']:<8} {data['Max DD']:<10}")

    print("\n✓ Backtest complete!")
