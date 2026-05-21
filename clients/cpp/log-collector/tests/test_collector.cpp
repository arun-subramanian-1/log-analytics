#include <gtest/gtest.h>
#include <memory>

#include "log_collector/internal/collector.hpp"
#include "tests/mock_publisher.hpp"

TEST(LogCollectorTest, BuffersAndFlushesLines) {
  log_collector::ClientContext ctx;
  ctx.product = "enterprise-workspace";
  ctx.version = "1.0.0";
  ctx.event_time = "2024-01-15T10:00:00Z";

  auto pub = std::make_shared<log_collector::test::MockPublisher>();
  log_collector::LogCollector collector(ctx, "case-1", pub);

  collector.log_info("Main", "started");
  collector.log_error("Auth", "AUTH_TIMEOUT", "connection timed out");
  EXPECT_EQ(collector.line_count(), 2u);

  auto result = collector.flush();
  EXPECT_TRUE(result.success);
  EXPECT_EQ(pub->uploads.size(), 1u);
  EXPECT_NE(pub->uploads[0].find("AUTH_TIMEOUT"), std::string::npos);
  EXPECT_EQ(collector.line_count(), 0u);
}

TEST(LogCollectorTest, ReportErrorDelegatesToPublisher) {
  log_collector::ClientContext ctx;
  ctx.product = "log-insights";
  auto pub = std::make_shared<log_collector::test::MockPublisher>();
  log_collector::LogCollector collector(ctx, "case-2", pub);

  log_collector::ErrorReport report;
  report.error_id = "DB_CONN.REFUSED.V1";
  report.message = "database unreachable";
  EXPECT_TRUE(collector.report_error(report));
  EXPECT_EQ(pub->errors.size(), 1u);
  EXPECT_EQ(pub->errors[0].error_id, "DB_CONN.REFUSED.V1");
}
