#include "core/constraints.h"
#include <cassert>
#include <iostream>

using namespace energy;

void test_transmission_limit_valid() {
    std::cout << "Testing: Valid order within transmission limit...\n";
    ConstraintValidator validator;

    // Set transmission limit: 500 MW on line 1
    validator.set_transmission_limit(1, 500.0);
    validator.set_current_flow(1, 200.0);

    // Try to add 250 MW order (total 450 MW < 500 MW limit)
    Order order(1, OrderSide::SELL, 50.0, 250.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(valid);
    std::cout << "✓ Valid transmission order passed\n";
}

void test_transmission_limit_exceeded() {
    std::cout << "Testing: Order exceeding transmission limit...\n";
    ConstraintValidator validator;

    validator.set_transmission_limit(1, 500.0);
    validator.set_current_flow(1, 450.0);

    // Try to add 100 MW order (total 550 MW > 500 MW limit)
    Order order(1, OrderSide::SELL, 50.0, 100.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(!valid);

    ConstraintViolation violation = validator.get_last_violation();
    assert(violation.violation_type == ConstraintType::TRANSMISSION_LIMIT);
    assert(violation.allowed_qty == 50.0);  // Only 50 MW available (500 - 450)

    std::cout << "  Reason: " << violation.reason << "\n";
    std::cout << "✓ Transmission limit exceeded test passed\n";
}

void test_transmission_limit_exact() {
    std::cout << "Testing: Order exactly at transmission limit...\n";
    ConstraintValidator validator;

    validator.set_transmission_limit(1, 500.0);
    validator.set_current_flow(1, 250.0);

    // Try to add exactly 250 MW (total 500 MW = limit)
    Order order(1, OrderSide::SELL, 50.0, 250.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(valid);
    std::cout << "✓ Exact transmission limit test passed\n";
}

void test_ramp_rate_valid() {
    std::cout << "Testing: Valid order within ramp rate...\n";
    ConstraintValidator validator;

    // Generator 1: 100 MW/min ramp rate, currently at 100 MW
    validator.set_ramp_rate(1, 100.0);
    validator.update_generator_output(1, 100.0, 100.0);

    // In 1 hour, can ramp to 100 + (100 * 60) = 6100 MW
    // So 5000 MW order should be valid
    Order order(1, OrderSide::SELL, 50.0, 5000.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(valid);
    std::cout << "✓ Valid ramp rate test passed\n";
}

void test_ramp_rate_exceeded() {
    std::cout << "Testing: Order exceeding ramp rate...\n";
    ConstraintValidator validator;

    // Generator 1: 100 MW/min ramp rate, currently at 100 MW
    validator.set_ramp_rate(1, 100.0);
    validator.update_generator_output(1, 100.0, 100.0);

    // In 1 hour, can ramp to 100 + (100 * 60) = 6100 MW
    // So 7000 MW order should exceed limit
    Order order(1, OrderSide::SELL, 50.0, 7000.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(!valid);

    ConstraintViolation violation = validator.get_last_violation();
    assert(violation.violation_type == ConstraintType::RAMP_RATE);

    std::cout << "  Reason: " << violation.reason << "\n";
    std::cout << "✓ Ramp rate exceeded test passed\n";
}

void test_multiple_constraintspassed() {
    std::cout << "Testing: Order must pass both transmission and ramp constraints...\n";
    ConstraintValidator validator;

    // Set both constraints
    validator.set_transmission_limit(1, 500.0);
    validator.set_current_flow(1, 200.0);
    validator.set_ramp_rate(1, 100.0);
    validator.update_generator_output(1, 100.0, 100.0);

    // 200 MW order: passes transmission (400 < 500) and ramp (6100 possible)
    Order order(1, OrderSide::SELL, 50.0, 200.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(valid);
    std::cout << "✓ Multiple constraints passed test\n";
}

void test_constraint_failure_on_transmission() {
    std::cout << "Testing: Constraint failure on transmission only...\n";
    ConstraintValidator validator;

    validator.set_transmission_limit(1, 300.0);
    validator.set_current_flow(1, 200.0);
    validator.set_ramp_rate(1, 100.0);
    validator.update_generator_output(1, 100.0, 100.0);

    // 200 MW order: fails transmission (400 > 300) but would pass ramp
    Order order(1, OrderSide::SELL, 50.0, 200.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(!valid);

    ConstraintViolation violation = validator.get_last_violation();
    assert(violation.violation_type == ConstraintType::TRANSMISSION_LIMIT);

    std::cout << "✓ Transmission constraint failure test passed\n";
}

void test_no_constraints() {
    std::cout << "Testing: Order with no constraints defined...\n";
    ConstraintValidator validator;

    // No constraints set - any order should pass
    Order order(1, OrderSide::SELL, 50.0, 1000000.0, now_ns(), "seller", "POWER", 1);
    bool valid = validator.validate_order(order);

    assert(valid);
    std::cout << "✓ No constraints test passed\n";
}

int main() {
    std::cout << "\n=== Constraints Validator Unit Tests ===\n\n";

    try {
        test_transmission_limit_valid();
        test_transmission_limit_exceeded();
        test_transmission_limit_exact();
        test_ramp_rate_valid();
        test_ramp_rate_exceeded();
        test_multiple_constraintspassed();
        test_constraint_failure_on_transmission();
        test_no_constraints();

        std::cout << "\n✓ All constraint tests passed!\n\n";
        return 0;
    } catch (const std::exception& e) {
        std::cout << "\n✗ Test failed with exception: " << e.what() << "\n\n";
        return 1;
    }
}

