#include <fstream>
#include <gtest/gtest.h>

#include "log_collector/internal/app/trigger_event.hpp"

TEST(TriggerEventTest, LoadsKeyValueFile) {
  const char* path = "/tmp/portal_test_trigger_evt";
  std::ofstream out(path);
  out << "parent_pid=1234\n"
         "error_id=TEST.ERR.V1\n"
         "severity=error\n"
         "message=hello\n";
  out.close();

  log_collector::app::TriggerEvent evt;
  ASSERT_TRUE(log_collector::app::TriggerEvent::load_from_file(path, evt));
  EXPECT_EQ(evt.parent_pid, 1234);
  EXPECT_EQ(evt.error_id, "TEST.ERR.V1");
  EXPECT_EQ(evt.message, "hello");
  std::remove(path);
}

TEST(TriggerEventTest, LoadsCallerIdentityFields) {
  const char* path = "/tmp/portal_test_trigger_caller";
  std::ofstream out(path);
  out << "error_id=CALLER.TEST.V1\n"
         "caller_product=workspace-desktop\n"
         "caller_version=1.4.2\n"
         "caller_commit_sha=deadbeef\n"
         "caller_build_hash=4821\n";
  out.close();

  log_collector::app::TriggerEvent evt;
  ASSERT_TRUE(log_collector::app::TriggerEvent::load_from_file(path, evt));
  EXPECT_EQ(evt.caller_product, "workspace-desktop");
  EXPECT_EQ(evt.caller_version, "1.4.2");
  EXPECT_EQ(evt.caller_commit_sha, "deadbeef");
  EXPECT_EQ(evt.caller_build_hash, "4821");
  std::remove(path);
}
