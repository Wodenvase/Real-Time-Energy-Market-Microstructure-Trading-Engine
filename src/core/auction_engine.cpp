#include "core/auction_engine.h"
#include <algorithm>
#include <cmath>
#include <set>
#include <map>
#include <limits>

namespace energy {

AuctionEngine::AuctionEngine() : next_trade_id(1) {}

void AuctionEngine::add_order(const Order& order) {
    orders.push_back(order);
}

ClearingResult AuctionEngine::clear_market() {
    if (orders.empty()) {
        return ClearingResult();
    }

    return find_clearing_price_and_execute();
}

void AuctionEngine::reset() {
    orders.clear();
}

double AuctionEngine::total_demand() const {
    double total = 0.0;
    for (const auto& order : orders) {
        if (order.side == OrderSide::BUY) {
            total += order.quantity;
        }
    }
    return total;
}

double AuctionEngine::total_supply() const {
    double total = 0.0;
    for (const auto& order : orders) {
        if (order.side == OrderSide::SELL) {
            total += order.quantity;
        }
    }
    return total;
}

std::vector<double> AuctionEngine::get_unique_prices() const {
    std::set<double> price_set;
    for (const auto& order : orders) {
        price_set.insert(order.price);
    }
    return std::vector<double>(price_set.begin(), price_set.end());
}

double AuctionEngine::calculate_total_demand_at_price(double clearing_price) const {
    // All buy orders willing to pay >= clearing_price
    double total = 0.0;
    for (const auto& order : orders) {
        if (order.side == OrderSide::BUY && order.price >= clearing_price - 1e-9) {
            total += order.quantity;
        }
    }
    return total;
}

double AuctionEngine::calculate_total_supply_at_price(double clearing_price) const {
    // All sell orders willing to accept <= clearing_price
    double total = 0.0;
    for (const auto& order : orders) {
        if (order.side == OrderSide::SELL && order.price <= clearing_price + 1e-9) {
            total += order.quantity;
        }
    }
    return total;
}

ClearingResult AuctionEngine::find_clearing_price_and_execute() {
    ClearingResult result;

    // Get all unique prices from orders
    std::vector<double> prices = get_unique_prices();
    if (prices.empty()) {
        return result;
    }

    // Sort prices for binary search
    std::sort(prices.begin(), prices.end());

    // Find clearing price: where supply >= demand
    double clearing_price = 0.0;
    double best_imbalance = std::numeric_limits<double>::max();

    for (double price : prices) {
        double demand = calculate_total_demand_at_price(price);
        double supply = calculate_total_supply_at_price(price);

        // Measure imbalance
        double imbalance = std::abs(supply - demand);

        if (imbalance < best_imbalance) {
            best_imbalance = imbalance;
            clearing_price = price;
            result.demand_at_price = demand;
            result.supply_at_price = supply;
        }
    }

    // If no exact equilibrium, use linear interpolation approach
    // For now, accept the best price found
    result.clearing_price = clearing_price;

    // Execute all matching orders at clearing price
    std::vector<Order> buy_orders, sell_orders;

    for (const auto& order : orders) {
        if (order.side == OrderSide::BUY && order.price >= clearing_price - 1e-9) {
            buy_orders.push_back(order);
        } else if (order.side == OrderSide::SELL && order.price <= clearing_price + 1e-9) {
            sell_orders.push_back(order);
        }
    }

    // Sort by timestamp for FIFO matching
    std::sort(buy_orders.begin(), buy_orders.end(),
              [](const Order& a, const Order& b) { return a.timestamp_ns < b.timestamp_ns; });
    std::sort(sell_orders.begin(), sell_orders.end(),
              [](const Order& a, const Order& b) { return a.timestamp_ns < b.timestamp_ns; });

    // Match orders: buy orders with sell orders
    size_t buy_idx = 0, sell_idx = 0;
    while (buy_idx < buy_orders.size() && sell_idx < sell_orders.size()) {
        Order buy = buy_orders[buy_idx];
        Order sell = sell_orders[sell_idx];

        double trade_qty = std::min(buy.quantity, sell.quantity);

        Trade t(next_trade_id++, buy.order_id, sell.order_id,
                clearing_price, trade_qty, now_ns());
        result.trades.push_back(t);
        result.total_volume += trade_qty;

        buy.quantity -= trade_qty;
        sell.quantity -= trade_qty;

        if (buy.quantity < 1e-9) {
            buy_idx++;
        }
        if (sell.quantity < 1e-9) {
            sell_idx++;
        }
    }

    return result;
}

OrderBookSnapshot AuctionEngine::get_snapshot() const {
    OrderBookSnapshot snapshot;
    snapshot.timestamp_ns = now_ns();

    // Aggregate by price level
    std::map<double, double> bid_levels_map, ask_levels_map;

    for (const auto& order : orders) {
        if (order.side == OrderSide::BUY) {
            bid_levels_map[order.price] += order.quantity;
        } else {
            ask_levels_map[order.price] += order.quantity;
        }
    }

    // Convert to vectors (bids descending, asks ascending)
    for (auto it = bid_levels_map.rbegin(); it != bid_levels_map.rend() &&
         snapshot.bid_levels.size() < 10; ++it) {
        snapshot.bid_levels.push_back(PriceLevel(it->first, it->second));
    }

    for (auto it = ask_levels_map.begin(); it != ask_levels_map.end() &&
         snapshot.ask_levels.size() < 10; ++it) {
        snapshot.ask_levels.push_back(PriceLevel(it->first, it->second));
    }

    if (!snapshot.bid_levels.empty() && !snapshot.ask_levels.empty()) {
        snapshot.mid_price = (snapshot.bid_levels[0].price + snapshot.ask_levels[0].price) / 2.0;
        snapshot.bid_ask_spread = snapshot.ask_levels[0].price - snapshot.bid_levels[0].price;
    }

    return snapshot;
}

} // namespace energy
