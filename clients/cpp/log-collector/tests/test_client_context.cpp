#include <gtest/gtest.h>

#include "log_collector/internal/client_context.hpp"

TEST(ClientContextTest, ToJsonContainsRequiredFields) {
  log_collector::ClientContext ctx;
  ctx.tenant_id = "acme";
  ctx.product = "enterprise-workspace";
  ctx.version = "1.4.2+4821";
  ctx.event_time = "2024-01-15T10:00:00Z";
  ctx.sku = "enterprise";
  ctx.license_id = "LIC-1";
  ctx.device_id = "device-uuid-abc";

  std::string json = log_collector::to_json(ctx);
  EXPECT_NE(json.find("acme"), std::string::npos);
  EXPECT_NE(json.find("enterprise-workspace"), std::string::npos);
  EXPECT_NE(json.find("1.4.2+4821"), std::string::npos);
  EXPECT_NE(json.find("enterprise"), std::string::npos);
  EXPECT_NE(json.find("\"device_id\":\"device-uuid-abc\""), std::string::npos);
}
