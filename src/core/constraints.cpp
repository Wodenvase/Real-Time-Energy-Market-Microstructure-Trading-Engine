#include "core/constraints.h"
#include <cmath>
#include <sstream>

namespace energy {

ConstraintValidator::ConstraintValidator() {}

bool ConstraintValidator::validate_order(const Order& order) {
    // Check transmission constraints first
    if (!check_transmission_constraint(order)) {
        return false;
    }

    // Check ramp rate constraints
    if (!check_ramp_rate_constraint(order)) {
        return false;
    }

    return true;
}

bool ConstraintValidator::check_transmission_constraint(const Order& order) {
    auto it = transmission_limits.find(order.delivery_zone);
    if (it == transmission_limits.end()) {
        // No limit set for this zone
        return true;
    }

    double limit = it->second;
    auto flow_it = current_flows.find(order.delivery_zone);
    double current_flow = flow_it != current_flows.end() ? flow_it->second : 0.0;

    // If SELL order: increases outflow from zone
    // If BUY order: increases inflow to zone (also counts as usage)
    double new_flow = current_flow;
    if (order.side == OrderSide::SELL) {
        new_flow += order.quantity;
    } else {
        new_flow += order.quantity;
    }

    if (new_flow > limit + 1e-9) {
        last_violation.violation_type = ConstraintType::TRANSMISSION_LIMIT;
        last_violation.order_id = order.order_id;
        last_violation.requested_qty = order.quantity;
        last_violation.allowed_qty = std::max(0.0, limit - current_flow);

        std::ostringstream oss;
        oss << "Transmission limit exceeded on zone " << order.delivery_zone
            << ": requested " << order.quantity << " MW but only "
            << last_violation.allowed_qty << " MW available";
        last_violation.reason = oss.str();

        return false;
    }

    return true;
}

bool ConstraintValidator::check_ramp_rate_constraint(const Order& order) {
    // Extract generator ID from order metadata (in a real system, this would come from order)
    // For now, assume delivery_zone doubles as generator ID
    uint32_t gen_id = order.delivery_zone;

    auto rate_it = ramp_rates.find(gen_id);
    if (rate_it == ramp_rates.end()) {
        // No ramp rate constraint
        return true;
    }

    auto state_it = generator_states.find(gen_id);
    if (state_it == generator_states.end()) {
        // Generator not tracked yet
        return true;
    }

    GeneratorState& state = state_it->second;
    double ramp_rate = rate_it->second;

    // Calculate required ramp time in minutes
    double output_delta = 0.0;
    if (order.side == OrderSide::SELL) {
        output_delta = order.quantity;  // Increase output
    } else {
        output_delta = -order.quantity;  // Decrease output (buy = less generation)
    }

    double required_output = state.current_output + output_delta;
    double max_possible_output = state.current_output + (ramp_rate * 60.0);  // Assume 1-hour window

    if (required_output > max_possible_output + 1e-9) {
        last_violation.violation_type = ConstraintType::RAMP_RATE;
        last_violation.order_id = order.order_id;
        last_violation.requested_qty = order.quantity;
        last_violation.allowed_qty = max_possible_output - state.current_output;

        std::ostringstream oss;
        oss << "Ramp rate constraint for generator " << gen_id
            << ": can only ramp " << last_violation.allowed_qty
            << " MW in the period but " << order.quantity << " MW requested";
        last_violation.reason = oss.str();

        return false;
    }

    return true;
}

void ConstraintValidator::set_transmission_limit(uint32_t line_id, double limit_mw) {
    transmission_limits[line_id] = limit_mw;
}

void ConstraintValidator::set_ramp_rate(uint32_t generator_id, double rate_mw_per_min) {
    ramp_rates[generator_id] = rate_mw_per_min;
}

void ConstraintValidator::set_current_flow(uint32_t line_id, double flow_mw) {
    current_flows[line_id] = flow_mw;
}

void ConstraintValidator::update_generator_output(uint32_t generator_id, double current_mw,
                                                   double target_mw) {
    GeneratorState& state = generator_states[generator_id];
    state.current_output = current_mw;
    state.target_output = target_mw;
    state.last_update_time = now_ns();
}

void ConstraintValidator::reset_for_new_period() {
    current_flows.clear();
    generator_states.clear();
}

} // namespace energy
