#pragma once

#include "core/types.h"
#include <vector>
#include <unordered_map>

namespace energy {

struct ClearingResult {
    double clearing_price;      // Price at which all trades execute
    std::vector<Trade> trades;  // List of executed trades
    double total_volume;        // Total volume traded
    double supply_at_price;     // Total supply at clearing price
    double demand_at_price;     // Total demand at clearing price

    ClearingResult() : clearing_price(0.0), total_volume(0.0),
                       supply_at_price(0.0), demand_at_price(0.0) {}
};

class AuctionEngine {
public:
    AuctionEngine();
    ~AuctionEngine() = default;

    void add_order(const Order& order);
    ClearingResult clear_market();
    void reset();

    // Query methods
    size_t order_count() const { return orders.size(); }
    double total_demand() const;
    double total_supply() const;
    OrderBookSnapshot get_snapshot() const;

private:
    std::vector<Order> orders;
    uint64_t next_trade_id;

    // Helper functions
    ClearingResult find_clearing_price_and_execute();
    double calculate_total_demand_at_price(double price) const;
    double calculate_total_supply_at_price(double price) const;
    std::vector<double> get_unique_prices() const;
};

} // namespace energy
