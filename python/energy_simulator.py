"""Energy market simulator with mean reversion and jump diffusion."""

import numpy as np
from dataclasses import dataclass
from typing import List, Tuple
import energy_engine as ee


@dataclass
class MarketConfig:
    """Configuration for energy market simulation."""
    mean_price: float = 50.0
    volatility: float = 0.30       # 30% annual volatility
    mean_reversion_speed: float = 0.1  # κ parameter
    jump_intensity: float = 10  # Expected jumps per year
    jump_mean_size: float = 0.05  # Average jump size


class EnergyMarketSimulator:
    """Stochastic energy market simulator with mean reversion and jumps."""

    def __init__(self, config: MarketConfig, seed: int = 42):
        """Initialize simulator with market config."""
        self.config = config
        np.random.seed(seed)

        # Initial state
        self.current_price = config.mean_price
        self.hour = 0

        # Renewable state
        self.wind_capacity = 1000.0  # MW
        self.solar_capacity = 500.0  # MW
        self.demand_mean = 2000.0    # MW
        self.demand_std = 500.0      # MW

    def _generate_price_path(self, dt: float = 1.0) -> float:
        """
        Generate next price using jump diffusion with mean reversion.

        dS_t = κ(θ - ln S_t) S_t dt + σ S_t dW_t + S_t dJ_t
        """
        # Mean reversion drift
        theta = np.log(self.config.mean_price)
        drift = self.config.mean_reversion_speed * (theta - np.log(self.current_price))
        drift_term = drift * self.current_price * dt

        # Brownian motion
        dW = np.random.normal(0, np.sqrt(dt))
        diffusion_term = self.config.volatility * self.current_price * dW

        # Jump component (Poisson process)
        lambda_jump = self.config.jump_intensity / 365  # Per hour
        num_jumps = np.random.poisson(lambda_jump)

        jump_term = 0.0
        for _ in range(num_jumps):
            jump_size = np.random.normal(self.config.jump_mean_size, 0.02)
            jump_term += self.current_price * (np.exp(jump_size) - 1)

        # Update price
        new_price = self.current_price + drift_term + diffusion_term + jump_term
        self.current_price = max(5.0, new_price)  # Minimum price 5

        return self.current_price

    def _generate_renewable_forecast_error(self) -> Tuple[float, float]:
        """Generate renewable energy with forecast error."""
        # Wind generation (mean 300 MW, highly variable)
        wind_mean = 0.3 * self.wind_capacity
        wind_actual = max(0, np.random.normal(wind_mean, 150))
        wind_forecast = max(0, np.random.normal(wind_mean, 250))

        # Solar generation (mean 150 MW, depends on hour of day)
        hour_factor = max(0, np.sin((self.hour - 6) / 12 * np.pi))
        solar_mean = 0.3 * self.solar_capacity * hour_factor
        solar_actual = max(0, np.random.normal(solar_mean, 80))
        solar_forecast = max(0, np.random.normal(solar_mean, 120))

        return (wind_actual + solar_actual, wind_forecast + solar_forecast)

    def _generate_demand(self) -> float:
        """Generate hourly demand with intra-day pattern."""
        # Hourly demand profile (peaks at 8-18)
        hour_factor = 1.0 - 0.3 * np.cos(2 * np.pi * (self.hour - 12) / 24)
        base_demand = self.demand_mean * hour_factor
        noise = np.random.normal(0, self.demand_std * 0.3)
        demand = max(500, base_demand + noise)

        return demand

    def generate_next_market_state(self) -> 'MarketState':
        """Generate next hour's market state."""
        # Advance time
        self.hour = (self.hour + 1) % 24

        # Generate price
        price = self._generate_price_path()

        # Generate renewable generation
        renewable_actual, renewable_forecast = self._generate_renewable_forecast_error()
        renewable_error = renewable_actual - renewable_forecast

        # Generate demand
        demand = self._generate_demand()

        # Create market state
        state = MarketState(
            hour=self.hour,
            power_price=price,
            wind_generation=renewable_actual * 0.7,  # Wind is ~70% of renewables
            solar_generation=renewable_actual * 0.3,
            wind_forecast=renewable_forecast * 0.7,
            demand=demand,
            renewable_error=renewable_error,
        )

        return state

    def run_simulation(self, num_hours: int) -> List['MarketState']:
        """Run full simulation for N hours."""
        states = []
        for _ in range(num_hours):
            states.append(self.generate_next_market_state())
        return states


@dataclass
class MarketState:
    """Snapshot of energy market state."""
    hour: int
    power_price: float
    wind_generation: float
    solar_generation: float
    wind_forecast: float
    demand: float
    renewable_error: float

    def to_auction_orders(self, num_buyers: int = 5, num_sellers: int = 5) -> Tuple[List[ee.Order], List[ee.Order]]:
        """Convert market state to sample buy/sell orders for auction."""
        buy_orders = []
        sell_orders = []

        # Buyers willing to pay around current price + premium
        for i in range(num_buyers):
            buyer_price = self.power_price * (1.0 + 0.05 * np.random.randn())
            buyer_qty = self.demand / (num_buyers + 1)
            order = ee.Order(
                order_id=10000 + i,
                side=ee.OrderSide.BUY,
                price=max(10, buyer_price),
                quantity=max(10, buyer_qty),
                timestamp_ns=ee.now_ns(),
                trader_id=f"buyer_{i}",
                commodity="POWER",
                delivery_zone=1
            )
            buy_orders.append(order)

        # Sellers willing to accept around current price - margin
        available_supply = self.wind_generation + self.solar_generation + 1000  # +1000 base load
        for i in range(num_sellers):
            seller_price = self.power_price * (0.95 + 0.05 * np.random.randn())
            seller_qty = available_supply / (num_sellers + 1)
            order = ee.Order(
                order_id=20000 + i,
                side=ee.OrderSide.SELL,
                price=max(5, seller_price),
                quantity=max(10, seller_qty),
                timestamp_ns=ee.now_ns(),
                trader_id=f"seller_{i}",
                commodity="POWER",
                delivery_zone=1
            )
            sell_orders.append(order)

        return buy_orders, sell_orders


if __name__ == "__main__":
    # Example: simulate 7 days of energy market
    config = MarketConfig(
        mean_price=50.0,
        volatility=0.35,
        mean_reversion_speed=0.15,
        jump_intensity=7,  # ~7 jumps per year
    )

    simulator = EnergyMarketSimulator(config)
    states = simulator.run_simulation(24 * 7)  # 7 days

    print("=== Energy Market Simulation (7 days) ===\n")
    print("Hour | Price | Wind | Solar | Demand | Ren.Error")
    print("-" * 55)

    for state in states[::6]:  # Print every 6 hours
        print(f"{state.hour:4d} | {state.power_price:5.1f} | "
              f"{state.wind_generation:5.0f} | {state.solar_generation:5.0f} | "
              f"{state.demand:6.0f} | {state.renewable_error:8.0f}")

    print("\n✓ Simulator working!")

    # Test auction integration
    print("\n=== Testing Auction Integration ===")
    engine = ee.AuctionEngine()

    state = states[0]
    buy_orders, sell_orders = state.to_auction_orders()

    for order in buy_orders + sell_orders:
        engine.add_order(order)

    result = engine.clear_market()
    print(f"Clearing price: {result.clearing_price:.2f} EUR/MWh")
    print(f"Trades executed: {len(result.trades)}")
    print(f"Total volume: {result.total_volume:.0f} MW")
    print(f"✓ Auction integration working!")
