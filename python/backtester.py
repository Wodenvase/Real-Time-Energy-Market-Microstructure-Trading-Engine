"""Backtester for energy trading strategies."""

import sys
import numpy as np
from dataclasses import dataclass, field
from typing import List, Callable
import energy_engine as ee
from energy_simulator import EnergyMarketSimulator, MarketConfig


@dataclass
class TradeRecord:
    """Single executed trade record."""
    hour: int
    price: float
    quantity: float
    side: str
    strategy_name: str
    timestamp_ns: int


@dataclass
class PortfolioState:
    """Current portfolio state."""
    position_mw: float = 0.0
    position_cost: float = 0.0
    cash: float = 0.0
    trades: List[TradeRecord] = field(default_factory=list)

    @property
    def position_value(self) -> float:
        """Current value of position at market price."""
        return self.position_mw * self.position_cost

    def pnl(self, current_price: float) -> float:
        """Current unrealized PnL."""
        if self.position_mw == 0:
            return 0.0
        return self.position_mw * (current_price - self.position_cost)


@dataclass
class BacktestResults:
    """Backtest performance metrics."""
    total_trades: int
    total_volume_mw: float
    gross_pnl: float
    net_pnl: float
    realized_pnl: float
    unrealized_pnl: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    avg_trade_size: float
    trade_records: List[TradeRecord] = field(default_factory=list)

    def print_summary(self):
        """Print performance summary."""
        print("\n" + "=" * 60)
        print("BACKTEST RESULTS")
        print("=" * 60)
        print(f"Total trades:        {self.total_trades}")
        print(f"Total volume:        {self.total_volume_mw:,.0f} MW")
        print(f"Avg trade size:      {self.avg_trade_size:.1f} MW")
        print(f"Realized PnL:        €{self.realized_pnl:,.2f}")
        print(f"Unrealized PnL:      €{self.unrealized_pnl:,.2f}")
        print(f"Net PnL:             €{self.net_pnl:,.2f}")
        print(f"Sharpe Ratio:        {self.sharpe_ratio:.2f}")
        print(f"Max Drawdown:        {self.max_drawdown:.1%}")
        print(f"Win Rate:            {self.win_rate:.1%}")
        print("=" * 60 + "\n")


class TradingStrategy:
    """Base class for trading strategies."""

    def __init__(self, name: str):
        self.name = name

    def generate_orders(self, market_state, current_portfolio,
                       constraints) -> List[ee.Order]:
        """Generate orders based on market state. Override in subclass."""
        return []


class SparkSpreadArbitrage(TradingStrategy):
    """Trade the spark spread: buy gas (fuel input) and sell power (output)."""

    def __init__(self, thermal_efficiency: float = 0.45):
        super().__init__("SparkSpread")
        self.thermal_efficiency = thermal_efficiency
        self.target_spread = 15.0  # EUR/MWh minimum profit

    def generate_orders(self, market_state, current_portfolio,
                       constraints) -> List[ee.Order]:
        """
        Calculate spark spread and generate trading orders.

        Spark spread = Power price - (Gas price / efficiency)
        """
        # For now, generate simple orders based on price momentum
        orders = []

        # Mean reversion: buy if price is low, sell if price is high
        if market_state.power_price < 35.0:
            # Underpriced - buy
            order = ee.Order(
                order_id=100 + np.random.randint(0, 10000),
                side=ee.OrderSide.BUY,
                price=market_state.power_price * 1.01,
                quantity=200.0,
                timestamp_ns=ee.now_ns(),
                trader_id=self.name,
                commodity="POWER",
                delivery_zone=1
            )
            orders.append(order)
        elif market_state.power_price > 70.0:
            # Overpriced - sell
            order = ee.Order(
                order_id=100 + np.random.randint(0, 10000),
                side=ee.OrderSide.SELL,
                price=market_state.power_price * 0.99,
                quantity=200.0,
                timestamp_ns=ee.now_ns(),
                trader_id=self.name,
                commodity="POWER",
                delivery_zone=1
            )
            orders.append(order)

        return orders


class MeanReversionStrategy(TradingStrategy):
    """Buy when price drops, sell when price rises."""

    def __init__(self, lookback_hours: int = 24, z_threshold: float = 1.5):
        super().__init__("MeanReversion")
        self.lookback_hours = lookback_hours
        self.z_threshold = z_threshold
        self.price_history = []

    def generate_orders(self, market_state, current_portfolio,
                       constraints) -> List[ee.Order]:
        """Generate mean reversion orders."""
        self.price_history.append(market_state.power_price)
        if len(self.price_history) > self.lookback_hours:
            self.price_history.pop(0)

        if len(self.price_history) < 5:
            return []

        orders = []
        mean_price = np.mean(self.price_history)
        std_price = np.std(self.price_history)

        if std_price > 0:
            z_score = (market_state.power_price - mean_price) / std_price

            if z_score < -self.z_threshold:
                # Price is >z_threshold stdev below mean - buy
                order = ee.Order(
                    order_id=200 + np.random.randint(0, 10000),
                    side=ee.OrderSide.BUY,
                    price=market_state.power_price * 1.005,
                    quantity=100.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                orders.append(order)
            elif z_score > self.z_threshold:
                # Price is >z_threshold stdev above mean - sell
                order = ee.Order(
                    order_id=200 + np.random.randint(0, 10000),
                    side=ee.OrderSide.SELL,
                    price=market_state.power_price * 0.995,
                    quantity=100.0,
                    timestamp_ns=ee.now_ns(),
                    trader_id=self.name,
                    commodity="POWER",
                    delivery_zone=1
                )
                orders.append(order)

        return orders


class Backtester:
    """Run strategy backtest over simulated market."""

    def __init__(self,
                 simulator: EnergyMarketSimulator,
                 strategies: List[TradingStrategy],
                 initial_cash: float = 1_000_000.0):
        self.simulator = simulator
        self.strategies = strategies
        self.portfolios = {s.name: PortfolioState(cash=initial_cash)
                          for s in strategies}
        self.auction_engine = ee.AuctionEngine()

    def run(self, num_hours: int) -> dict:
        """Run backtest for N hours."""
        states = self.simulator.run_simulation(num_hours)
        all_results = {}

        for strategy in self.strategies:
            portfolio = self.portfolios[strategy.name]
            hourly_pnls = []

            for hour, market_state in enumerate(states):
                # Get orders from strategy
                orders = strategy.generate_orders(
                    market_state, portfolio, None)

                if orders:
                    # Try to execute orders in auction
                    for order in orders:
                        # Check constraints
                        valid = True  # No constraints for now
                        if valid:
                            # Submit to auction
                            self.auction_engine.add_order(order)

                    # Clear market
                    if self.auction_engine.order_count() > 0:
                        result = self.auction_engine.clear_market()

                        # Execute trades
                        for trade in result.trades:
                            self._execute_trade(trade, portfolio,
                                              market_state, hour, strategy.name)

                        self.auction_engine.reset()

                # Track PnL
                pnl = portfolio.pnl(market_state.power_price)
                hourly_pnls.append(pnl)

            # Calculate performance metrics
            all_results[strategy.name] = self._calculate_metrics(
                portfolio, hourly_pnls, strategy.name)

        return all_results

    def _execute_trade(self, trade: ee.Trade, portfolio: PortfolioState,
                      market_state, hour: int, strategy_name: str):
        """Execute a trade and update portfolio."""
        revenue = trade.quantity * trade.price

        if trade.buy_order_id == int(strategy_name[0]):  # Simplified ID check
            # Buy position
            portfolio.position_mw += trade.quantity
            portfolio.position_cost = (
                (portfolio.position_cost * (portfolio.position_mw - trade.quantity) +
                 revenue) / portfolio.position_mw
            ) if portfolio.position_mw > 0 else trade.price
            portfolio.cash -= revenue
        else:
            # Sell position
            if portfolio.position_mw > 0:
                realized_gain = (trade.price - portfolio.position_cost) * trade.quantity
                portfolio.cash += revenue + realized_gain
                portfolio.position_mw = max(0, portfolio.position_mw - trade.quantity)

        # Record trade
        record = TradeRecord(
            hour=hour,
            price=trade.price,
            quantity=trade.quantity,
            side="BUY" if trade.buy_order_id else "SELL",
            strategy_name=strategy_name,
            timestamp_ns=trade.timestamp_ns
        )
        portfolio.trades.append(record)

    def _calculate_metrics(self, portfolio: PortfolioState,
                          hourly_pnls: List[float],
                          strategy_name: str) -> BacktestResults:
        """Calculate performance metrics."""
        if not hourly_pnls:
            return BacktestResults(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

        hourly_returns = np.array(hourly_pnls)
        total_volume = sum(t.quantity for t in portfolio.trades)
        realized_pnl = portfolio.cash - 1_000_000  # Assuming 1M initial cash
        unrealized_pnl = portfolio.pnl(self.simulator.current_price)

        # Sharpe ratio (annualized)
        daily_returns = hourly_returns.reshape(-1, 24).sum(axis=1)
        sharpe = np.mean(daily_returns) / (np.std(daily_returns) + 1e-6) * np.sqrt(252)

        # Max drawdown
        cumulative = np.cumsum(hourly_returns)
        max_dd = np.min(cumulative - np.maximum.accumulate(cumulative))

        # Win rate
        winning_trades = sum(1 for t in hourly_pnls if t > 0)
        win_rate = winning_trades / len(hourly_pnls) if hourly_pnls else 0

        avg_trade_size = total_volume / len(portfolio.trades) if portfolio.trades else 0

        return BacktestResults(
            total_trades=len(portfolio.trades),
            total_volume_mw=total_volume,
            gross_pnl=np.sum(hourly_returns),
            net_pnl=realized_pnl + unrealized_pnl,
            realized_pnl=realized_pnl,
            unrealized_pnl=unrealized_pnl,
            sharpe_ratio=sharpe,
            max_drawdown=max_dd,
            win_rate=win_rate,
            avg_trade_size=avg_trade_size,
            trade_records=portfolio.trades
        )


if __name__ == "__main__":
    print("\n=== Energy Trading Backtester ===\n")

    # Configure simulator
    config = MarketConfig(
        mean_price=45.0,
        volatility=0.40,
        mean_reversion_speed=0.12,
        jump_intensity=8,
    )

    simulator = EnergyMarketSimulator(config, seed=42)

    # Create strategies
    strategies = [
        SparkSpreadArbitrage(),
        MeanReversionStrategy(),
    ]

    # Run backtest
    backtester = Backtester(simulator, strategies, initial_cash=1_000_000)
    results = backtester.run(num_hours=24 * 30)  # 30 days

    # Print results
    for strategy_name, perf in results.items():
        print(f"\n--- Strategy: {strategy_name} ---")
        perf.print_summary()

    print("✓ Backtest complete!")
