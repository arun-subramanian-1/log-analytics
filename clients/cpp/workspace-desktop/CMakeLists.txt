add_executable(workspace-desktop main.cpp)
target_link_libraries(workspace-desktop PRIVATE log_collector_lib)

# Per-build product identity. Override via CMake -D or the build pipeline
# so each binary carries the exact SHA / build id it was compiled from.
if(NOT DEFINED WORKSPACE_DESKTOP_COMMIT_SHA)
  set(WORKSPACE_DESKTOP_COMMIT_SHA "dev-unset")
endif()
if(NOT DEFINED WORKSPACE_DESKTOP_VERSION)
  set(WORKSPACE_DESKTOP_VERSION "0.0.0-dev")
endif()
if(NOT DEFINED WORKSPACE_DESKTOP_BUILD_HASH)
  set(WORKSPACE_DESKTOP_BUILD_HASH "0")
endif()
target_compile_definitions(workspace-desktop PRIVATE
  PORTAL_PRODUCT_ID="workspace-desktop"
  PORTAL_PRODUCT_VERSION="${WORKSPACE_DESKTOP_VERSION}"
  PORTAL_PRODUCT_COMMIT_SHA="${WORKSPACE_DESKTOP_COMMIT_SHA}"
  PORTAL_PRODUCT_BUILD_HASH="${WORKSPACE_DESKTOP_BUILD_HASH}"
)

add_custom_command(
  TARGET workspace-desktop POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          $<TARGET_FILE:log-collector>
          $<TARGET_FILE_DIR:workspace-desktop>/log-collector
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_SOURCE_DIR}/log-collector/config/portal-collector-profile.json
          $<TARGET_FILE_DIR:workspace-desktop>/portal-collector-profile.json
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          ${CMAKE_SOURCE_DIR}/log-collector/config/app.config.json
          $<TARGET_FILE_DIR:workspace-desktop>/app.config.json
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          $<TARGET_FILE:portal-spool-scheduler>
          $<TARGET_FILE_DIR:workspace-desktop>/portal-spool-scheduler
  COMMENT "Install log-collector, scheduler, and profile next to workspace-desktop"
)

if(PORTAL_BUILD_TESTS)
  add_executable(workspace_desktop_tests tests/test_workspace_main.cpp)
  target_link_libraries(workspace_desktop_tests PRIVATE log_collector_lib GTest::gtest_main)
  include(GoogleTest)
  gtest_discover_tests(workspace_desktop_tests)
endif()
