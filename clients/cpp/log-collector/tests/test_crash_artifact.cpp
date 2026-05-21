#include <cstdlib>
#include <fstream>
#include <gtest/gtest.h>

#include "log_collector/internal/app/crash_artifact.hpp"
#include "log_collector/internal/app/parent_capture.hpp"

TEST(CrashArtifactTest, PersistsStackToSpool) {
  const std::string dir = "/tmp/portal_test_spool_art";
  setenv("PORTAL_SPOOL_DIR", dir.c_str(), 1);
  system(("rm -rf \"" + dir + "\"").c_str());

  log_collector::app::ParentCapture cap;
  cap.capture_status = "sample_ok";
  cap.stack_text = "Thread 0 crashed\n";

  const std::string path =
      log_collector::app::persist_crash_artifact(cap, "inst-crash-001");
  EXPECT_FALSE(path.empty());
  std::ifstream in(path);
  std::string content((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  EXPECT_NE(content.find("sample_ok"), std::string::npos);
  EXPECT_NE(content.find("Thread 0 crashed"), std::string::npos);

  system(("rm -rf \"" + dir + "\"").c_str());
}
