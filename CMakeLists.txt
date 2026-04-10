cmake_minimum_required(VERSION 3.15)
project(EnergyTradingEngine VERSION 0.1.0)

# Set C++ standard
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -O3 -march=native -ffast-math -Wall -Wextra")

# Include directories
include_directories(${PROJECT_SOURCE_DIR}/include)

# Find pybind11
find_package(pybind11 CONFIG QUIET)
if(NOT pybind11_FOUND)
    message(STATUS "pybind11 not found, fetching from GitHub...")
    include(FetchContent)
    FetchContent_Declare(pybind11
        URL https://github.com/pybind/pybind11/archive/v2.11.1.zip
    )
    FetchContent_MakeAvailable(pybind11)
endif()

# Core library
add_library(energy_core STATIC
    src/core/order_book.cpp
    src/core/auction_engine.cpp
    src/core/constraints.cpp
)
target_include_directories(energy_core PUBLIC include)

# Python bindings
pybind11_add_module(energy_engine src/bindings/python_bindings.cpp)
target_link_libraries(energy_engine PRIVATE energy_core)

# Tests
enable_testing()
add_executable(order_book_test tests/order_book_test.cpp)
target_link_libraries(order_book_test energy_core)
add_test(NAME OrderBookTest COMMAND order_book_test)

add_executable(auction_test tests/auction_test.cpp)
target_link_libraries(auction_test energy_core)
add_test(NAME AuctionTest COMMAND auction_test)

add_executable(constraints_test tests/constraints_test.cpp)
target_link_libraries(constraints_test energy_core)
add_test(NAME ConstraintsTest COMMAND constraints_test)
