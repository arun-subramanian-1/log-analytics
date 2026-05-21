#include <gtest/gtest.h>

#include "log_collector_lib/launcher.hpp"

TEST(InsightsMainTest, DispatchesLaneBError) {
  log_collector_lib::set_spawn_hook(
      [](const std::string&, const std::string&) {
        log_collector_lib::SpawnResult r;
        r.launched = true;
        return r;
      });
  EXPECT_NO_THROW({
    log_collector_lib::dispatch(log_collector_lib::Severity::Error, "DB_CONN.REFUSED.V1",
                                "data.cpp", 10, "connect", "refused");
  });
  log_collector_lib::set_spawn_hook(nullptr);
}
