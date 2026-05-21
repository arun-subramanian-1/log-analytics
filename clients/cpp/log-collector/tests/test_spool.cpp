#include <cstdlib>
#include <fstream>
#include <gtest/gtest.h>

#include "log_collector/internal/app/spool.hpp"
#include "log_collector/internal/app/trigger_event.hpp"

TEST(SpoolTest, EnqueueAndListPending) {
  const std::string dir = "/tmp/portal_test_spool";
  setenv("PORTAL_SPOOL_DIR", dir.c_str(), 1);
  system(("rm -rf \"" + dir + "\"").c_str());
  system(("mkdir -p \"" + dir + "\"").c_str());

  const std::string trigger = dir + "/trigger.tmp";
  std::ofstream out(trigger);
  out << "parent_pid=1\nerror_instance_id=test-uuid-1\nseverity=error\n";
  out.close();

  const std::string spooled = log_collector::app::enqueue_trigger_copy(trigger);
  EXPECT_FALSE(spooled.empty());

  const auto pending = log_collector::app::list_pending_triggers();
  ASSERT_GE(pending.size(), 1u);
  EXPECT_NE(pending[0].find("test-uuid-1.pending"), std::string::npos);

  log_collector::app::mark_trigger_done(pending[0]);
  system(("rm -rf \"" + dir + "\"").c_str());
}
