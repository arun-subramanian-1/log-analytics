set(LOG_COLLECTOR_CONFIG_SOURCES
  ../log-collector/src/internal/app/app_config_loader.cpp
  ../log-collector/src/internal/app/json_flat.cpp
  ../log-collector/src/internal/app/paths_util.cpp
)

add_library(log_collector_lib STATIC
  src/launcher.cpp
  ${LOG_COLLECTOR_CONFIG_SOURCES}
)
target_include_directories(log_collector_lib PUBLIC include ../log-collector/include)

if(PORTAL_BUILD_TESTS)
  add_executable(log_collector_lib_tests
    tests/test_launcher.cpp
  )
  target_link_libraries(log_collector_lib_tests PRIVATE log_collector_lib GTest::gtest_main)
  include(GoogleTest)
  gtest_discover_tests(log_collector_lib_tests)
endif()
