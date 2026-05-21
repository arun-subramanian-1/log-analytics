#include <cstdlib>
#include <fstream>
#include <gtest/gtest.h>

#include "log_collector/internal/app/device_registry.hpp"

TEST(DeviceRegistryTest, CacheRoundTrip) {
  const std::string path = "/tmp/portal_test_device_cache.json";
  setenv("PORTAL_DEVICE_CACHE", path.c_str(), 1);
  log_collector::app::save_cached_device_id("device-abc-123");
  EXPECT_EQ(log_collector::app::load_cached_device_id(), "device-abc-123");
  std::remove(path.c_str());
}

TEST(DeviceRegistryTest, CachePathUsesOverride) {
  setenv("PORTAL_DEVICE_CACHE", "/tmp/custom_device.json", 1);
  EXPECT_EQ(log_collector::app::device_cache_path(), "/tmp/custom_device.json");
}
