add_executable(insights-desktop main.cpp)
target_link_libraries(insights-desktop PRIVATE log_collector_lib)

# Per-build product identity. Override via CMake -D or the build pipeline.
if(NOT DEFINED INSIGHTS_DESKTOP_COMMIT_SHA)
  set(INSIGHTS_DESKTOP_COMMIT_SHA "dev-unset")
endif()
if(NOT DEFINED INSIGHTS_DESKTOP_VERSION)
  set(INSIGHTS_DESKTOP_VERSION "0.0.0-dev")
endif()
if(NOT DEFINED INSIGHTS_DESKTOP_BUILD_HASH)
  set(INSIGHTS_DESKTOP_BUILD_HASH "0")
endif()
target_compile_definitions(insights-desktop PRIVATE
  PORTAL_PRODUCT_ID="insights-desktop"
  PORTAL_PRODUCT_VERSION="${INSIGHTS_DESKTOP_VERSION}"
  PORTAL_PRODUCT_COMMIT_SHA="${INSIGHTS_DESKTOP_COMMIT_SHA}"
  PORTAL_PRODUCT_BUILD_HASH="${INSIGHTS_DESKTOP_BUILD_HASH}"
)

add_custom_command(
  TARGET insights-desktop POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          $<TARGET_FILE:log-collector>
          $<TARGET_FILE_DIR:insights-desktop>/log-collector
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_SOURCE_DIR}/log-collector/config/portal-collector-profile.json
          $<TARGET_FILE_DIR:insights-desktop>/portal-collector-profile.json
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_SOURCE_DIR}/log-collector/config/app.config.json
          $<TARGET_FILE_DIR:insights-desktop>/app.config.json
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          $<TARGET_FILE:portal-spool-scheduler>
          $<TARGET_FILE_DIR:insights-desktop>/portal-spool-scheduler
  COMMENT "Install log-collector, scheduler, and profile next to insights-desktop"
)

if(PORTAL_BUILD_TESTS)
  add_executable(insights_desktop_tests tests/test_insights_main.cpp)
  target_include_directories(insights_desktop_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
  target_link_libraries(insights_desktop_tests PRIVATE log_collector_lib GTest::gtest_main)
  include(GoogleTest)
  gtest_discover_tests(insights_desktop_tests)
endif()
