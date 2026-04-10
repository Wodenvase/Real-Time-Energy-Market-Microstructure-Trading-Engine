#pragma once

#include "core/types.h"
#include <unordered_map>
#include <vector>

namespace energy {

class ConstraintValidator {
public:
    ConstraintValidator();
    ~ConstraintValidator() = default;

    // Validation: returns true if order is valid
    bool validate_order(const Order& order);
    ConstraintViolation get_last_violation() const { return last_violation; }

    // Configuration
    void set_transmission_limit(uint32_t line_id, double limit_mw);
    void set_ramp_rate(uint32_t generator_id, double rate_mw_per_min);
    void set_current_flow(uint32_t line_id, double flow_mw);
    void update_generator_output(uint32_t generator_id, double current_mw, double target_mw);

    // Reset for new market period
    void reset_for_new_period();

private:
    struct GeneratorState {
        double current_output;
        double target_output;
        uint64_t last_update_time;
    };

    std::unordered_map<uint32_t, double> transmission_limits;    // line_id -> max MW
    std::unordered_map<uint32_t, double> current_flows;          // line_id -> current MW
    std::unordered_map<uint32_t, double> ramp_rates;             // gen_id -> MW/min
    std::unordered_map<uint32_t, GeneratorState> generator_states;

    ConstraintViolation last_violation;

    // Helper functions
    bool check_transmission_constraint(const Order& order);
    bool check_ramp_rate_constraint(const Order& order);
};

} // namespace energy
