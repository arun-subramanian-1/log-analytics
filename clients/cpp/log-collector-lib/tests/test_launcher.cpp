#include <fstream>
#include <gtest/gtest.h>

#include "log_collector_lib/launcher.hpp"

namespace {

std::string read_file(const std::string& path) {
  std::ifstream in(path);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

}  // namespace

TEST(LauncherTest, WritesTriggerFileWithoutNetwork) {
  std::string captured_trigger;
  std::string captured_bin;

  log_collector_lib::set_spawn_hook(
      [&](const std::string& bin, const std::string& trigger) {
        captured_bin = bin;
        captured_trigger = trigger;
        log_collector_lib::SpawnResult r;
        r.launched = true;
        r.trigger_path = trigger;
        r.collector_bin = bin;
        return r;
      });

  log_collector_lib::dispatch(log_collector_lib::Severity::Error, "AUTH_TIMEOUT.LOGIN.V1",
                              "auth.cpp", 42, "validate", "timeout");

  ASSERT_FALSE(captured_trigger.empty());
  ASSERT_FALSE(captured_bin.empty());
  const std::string content = read_file(captured_trigger);
  EXPECT_NE(content.find("error_id=AUTH_TIMEOUT.LOGIN.V1"), std::string::npos);
  EXPECT_NE(content.find("file=auth.cpp"), std::string::npos);
  EXPECT_NE(content.find("line=42"), std::string::npos);
  EXPECT_NE(content.find("profile_env_hint=portal-collector-profile.json"), std::string::npos);
  EXPECT_NE(content.find("app_config_hint=app.config.json"), std::string::npos);
  EXPECT_NE(content.find("error_instance_id="), std::string::npos);
  // Caller identity is always emitted (empty when init() not called).
  EXPECT_NE(content.find("caller_product="), std::string::npos);
  EXPECT_NE(content.find("caller_commit_sha="), std::string::npos);

  log_collector_lib::set_spawn_hook(nullptr);
  std::remove(captured_trigger.c_str());
}

TEST(LauncherTest, InitPopulatesCallerIdentityInTrigger) {
  std::string captured_trigger;
  log_collector_lib::set_spawn_hook(
      [&](const std::string& bin, const std::string& trigger) {
        (void)bin;
        captured_trigger = trigger;
        log_collector_lib::SpawnResult r;
        r.launched = true;
        r.trigger_path = trigger;
        return r;
      });

  log_collector_lib::init(
      {"workspace-desktop", "1.4.2", "abc123def456", "4821"});
  log_collector_lib::dispatch(log_collector_lib::Severity::Error, "E1",
                              "file.cpp", 7, "fn", "msg");

  ASSERT_FALSE(captured_trigger.empty());
  const std::string content = read_file(captured_trigger);
  EXPECT_NE(content.find("caller_product=workspace-desktop"), std::string::npos);
  EXPECT_NE(content.find("caller_version=1.4.2"), std::string::npos);
  EXPECT_NE(content.find("caller_commit_sha=abc123def456"), std::string::npos);
  EXPECT_NE(content.find("caller_build_hash=4821"), std::string::npos);

  // Reset so subsequent tests do not see stale identity.
  log_collector_lib::init({});
  log_collector_lib::set_spawn_hook(nullptr);
  std::remove(captured_trigger.c_str());
}

TEST(LauncherTest, LogInfoBuffersWithoutSpawnUntilReportError) {
  log_collector_lib::clear_app_log_buffer();
  bool spawned = false;
  log_collector_lib::set_spawn_hook([&](const std::string& bin, const std::string& trigger) {
    (void)bin;
    (void)trigger;
    spawned = true;
    log_collector_lib::SpawnResult r;
    r.launched = true;
    return r;
  });

  log_collector_lib::log_app_info("Bootstrap", "started");
  log_collector_lib::log_app_info("AuthService", "session opened");
  EXPECT_FALSE(spawned);

  std::string captured_trigger;
  log_collector_lib::set_spawn_hook([&](const std::string& bin, const std::string& trigger) {
    (void)bin;
    captured_trigger = trigger;
    log_collector_lib::SpawnResult r;
    r.launched = true;
    r.trigger_path = trigger;
    return r;
  });

  log_collector_lib::dispatch(log_collector_lib::Severity::Error, "AUTH_TIMEOUT.LOGIN.V1",
                              "auth.cpp", 42, "validate", "timeout");

  ASSERT_FALSE(captured_trigger.empty());
  const std::string content = read_file(captured_trigger);
  EXPECT_NE(content.find("app_log_line="), std::string::npos);
  EXPECT_NE(content.find("Bootstrap"), std::string::npos);
  EXPECT_NE(content.find("AuthService"), std::string::npos);

  log_collector_lib::clear_app_log_buffer();
  log_collector_lib::set_spawn_hook(nullptr);
  std::remove(captured_trigger.c_str());
}
