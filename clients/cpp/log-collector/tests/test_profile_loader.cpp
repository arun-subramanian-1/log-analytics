#include <gtest/gtest.h>

#include "log_collector/internal/app/install_profile.hpp"
#include "log_collector/internal/app/profile_loader.hpp"

TEST(InstallProfileTest, FullVersionIncludesBuildNumber) {
  log_collector::app::InstallProfile p;
  p.version = "1.4.2";
  p.build_number = "4821";
  EXPECT_EQ(p.full_version(), "1.4.2+4821");
}

TEST(ProfileLoaderTest, LoadsJsonFile) {
  auto result = log_collector::app::ProfileLoader::load_file(
      "config/portal-collector-profile.json");
  if (!result.success) {
    GTEST_SKIP() << "POC json not in cwd: " << result.error_message;
  }
  EXPECT_EQ(result.profile.product_id, "enterprise-workspace");
  EXPECT_EQ(result.profile.version, "1.4.2");
  EXPECT_EQ(result.profile.build_number, "4821");
  EXPECT_EQ(result.profile.full_version(), "1.4.2+4821");
  EXPECT_FALSE(result.profile.device_id.empty())
      << "installer-generated device_id must be present in the install profile";
  EXPECT_EQ(result.profile.device_id, "11111111-2222-3333-4444-555555555555");
}
