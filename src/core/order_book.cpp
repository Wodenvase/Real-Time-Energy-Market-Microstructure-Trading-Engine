#include "core/order_book.h"
#include <algorithm>
#include <cmath>

namespace energy {

OrderBook::OrderBook() : next_trade_id(1) {}

inline bool OrderBook::compare_buy_orders(const Order& a, const Order& b) const {
    // Buy orders: higher price first
    if (std::abs(a.price - b.price) > 1e-9) {
        return a.price > b.price;
    }
    // If prices equal, earlier timestamp wins (FIFO)
    return a.timestamp_ns < b.timestamp_ns;
}

inline bool OrderBook::compare_sell_orders(const Order& a, const Order& b) const {
    // Sell orders: lower price first
    if (std::abs(a.price - b.price) > 1e-9) {
        return a.price < b.price;
    }
    // If prices equal, earlier timestamp wins (FIFO)
    return a.timestamp_ns < b.timestamp_ns;
}

Trade OrderBook::insert_order(const Order& order) {
    Order mutable_order = order;
    mutable_order.timestamp_ns = now_ns();

    // Try to match with existing orders
    std::vector<Trade> trades = try_match_order(mutable_order);

    // If anything remains, add to order book
    if (mutable_order.remaining_qty > 1e-9) {
        insert_resting_order(mutable_order);
    }

    // Return first trade if any, otherwise empty trade
    if (!trades.empty()) {
        return trades[0];  // Primary fill
    }
    return Trade();  // No trade executed
}

std::vector<Trade> OrderBook::try_match_order(Order& incoming) {
    std::vector<Trade> trades;

    if (incoming.side == OrderSide::BUY) {
        // Buy order: match against best asks
        while (!sell_orders.empty() && incoming.remaining_qty > 1e-9) {
            Order& best_ask = sell_orders[0];

            if (incoming.price < best_ask.price - 1e-9) {
                break;  // No more matches possible
            }

            // Execute trade
            double trade_qty = std::min(incoming.remaining_qty, best_ask.remaining_qty);
            double trade_price = best_ask.price;  // Seller's price determines trade

            Trade t(next_trade_id++, incoming.order_id, best_ask.order_id,
                    trade_price, trade_qty, now_ns());
            trades.push_back(t);

            incoming.remaining_qty -= trade_qty;
            best_ask.remaining_qty -= trade_qty;

            // If ask fully consumed, remove it
            if (best_ask.remaining_qty < 1e-9) {
                order_index.erase(best_ask.order_id);
                sell_orders.erase(sell_orders.begin());
            }
        }
    } else {
        // Sell order: match against best bids
        while (!buy_orders.empty() && incoming.remaining_qty > 1e-9) {
            Order& best_bid = buy_orders[0];

            if (incoming.price > best_bid.price + 1e-9) {
                break;  // No more matches possible
            }

            // Execute trade
            double trade_qty = std::min(incoming.remaining_qty, best_bid.remaining_qty);
            double trade_price = best_bid.price;  // Buyer's price determines trade

            Trade t(next_trade_id++, best_bid.order_id, incoming.order_id,
                    trade_price, trade_qty, now_ns());
            trades.push_back(t);

            incoming.remaining_qty -= trade_qty;
            best_bid.remaining_qty -= trade_qty;

            // If bid fully consumed, remove it
            if (best_bid.remaining_qty < 1e-9) {
                order_index.erase(best_bid.order_id);
                buy_orders.erase(buy_orders.begin());
            }
        }
    }

    return trades;
}

void OrderBook::insert_resting_order(const Order& order) {
    Order new_order = order;
    new_order.status = (new_order.remaining_qty < order.quantity - 1e-9)
                            ? OrderStatus::PARTIALLY_FILLED
                            : OrderStatus::PENDING;

    if (order.side == OrderSide::BUY) {
        // Insert buy order, sorted in descending price order
        auto it = std::lower_bound(buy_orders.begin(), buy_orders.end(),
                                   new_order,
                                   [this](const Order& a, const Order& b) {
                                       return compare_buy_orders(a, b);
                                   });
        auto pos = std::distance(buy_orders.begin(), it);
        buy_orders.insert(it, new_order);
        order_index[new_order.order_id] = {0, (size_t)pos};  // side=0 for buy
    } else {
        // Insert sell order, sorted in ascending price order
        auto it = std::lower_bound(sell_orders.begin(), sell_orders.end(),
                                   new_order,
                                   [this](const Order& a, const Order& b) {
                                       return compare_sell_orders(a, b);
                                   });
        auto pos = std::distance(sell_orders.begin(), it);
        sell_orders.insert(it, new_order);
        order_index[new_order.order_id] = {1, (size_t)pos};  // side=1 for sell
    }
}

bool OrderBook::cancel_order(uint64_t order_id) {
    auto it = order_index.find(order_id);
    if (it == order_index.end()) {
        return false;  // Order not found
    }

    int side = it->second.first;
    size_t pos = it->second.second;

    if (side == 0) {
        // Buy side
        if (pos < buy_orders.size()) {
            buy_orders.erase(buy_orders.begin() + pos);
            order_index.erase(it);
            return true;
        }
    } else {
        // Sell side
        if (pos < sell_orders.size()) {
            sell_orders.erase(sell_orders.begin() + pos);
            order_index.erase(it);
            return true;
        }
    }

    return false;
}

Order* OrderBook::get_order(uint64_t order_id) {
    auto it = order_index.find(order_id);
    if (it == order_index.end()) {
        return nullptr;
    }

    int side = it->second.first;
    size_t pos = it->second.second;

    if (side == 0) {
        return pos < buy_orders.size() ? &buy_orders[pos] : nullptr;
    } else {
        return pos < sell_orders.size() ? &sell_orders[pos] : nullptr;
    }
}

const Order* OrderBook::get_order(uint64_t order_id) const {
    auto it = order_index.find(order_id);
    if (it == order_index.end()) {
        return nullptr;
    }

    int side = it->second.first;
    size_t pos = it->second.second;

    if (side == 0) {
        return pos < buy_orders.size() ? &buy_orders[pos] : nullptr;
    } else {
        return pos < sell_orders.size() ? &sell_orders[pos] : nullptr;
    }
}

double OrderBook::get_best_bid() const {
    return buy_orders.empty() ? 0.0 : buy_orders.front().price;
}

double OrderBook::get_best_ask() const {
    return sell_orders.empty() ? 0.0 : sell_orders.front().price;
}

double OrderBook::get_mid_price() const {
    double bid = get_best_bid();
    double ask = get_best_ask();
    if (bid > 0.0 && ask > 0.0) {
        return (bid + ask) / 2.0;
    } else if (bid > 0.0) {
        return bid;
    } else {
        return ask;
    }
}

size_t OrderBook::total_buy_volume() const {
    size_t total = 0;
    for (const auto& order : buy_orders) {
        total += (size_t)order.remaining_qty;
    }
    return total;
}

size_t OrderBook::total_sell_volume() const {
    size_t total = 0;
    for (const auto& order : sell_orders) {
        total += (size_t)order.remaining_qty;
    }
    return total;
}

OrderBookSnapshot OrderBook::get_snapshot() const {
    OrderBookSnapshot snapshot;
    snapshot.timestamp_ns = now_ns();
    snapshot.bid_ask_spread = 0.0;

    // Build bid levels (top 10)
    for (size_t i = 0; i < std::min(buy_orders.size(), size_t(10)); ++i) {
        snapshot.bid_levels.push_back(
            PriceLevel(buy_orders[i].price, buy_orders[i].remaining_qty));
    }

    // Build ask levels (top 10)
    for (size_t i = 0; i < std::min(sell_orders.size(), size_t(10)); ++i) {
        snapshot.ask_levels.push_back(
            PriceLevel(sell_orders[i].price, sell_orders[i].remaining_qty));
    }

    snapshot.mid_price = get_mid_price();
    double bid = get_best_bid();
    double ask = get_best_ask();
    if (bid > 0.0 && ask > 0.0) {
        snapshot.bid_ask_spread = ask - bid;
    }

    return snapshot;
}

} // namespace energy
