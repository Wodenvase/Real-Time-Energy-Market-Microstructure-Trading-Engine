#include "core/order_book.h"
#include <cassert>
#include <iostream>
#include <chrono>

using namespace energy;

void test_basic_buy_sell_match() {
    std::cout << "Testing: Basic buy/sell match...\n";
    OrderBook book;

    Order sell_order(1, OrderSide::SELL, 50.0, 100.0, now_ns(), "seller1", "POWER", 1);
    Order buy_order(2, OrderSide::BUY, 51.0, 100.0, now_ns(), "buyer1", "POWER", 1);

    book.insert_order(sell_order);
    Trade t = book.insert_order(buy_order);

    assert(t.quantity > 0);
    assert(t.price == 50.0);  // Seller's price
    assert(t.buy_order_id == 2);
    assert(t.sell_order_id == 1);

    std::cout << "✓ Basic buy/sell match passed\n";
}

void test_partial_fill() {
    std::cout << "Testing: Partial fill...\n";
    OrderBook book;

    Order sell_order(1, OrderSide::SELL, 50.0, 150.0, now_ns(), "seller1", "POWER", 1);
    Order buy_order(2, OrderSide::BUY, 51.0, 100.0, now_ns(), "buyer1", "POWER", 1);

    book.insert_order(sell_order);
    Trade t = book.insert_order(buy_order);

    assert(t.quantity == 100.0);
    assert(book.get_best_ask() == 50.0);  // Remaining ask

    std::cout << "✓ Partial fill passed\n";
}

void test_order_cancellation() {
    std::cout << "Testing: Order cancellation...\n";
    OrderBook book;

    Order order1(1, OrderSide::BUY, 50.0, 100.0, now_ns(), "buyer1", "POWER", 1);
    Order order2(2, OrderSide::BUY, 49.0, 100.0, now_ns(), "buyer2", "POWER", 1);

    book.insert_order(order1);
    book.insert_order(order2);

    assert(book.buy_order_count() == 2);

    bool cancelled = book.cancel_order(1);
    assert(cancelled);
    assert(book.buy_order_count() == 1);

    std::cout << "✓ Order cancellation passed\n";
}

void test_price_priority() {
    std::cout << "Testing: Price priority...\n";
    OrderBook book;

    // Insert multiple sell orders at different prices
    Order sell1(1, OrderSide::SELL, 52.0, 100.0, now_ns(), "seller1", "POWER", 1);
    Order sell2(2, OrderSide::SELL, 50.0, 100.0, now_ns(), "seller2", "POWER", 1);
    Order sell3(3, OrderSide::SELL, 51.0, 100.0, now_ns(), "seller3", "POWER", 1);

    book.insert_order(sell1);
    book.insert_order(sell2);
    book.insert_order(sell3);

    // Best ask should be the lowest price
    assert(book.get_best_ask() == 50.0);

    std::cout << "✓ Price priority passed\n";
}

void test_time_priority() {
    std::cout << "Testing: Time priority (FIFO)...\n";
    OrderBook book;

    uint64_t ts1 = 1000;
    uint64_t ts2 = 2000;

    Order buy1(1, OrderSide::BUY, 50.0, 100.0, ts1, "buyer1", "POWER", 1);
    Order buy2(2, OrderSide::BUY, 50.0, 100.0, ts2, "buyer2", "POWER", 1);

    book.insert_order(buy1);
    book.insert_order(buy2);

    // First one to enter should match first
    Order sell(3, OrderSide::SELL, 49.0, 150.0, 3000, "seller", "POWER", 1);
    Trade t1 = book.insert_order(sell);

    assert(t1.buy_order_id == 1);  // First buy order should match

    std::cout << "✓ Time priority passed\n";
}

void test_no_cross_matching() {
    std::cout << "Testing: No cross matching below market...\n";
    OrderBook book;

    Order buy(1, OrderSide::BUY, 49.0, 100.0, now_ns(), "buyer", "POWER", 1);
    Order sell(2, OrderSide::SELL, 50.0, 100.0, now_ns(), "seller", "POWER", 1);

    book.insert_order(buy);
    Trade t = book.insert_order(sell);

    // No trade should happen
    assert(t.quantity == 0);
    assert(book.get_best_bid() == 49.0);
    assert(book.get_best_ask() == 50.0);

    std::cout << "✓ No cross matching passed\n";
}

void test_mid_price() {
    std::cout << "Testing: Mid price calculation...\n";
    OrderBook book;

    Order buy(1, OrderSide::BUY, 49.0, 100.0, now_ns(), "buyer", "POWER", 1);
    Order sell(2, OrderSide::SELL, 51.0, 100.0, now_ns(), "seller", "POWER", 1);

    book.insert_order(buy);
    book.insert_order(sell);

    double mid = book.get_mid_price();
    assert(mid == 50.0);

    std::cout << "✓ Mid price calculation passed\n";
}

void test_snapshot() {
    std::cout << "Testing: Order book snapshot...\n";
    OrderBook book;

    Order buy1(1, OrderSide::BUY, 50.0, 100.0, now_ns(), "buyer1", "POWER", 1);
    Order buy2(2, OrderSide::BUY, 49.0, 200.0, now_ns(), "buyer2", "POWER", 1);
    Order sell1(3, OrderSide::SELL, 51.0, 150.0, now_ns(), "seller1", "POWER", 1);

    book.insert_order(buy1);
    book.insert_order(buy2);
    book.insert_order(sell1);

    OrderBookSnapshot snap = book.get_snapshot();

    assert(!snap.bid_levels.empty());
    assert(!snap.ask_levels.empty());
    assert(snap.bid_ask_spread == 1.0);

    std::cout << "✓ Order book snapshot passed\n";
}

void test_latency() {
    std::cout << "Testing: Order insertion latency (1000 orders)...\n";
    OrderBook book;

    auto start = std::chrono::high_resolution_clock::now();

    for (int i = 0; i < 1000; ++i) {
        Order o(i, OrderSide::BUY, 50.0 + (i % 10), 100.0, now_ns(), "buyer", "POWER", 1);
        book.insert_order(o);
    }

    auto end = std::chrono::high_resolution_clock::now();
    auto duration = std::chrono::duration_cast<std::chrono::microseconds>(end - start);

    std::cout << "  Time for 1000 orders: " << duration.count() << " µs\n";
    std::cout << "  Avg per order: " << (double)duration.count() / 1000.0 << " µs\n";

    std::cout << "✓ Latency test completed\n";
}

int main() {
    std::cout << "\n=== Order Book Unit Tests ===\n\n";

    try {
        test_basic_buy_sell_match();
        test_partial_fill();
        test_order_cancellation();
        test_price_priority();
        test_time_priority();
        test_no_cross_matching();
        test_mid_price();
        test_snapshot();
        test_latency();

        std::cout << "\n✓ All tests passed!\n\n";
        return 0;
    } catch (const std::exception& e) {
        std::cout << "\n✗ Test failed with exception: " << e.what() << "\n\n";
        return 1;
    }
}
