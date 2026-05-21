#include <gtest/gtest.h>

#include "log_collector_lib/launcher.hpp"

TEST(WorkspaceMainTest, DispatchesWithoutThrowing) {
  log_collector_lib::set_spawn_hook(
      [](const std::string&, const std::string&) {
        log_collector_lib::SpawnResult r;
        r.launched = true;
        return r;
      });
  EXPECT_NO_THROW({
    log_collector_lib::dispatch(log_collector_lib::Severity::Error, "AUTH_TIMEOUT.LOGIN.V1",
                                "auth.cpp", 1, "main", "timeout");
  });
  log_collector_lib::set_spawn_hook(nullptr);
}
