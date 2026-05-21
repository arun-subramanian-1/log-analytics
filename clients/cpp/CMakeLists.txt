cmake_minimum_required(VERSION 3.16)
project(portal_cpp_clients VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
enable_testing()

option(PORTAL_BUILD_TESTS "Build C++ unit tests" ON)
option(PORTAL_ENABLE_COVERAGE "Enable gcov coverage flags" OFF)

if(PORTAL_ENABLE_COVERAGE)
  add_compile_options(--coverage -fprofile-arcs -ftest-coverage)
  add_link_options(--coverage)
endif()

if(PORTAL_BUILD_TESTS)
  include(FetchContent)
  FetchContent_Declare(
    googletest
    URL https://github.com/google/googletest/archive/refs/tags/v1.14.0.zip
  )
  set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
  FetchContent_MakeAvailable(googletest)
endif()

add_subdirectory(log-collector-lib)
add_subdirectory(log-collector)
add_subdirectory(workspace-desktop)
add_subdirectory(insights-desktop)
