#include <gtest/gtest.h>

#include "log_collector/internal/app/app_config.hpp"

TEST(AppConfigLoaderTest, LoadsJsonFile) {
  auto result = log_collector::app::AppConfigLoader::load_file("config/app.config.json");
  if (!result.success) {
    GTEST_SKIP() << "app.config.json not in cwd: " << result.error_message;
  }
  EXPECT_FALSE(result.config.ingestion_url.empty());
  EXPECT_EQ(result.config.tenant_id, "default-tenant");
  EXPECT_TRUE(result.config.spawn_collector);
  EXPECT_TRUE(result.config.enable_spool);
  EXPECT_EQ(result.config.os_log_last, "2m");
}

TEST(AppConfigTest, Defaults) {
  const auto cfg = log_collector::app::AppConfig::defaults();
  EXPECT_EQ(cfg.ingestion_url, "http://localhost:8001");
  EXPECT_EQ(cfg.tenant_id, "default-tenant");
  EXPECT_TRUE(cfg.spawn_collector);
}
