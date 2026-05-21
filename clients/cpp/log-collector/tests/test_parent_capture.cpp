#include <gtest/gtest.h>

#include "log_collector/internal/app/parent_capture.hpp"

TEST(ParentCaptureTest, InvalidPidReturnsStatus) {
  const auto cap = log_collector::app::capture_parent(0);
  EXPECT_EQ(cap.capture_status, "invalid_pid");
}

TEST(ParentCaptureTest, SelfPidAttemptReturnsSomeStatus) {
  const auto cap = log_collector::app::capture_parent(getpid());
  EXPECT_FALSE(cap.capture_status.empty());
#if defined(__APPLE__) || defined(__linux__)
  EXPECT_FALSE(cap.os_logs_text.empty());
#endif
}
