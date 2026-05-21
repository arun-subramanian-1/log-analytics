#pragma once

#include <string>

#include "log_collector/internal/app/install_profile.hpp"

namespace log_collector {
namespace app {

struct DeviceRegisterResult {
  bool success = false;
  std::string device_id;
  std::string error_message;
};

/** Path to cached device_id JSON (persists across collector runs). */
std::string device_cache_path();

std::string load_cached_device_id();
void save_cached_device_id(const std::string& device_id);

/**
 * Optional fleet-metadata helper (Rust agent / legacy POC).
 * Fleet upsert uses installer `device_id` from the install profile (not hostname).
 * When used: POST /api/v1/agent/register upserts hostname/os — does not mint UUIDs.
 */
DeviceRegisterResult ensure_device_registered(const std::string& ingestion_url,
                                              const std::string& tenant_id,
                                              const InstallProfile& profile);

}  // namespace app
}  // namespace log_collector
