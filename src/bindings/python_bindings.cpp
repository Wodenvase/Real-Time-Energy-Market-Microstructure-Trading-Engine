#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "core/order_book.h"
#include "core/auction_engine.h"
#include "core/constraints.h"

namespace py = pybind11;
using namespace energy;

PYBIND11_MODULE(energy_engine, m) {
    m.doc() = "Energy Trading Engine - C++ execution core";

    // ========== Enums ==========
    py::enum_<OrderSide>(m, "OrderSide", "Side of the market (BUY/SELL)")
        .value("BUY", OrderSide::BUY)
        .value("SELL", OrderSide::SELL);

    py::enum_<OrderStatus>(m, "OrderStatus", "Order status")
        .value("PENDING", OrderStatus::PENDING)
        .value("PARTIALLY_FILLED", OrderStatus::PARTIALLY_FILLED)
        .value("FILLED", OrderStatus::FILLED)
        .value("CANCELLED", OrderStatus::CANCELLED);

    py::enum_<ConstraintType>(m, "ConstraintType", "Type of constraint violation")
        .value("TRANSMISSION_LIMIT", ConstraintType::TRANSMISSION_LIMIT)
        .value("RAMP_RATE", ConstraintType::RAMP_RATE)
        .value("ZONE_CONSTRAINT", ConstraintType::ZONE_CONSTRAINT);

    // ========== Data Structures ==========

    // Order struct
    py::class_<Order>(m, "Order", "Market order")
        .def(py::init<>())
        .def(py::init<uint64_t, OrderSide, double, double, uint64_t,
                     const std::string&, const std::string&, uint32_t>(),
             py::arg("order_id"), py::arg("side"), py::arg("price"),
             py::arg("quantity"), py::arg("timestamp_ns"), py::arg("trader_id"),
             py::arg("commodity"), py::arg("delivery_zone"))
        .def_readwrite("order_id", &Order::order_id)
        .def_readwrite("side", &Order::side)
        .def_readwrite("price", &Order::price)
        .def_readwrite("quantity", &Order::quantity)
        .def_readwrite("remaining_qty", &Order::remaining_qty)
        .def_readwrite("timestamp_ns", &Order::timestamp_ns)
        .def_readwrite("trader_id", &Order::trader_id)
        .def_readwrite("commodity", &Order::commodity)
        .def_readwrite("delivery_zone", &Order::delivery_zone)
        .def_readwrite("status", &Order::status);

    // Trade struct
    py::class_<Trade>(m, "Trade", "Executed trade")
        .def(py::init<>())
        .def(py::init<uint64_t, uint64_t, uint64_t, double, double, uint64_t>(),
             py::arg("trade_id"), py::arg("buy_order_id"), py::arg("sell_order_id"),
             py::arg("price"), py::arg("quantity"), py::arg("timestamp_ns"))
        .def_readwrite("trade_id", &Trade::trade_id)
        .def_readwrite("buy_order_id", &Trade::buy_order_id)
        .def_readwrite("sell_order_id", &Trade::sell_order_id)
        .def_readwrite("price", &Trade::price)
        .def_readwrite("quantity", &Trade::quantity)
        .def_readwrite("timestamp_ns", &Trade::timestamp_ns);

    // PriceLevel struct
    py::class_<PriceLevel>(m, "PriceLevel", "Order book price level")
        .def(py::init<>())
        .def(py::init<double, double>())
        .def_readwrite("price", &PriceLevel::price)
        .def_readwrite("quantity", &PriceLevel::quantity);

    // OrderBookSnapshot struct
    py::class_<OrderBookSnapshot>(m, "OrderBookSnapshot", "Snapshot of LOB state")
        .def(py::init<>())
        .def_readwrite("bid_levels", &OrderBookSnapshot::bid_levels)
        .def_readwrite("ask_levels", &OrderBookSnapshot::ask_levels)
        .def_readwrite("timestamp_ns", &OrderBookSnapshot::timestamp_ns)
        .def_readwrite("mid_price", &OrderBookSnapshot::mid_price)
        .def_readwrite("bid_ask_spread", &OrderBookSnapshot::bid_ask_spread);

    // ConstraintViolation struct
    py::class_<ConstraintViolation>(m, "ConstraintViolation", "Constraint violation details")
        .def(py::init<>())
        .def_readwrite("violation_type", &ConstraintViolation::violation_type)
        .def_readwrite("order_id", &ConstraintViolation::order_id)
        .def_readwrite("reason", &ConstraintViolation::reason)
        .def_readwrite("requested_qty", &ConstraintViolation::requested_qty)
        .def_readwrite("allowed_qty", &ConstraintViolation::allowed_qty);

    // ClearingResult struct
    py::class_<ClearingResult>(m, "ClearingResult", "Auction clearing result")
        .def(py::init<>())
        .def_readwrite("clearing_price", &ClearingResult::clearing_price)
        .def_readwrite("trades", &ClearingResult::trades)
        .def_readwrite("total_volume", &ClearingResult::total_volume)
        .def_readwrite("supply_at_price", &ClearingResult::supply_at_price)
        .def_readwrite("demand_at_price", &ClearingResult::demand_at_price);

    // ========== Order Book ==========
    py::class_<OrderBook>(m, "OrderBook", "Limit order book for continuous trading")
        .def(py::init<>())
        .def("insert_order", &OrderBook::insert_order, py::arg("order"),
             "Insert order and try to match. Returns first trade if any.")
        .def("cancel_order", &OrderBook::cancel_order, py::arg("order_id"),
             "Cancel order by ID. Returns true if cancelled.")
        .def("get_snapshot", &OrderBook::get_snapshot,
             "Get current LOB snapshot (top 10 levels)")
        .def("get_order", py::overload_cast<uint64_t>(&OrderBook::get_order),
             py::arg("order_id"), py::return_value_policy::reference,
             "Get order by ID. Returns None if not found.")
        .def("get_best_bid", &OrderBook::get_best_bid,
             "Get best (highest) bid price")
        .def("get_best_ask", &OrderBook::get_best_ask,
             "Get best (lowest) ask price")
        .def("get_mid_price", &OrderBook::get_mid_price,
             "Get mid price ((bid+ask)/2)")
        .def("buy_order_count", &OrderBook::buy_order_count,
             "Number of buy orders in book")
        .def("sell_order_count", &OrderBook::sell_order_count,
             "Number of sell orders in book")
        .def("total_buy_volume", &OrderBook::total_buy_volume,
             "Total buy volume (MW)")
        .def("total_sell_volume", &OrderBook::total_sell_volume,
             "Total sell volume (MW)");

    // ========== Auction Engine ==========
    py::class_<AuctionEngine>(m, "AuctionEngine", "Day-ahead auction market clearing")
        .def(py::init<>())
        .def("add_order", &AuctionEngine::add_order, py::arg("order"),
             "Add order to auction")
        .def("clear_market", &AuctionEngine::clear_market,
             "Execute market clearing. Returns ClearingResult with trades.")
        .def("reset", &AuctionEngine::reset,
             "Reset for new auction period")
        .def("order_count", &AuctionEngine::order_count,
             "Number of orders in auction")
        .def("total_demand", &AuctionEngine::total_demand,
             "Total demand in MW")
        .def("total_supply", &AuctionEngine::total_supply,
             "Total supply in MW")
        .def("get_snapshot", &AuctionEngine::get_snapshot,
             "Get current order aggregation snapshot");

    // ========== Constraints Validator ==========
    py::class_<ConstraintValidator>(m, "ConstraintValidator", "Energy market constraints")
        .def(py::init<>())
        .def("validate_order", &ConstraintValidator::validate_order, py::arg("order"),
             "Check if order violates transmission or ramp constraints. Returns bool.")
        .def("get_last_violation", &ConstraintValidator::get_last_violation,
             "Get details of last constraint violation")
        .def("set_transmission_limit", &ConstraintValidator::set_transmission_limit,
             py::arg("line_id"), py::arg("limit_mw"),
             "Set transmission capacity (MW) for a line/zone")
        .def("set_ramp_rate", &ConstraintValidator::set_ramp_rate,
             py::arg("generator_id"), py::arg("rate_mw_per_min"),
             "Set ramp rate (MW/min) for a generator")
        .def("set_current_flow", &ConstraintValidator::set_current_flow,
             py::arg("line_id"), py::arg("flow_mw"),
             "Set current flow (MW) on a transmission line")
        .def("update_generator_output", &ConstraintValidator::update_generator_output,
             py::arg("generator_id"), py::arg("current_mw"), py::arg("target_mw"),
             "Update generator state for ramp checking")
        .def("reset_for_new_period", &ConstraintValidator::reset_for_new_period,
             "Reset constraint state for new market period");

    // ========== Utility Functions ==========
    m.def("now_ns", &now_ns, "Get current time in nanoseconds");
    m.def("side_to_string", &side_to_string, py::arg("side"), "Convert OrderSide to string");
}
