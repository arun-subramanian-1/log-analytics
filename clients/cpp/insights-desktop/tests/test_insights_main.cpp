#include <gtest/gtest.h>

#include <fstream>
#include <sstream>
#include <string>

#include "log_collector_lib/launcher.hpp"
#include "log_collector_lib/macros.hpp"
#include "user_report_args.hpp"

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

TEST(UserReportArgsTest, ParsesSymptomAndDescription) {
  char arg0[] = "insights-desktop";
  char arg1[] = "--report-issue=login_slow:User can't log in";
  char* argv[] = {arg0, arg1};
  std::string symptom, description;
  EXPECT_TRUE(insights_desktop::parse_user_report_flag(2, argv, symptom, description));
  EXPECT_EQ(symptom, "login_slow");
  EXPECT_EQ(description, "User can't log in");
}

TEST(UserReportArgsTest, AcceptsSymptomWithoutDescription) {
  char arg0[] = "insights-desktop";
  char arg1[] = "--report-issue=other";
  char* argv[] = {arg0, arg1};
  std::string symptom, description;
  EXPECT_TRUE(insights_desktop::parse_user_report_flag(2, argv, symptom, description));
  EXPECT_EQ(symptom, "other");
  EXPECT_FALSE(description.empty());
}

TEST(UserReportArgsTest, IgnoresUnrelatedArgsAndEmptySymptom) {
  char arg0[] = "insights-desktop";
  char arg1[] = "--verbose";
  char arg2[] = "--report-issue=";
  char* argv[] = {arg0, arg1, arg2};
  std::string symptom, description;
  EXPECT_FALSE(insights_desktop::parse_user_report_flag(3, argv, symptom, description));
}

TEST(UserReportMacroTest, ProducesUserReportedErrorIdNamespace) {
  // Hook captures the trigger file the lib writes; the test asserts the
  // error_id field starts with "user.reported.". This guarantees the
  // server-side wildcard rules (user.reported.*) will match.
  std::string captured_trigger_path;
  log_collector_lib::set_spawn_hook(
      [&captured_trigger_path](const std::string&, const std::string& trigger_path) {
        captured_trigger_path = trigger_path;
        log_collector_lib::SpawnResult r;
        r.launched = true;
        r.trigger_path = trigger_path;
        return r;
      });
  REPORT_USER_ISSUE("login_slow", "Login takes a long time");
  log_collector_lib::set_spawn_hook(nullptr);

  ASSERT_FALSE(captured_trigger_path.empty());
  std::ifstream in(captured_trigger_path);
  ASSERT_TRUE(in.good()) << "trigger file should exist at " << captured_trigger_path;
  std::ostringstream contents;
  contents << in.rdbuf();
  EXPECT_NE(contents.str().find("user.reported.login_slow"), std::string::npos)
      << "trigger file: " << contents.str();
}
