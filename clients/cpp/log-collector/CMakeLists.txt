find_package(CURL REQUIRED)
find_package(OpenSSL REQUIRED)

set(LOG_COLLECTOR_INTERNAL_SOURCES
  src/internal/client_context.cpp
  src/internal/collector.cpp
  src/internal/curl_publisher.cpp
  src/internal/publisher_factory.cpp
  src/internal/app/json_flat.cpp
  src/internal/app/paths_util.cpp
  src/internal/app/app_config_loader.cpp
  src/internal/app/install_profile.cpp
  src/internal/app/profile_loader.cpp
  src/internal/app/runtime_config.cpp
  src/internal/app/trigger_event.cpp
  src/internal/app/parent_capture.cpp
  src/internal/app/server_handshake.cpp
  src/internal/app/reverse_payload.cpp
  src/internal/app/ed25519_verify.cpp
  src/internal/app/device_registry.cpp
  src/internal/app/spool.cpp
  src/internal/app/crash_artifact.cpp
)

add_library(log_collector_internal STATIC ${LOG_COLLECTOR_INTERNAL_SOURCES})
target_include_directories(log_collector_internal PUBLIC include)
target_link_libraries(log_collector_internal PUBLIC CURL::libcurl OpenSSL::Crypto)

add_executable(log-collector main.cpp)
target_link_libraries(log-collector PRIVATE log_collector_internal)

add_executable(portal-spool-scheduler scheduler_main.cpp)
target_link_libraries(portal-spool-scheduler PRIVATE log_collector_internal)

add_custom_command(
  TARGET log-collector POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_CURRENT_SOURCE_DIR}/config/portal-collector-profile.json
          $<TARGET_FILE_DIR:log-collector>/portal-collector-profile.json
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_CURRENT_SOURCE_DIR}/config/sample-os-logs-macos.txt
          $<TARGET_FILE_DIR:log-collector>/sample-os-logs-macos.txt
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_CURRENT_SOURCE_DIR}/config/app.config.json
          $<TARGET_FILE_DIR:log-collector>/app.config.json
  COMMENT "Copy profile, app config, and sample OS logs next to log-collector binary"
)

if(PORTAL_BUILD_TESTS)
  add_executable(log_collector_tests
    tests/test_client_context.cpp
    tests/test_collector.cpp
    tests/test_profile_loader.cpp
    tests/test_app_config_loader.cpp
    tests/test_trigger_event.cpp
    tests/test_parent_capture.cpp
    tests/test_reverse_payload_verify.cpp
    tests/test_device_registry.cpp
    tests/test_spool.cpp
    tests/test_crash_artifact.cpp
    tests/mock_publisher.cpp
  )
  target_link_libraries(log_collector_tests PRIVATE log_collector_internal GTest::gtest_main)
  target_include_directories(log_collector_tests PRIVATE include/tests)
  include(GoogleTest)
  gtest_discover_tests(log_collector_tests)
endif()
