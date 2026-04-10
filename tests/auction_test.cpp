#include "core/auction_engine.h"
#include <cassert>
#include <iostream>
#include <cmath>

using namespace energy;

void test_basic_clearing() {
    std::cout << "Testing: Basic auction clearing...\n";
    AuctionEngine engine;

    // Buyers willing to pay 50-55
    engine.add_order(Order(1, OrderSide::BUY, 50.0, 100.0, now_ns(), "buyer1", "POWER", 1));
    engine.add_order(Order(2, OrderSide::BUY, 52.0, 200.0, now_ns(), "buyer2", "POWER", 1));
    engine.add_order(Order(3, OrderSide::BUY, 55.0, 150.0, now_ns(), "buyer3", "POWER", 1));

    // Sellers willing to accept 48-52
    engine.add_order(Order(4, OrderSide::SELL, 48.0, 100.0, now_ns(), "seller1", "POWER", 1));
    engine.add_order(Order(5, OrderSide::SELL, 50.0, 200.0, now_ns(), "seller2", "POWER", 1));
    engine.add_order(Order(6, OrderSide::SELL, 52.0, 150.0, now_ns(), "seller3", "POWER", 1));

    ClearingResult result = engine.clear_market();

    std::cout << "  Clearing price: " << result.clearing_price << " EUR/MWh\n";
    std::cout << "  Trades executed: " << result.trades.size() << "\n";
    std::cout << "  Total volume: " << result.total_volume << " MW\n";
    std::cout << "  Demand at price: " << result.demand_at_price << " MW\n";
    std::cout << "  Supply at price: " << result.supply_at_price << " MW\n";

    // Clearing price should be 50-52 (equilibrium area)
    assert(result.clearing_price >= 50.0 && result.clearing_price <= 52.0);
    assert(result.trades.size() > 0);
    assert(result.total_volume > 0);

    std::cout << "✓ Basic auction clearing passed\n";
}

void test_excess_demand() {
    std::cout << "Testing: Auction with excess demand...\n";
    AuctionEngine engine;

    // High demand
    engine.add_order(Order(1, OrderSide::BUY, 100.0, 500.0, now_ns(), "buyer1", "POWER", 1));
    engine.add_order(Order(2, OrderSide::BUY, 95.0, 300.0, now_ns(), "buyer2", "POWER", 1));

    // Limited supply
    engine.add_order(Order(3, OrderSide::SELL, 50.0, 200.0, now_ns(), "seller1", "POWER", 1));
    engine.add_order(Order(4, OrderSide::SELL, 55.0, 100.0, now_ns(), "seller2", "POWER", 1));

    ClearingResult result = engine.clear_market();

    std::cout << "  Clearing price: " << result.clearing_price << " EUR/MWh\n";
    std::cout << "  Supply at price: " << result.supply_at_price << " MW\n";
    std::cout << "  Demand at price: " << result.demand_at_price << " MW\n";

    // With excess demand, price should be high
    assert(result.clearing_price >= 50.0);
    assert(result.demand_at_price >= result.supply_at_price);

    std::cout << "✓ Excess demand test passed\n";
}

void test_excess_supply() {
    std::cout << "Testing: Auction with excess supply...\n";
    AuctionEngine engine;

    // Limited demand
    engine.add_order(Order(1, OrderSide::BUY, 50.0, 100.0, now_ns(), "buyer1", "POWER", 1));

    // High supply
    engine.add_order(Order(2, OrderSide::SELL, 40.0, 200.0, now_ns(), "seller1", "POWER", 1));
    engine.add_order(Order(3, OrderSide::SELL, 45.0, 200.0, now_ns(), "seller2", "POWER", 1));

    ClearingResult result = engine.clear_market();

    std::cout << "  Clearing price: " << result.clearing_price << " EUR/MWh\n";
    std::cout << "  Supply at price: " << result.supply_at_price << " MW\n";
    std::cout << "  Demand at price: " << result.demand_at_price << " MW\n";

    // With excess supply, price should be low
    assert(result.clearing_price <= 50.0);
    assert(result.supply_at_price >= result.demand_at_price);

    std::cout << "✓ Excess supply test passed\n";
}

void test_perfect_match() {
    std::cout << "Testing: Perfect demand-supply match...\n";
    AuctionEngine engine;

    engine.add_order(Order(1, OrderSide::BUY, 50.0, 300.0, now_ns(), "buyer", "POWER", 1));
    engine.add_order(Order(2, OrderSide::SELL, 50.0, 300.0, now_ns(), "seller", "POWER", 1));

    ClearingResult result = engine.clear_market();

    std::cout << "  Clearing price: " << result.clearing_price << " EUR/MWh\n";
    std::cout << "  Volume traded: " << result.total_volume << " MW\n";

    assert(std::abs(result.clearing_price - 50.0) < 1e-6);
    assert(std::abs(result.total_volume - 300.0) < 1e-6);
    assert(result.trades.size() > 0);

    std::cout << "✓ Perfect match test passed\n";
}

void test_fifo_priority() {
    std::cout << "Testing: FIFO order matching...\n";
    AuctionEngine engine;

    uint64_t ts1 = 1000, ts2 = 2000;

    // Two buy orders at same price, different times
    engine.add_order(Order(1, OrderSide::BUY, 50.0, 100.0, ts1, "buyer1", "POWER", 1));
    engine.add_order(Order(2, OrderSide::BUY, 50.0, 100.0, ts2, "buyer2", "POWER", 1));

    // Limited sell supply
    engine.add_order(Order(3, OrderSide::SELL, 50.0, 100.0, 3000, "seller", "POWER", 1));

    ClearingResult result = engine.clear_market();

    // First buyer should be matched first
    assert(result.trades.size() > 0);
    assert(result.trades[0].buy_order_id == 1);

    std::cout << "✓ FIFO priority test passed\n";
}

int main() {
    std::cout << "\n=== Auction Engine Unit Tests ===\n\n";

    try {
        test_basic_clearing();
        test_excess_demand();
        test_excess_supply();
        test_perfect_match();
        test_fifo_priority();

        std::cout << "\n✓ All auction tests passed!\n\n";
        return 0;
    } catch (const std::exception& e) {
        std::cout << "\n✗ Test failed with exception: " << e.what() << "\n\n";
        return 1;
    }
}

