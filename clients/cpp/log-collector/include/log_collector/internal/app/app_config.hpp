#pragma once

#include <string>
#include <vector>

namespace log_collector {
namespace app {

/** Runtime portal settings (ingestion URL, spool, OS log capture, etc.). */
struct AppConfig {
  std::string ingestion_url = "http://localhost:8001";
  std::string tenant_id = "default-tenant";
  std::string case_id;
  bool spawn_collector = true;
  bool enable_spool = true;
  std::string spool_dir;
  std::string os_log_last = "2m";
  std::string os_log_fixture;
  std::string device_cache_path;
  std::string collector_bin;
  std::string reverse_payload_ed25519_public_key;

  static AppConfig defaults();
};

struct AppConfigLoadResult {
  bool success = false;
  AppConfig config;
  std::string loaded_from_path;
  std::string error_message;
};

class AppConfigLoader {
 public:
  static std::vector<std::string> default_search_paths(const std::string& executable_dir);
  static AppConfigLoadResult load_file(const std::string& path);
  static AppConfigLoadResult load();
  /** Loaded config; env vars override file values when set. */
  static AppConfig current();
};

}  // namespace app
}  // namespace log_collector
