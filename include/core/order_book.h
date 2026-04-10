#pragma once

#include "core/types.h"
#include <unordered_map>
#include <vector>
#include <memory>

namespace energy {

class OrderBook {
public:
    OrderBook();
    ~OrderBook() = default;

    // Core operations
    Trade insert_order(const Order& order);
    bool cancel_order(uint64_t order_id);
    OrderBookSnapshot get_snapshot() const;

    // Query operations
    Order* get_order(uint64_t order_id);
    const Order* get_order(uint64_t order_id) const;
    double get_best_bid() const;
    double get_best_ask() const;
    double get_mid_price() const;

    // Statistics
    size_t buy_order_count() const { return buy_orders.size(); }
    size_t sell_order_count() const { return sell_orders.size(); }
    size_t total_buy_volume() const;
    size_t total_sell_volume() const;

private:
    // Core matching logic
    std::vector<Trade> try_match_order(Order& order);
    void insert_resting_order(const Order& order);

    // Data structures for O(log n) insertion, O(1) cancellation
    std::vector<Order> buy_orders;    // Sorted by price descending
    std::vector<Order> sell_orders;   // Sorted by price ascending
    std::unordered_map<uint64_t, std::pair<int, size_t>> order_index;

    // Last trade ID counter
    uint64_t next_trade_id;

    // Helper functions
    bool compare_buy_orders(const Order& a, const Order& b) const;
    bool compare_sell_orders(const Order& a, const Order& b) const;
    std::vector<Trade> match_single_level(Order& incoming, OrderSide& opposite_side);
};

} // namespace energy
