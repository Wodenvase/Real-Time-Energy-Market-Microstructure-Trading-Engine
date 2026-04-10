#pragma once

#include <cstdint>
#include <string>
#include <chrono>
#include <vector>

namespace energy {

// ============================================================================
// ENUMS
// ============================================================================

enum class OrderSide {
    BUY = 1,
    SELL = -1
};

enum class OrderStatus {
    PENDING,
    PARTIALLY_FILLED,
    FILLED,
    CANCELLED
};

enum class ConstraintType {
    TRANSMISSION_LIMIT,
    RAMP_RATE,
    ZONE_CONSTRAINT
};

// ============================================================================
// CORE STRUCTS
// ============================================================================

struct Order {
    uint64_t order_id;           // Unique order ID
    OrderSide side;              // BUY or SELL
    double price;                // Price in EUR/MWh
    double quantity;             // Quantity in MW
    double remaining_qty;        // How much hasn't been filled yet
    uint64_t timestamp_ns;       // Nanosecond timestamp when submitted
    std::string trader_id;       // Identifies the trader (for tracking)
    std::string commodity;       // "POWER", "GAS", etc.
    uint32_t delivery_zone;      // Physical delivery zone/node
    OrderStatus status;

    Order()
        : order_id(0), side(OrderSide::BUY), price(0.0), quantity(0.0),
          remaining_qty(0.0), timestamp_ns(0), delivery_zone(0), status(OrderStatus::PENDING) {}

    Order(uint64_t id, OrderSide s, double p, double q, uint64_t ts,
          const std::string& trader, const std::string& comm, uint32_t zone)
        : order_id(id), side(s), price(p), quantity(q), remaining_qty(q),
          timestamp_ns(ts), trader_id(trader), commodity(comm),
          delivery_zone(zone), status(OrderStatus::PENDING) {}
};

struct Trade {
    uint64_t trade_id;
    uint64_t buy_order_id;
    uint64_t sell_order_id;
    double price;                // Execution price
    double quantity;             // Quantity traded
    uint64_t timestamp_ns;       // When trade executed

    Trade() : trade_id(0), buy_order_id(0), sell_order_id(0),
              price(0.0), quantity(0.0), timestamp_ns(0) {}

    Trade(uint64_t tid, uint64_t buy_id, uint64_t sell_id,
          double p, double q, uint64_t ts)
        : trade_id(tid), buy_order_id(buy_id), sell_order_id(sell_id),
          price(p), quantity(q), timestamp_ns(ts) {}
};

struct PriceLevel {
    double price;
    double quantity;            // Total quantity at this price level

    PriceLevel() : price(0.0), quantity(0.0) {}
    PriceLevel(double p, double q) : price(p), quantity(q) {}
};

struct OrderBookSnapshot {
    std::vector<PriceLevel> bid_levels;  // Highest bid first
    std::vector<PriceLevel> ask_levels;  // Lowest ask first
    uint64_t timestamp_ns;
    double mid_price;
    double bid_ask_spread;

    OrderBookSnapshot() : timestamp_ns(0), mid_price(0.0), bid_ask_spread(0.0) {}
};

struct ConstraintViolation {
    ConstraintType violation_type;
    uint64_t order_id;
    std::string reason;
    double requested_qty;
    double allowed_qty;

    ConstraintViolation() : violation_type(ConstraintType::TRANSMISSION_LIMIT),
                            order_id(0), requested_qty(0.0), allowed_qty(0.0) {}
};

// Market state snapshot for backtesting
struct MarketState {
    uint64_t hour;
    double power_price;          // EUR/MWh
    double gas_price;            // EUR/MWh thermal equivalent
    double wind_generation;      // MW (actual)
    double wind_forecast;        // MW (predicted)
    double solar_generation;     // MW (actual)
    double demand;               // MW (total load)
    double renewable_error;      // Forecast error: actual - forecast
    std::vector<double> transmission_limits;  // MW per line
    std::vector<double> current_flows;        // MW per line (current)
    uint64_t timestamp_ns;

    MarketState() : hour(0), power_price(0.0), gas_price(0.0),
                    wind_generation(0.0), wind_forecast(0.0),
                    solar_generation(0.0), demand(0.0),
                    renewable_error(0.0), timestamp_ns(0) {}
};

// ============================================================================
// INLINE UTILITIES
// ============================================================================

inline uint64_t now_ns() {
    return std::chrono::high_resolution_clock::now().time_since_epoch().count();
}

inline std::string side_to_string(OrderSide side) {
    return side == OrderSide::BUY ? "BUY" : "SELL";
}

} // namespace energy
