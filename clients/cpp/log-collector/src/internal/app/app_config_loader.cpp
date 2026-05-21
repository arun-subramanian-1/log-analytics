#include "log_collector/internal/app/app_config.hpp"

#include <cstdlib>

#include "log_collector/internal/app/json_flat.hpp"
#include "log_collector/internal/app/paths_util.hpp"

namespace log_collector {
namespace app {

AppConfig AppConfig::defaults() { return AppConfig{}; }

namespace {

AppConfig parse_app_config_json(const std::string& json) {
  AppConfig cfg;
  const std::string ingestion = extract_json_string(json, "ingestion_url");
  if (!ingestion.empty()) {
    cfg.ingestion_url = ingestion;
  }
  const std::string tenant = extract_json_string(json, "tenant_id");
  if (!tenant.empty()) {
    cfg.tenant_id = tenant;
  }
  cfg.case_id = extract_json_string(json, "case_id");
  cfg.spawn_collector = extract_json_bool(json, "spawn_collector", true);
  cfg.enable_spool = extract_json_bool(json, "enable_spool", true);
  cfg.spool_dir = extract_json_string(json, "spool_dir");
  cfg.os_log_last = extract_json_string(json, "os_log_last");
  if (cfg.os_log_last.empty()) {
    cfg.os_log_last = "2m";
  }
  cfg.os_log_fixture = extract_json_string(json, "os_log_fixture");
  cfg.device_cache_path = extract_json_string(json, "device_cache_path");
  cfg.collector_bin = extract_json_string(json, "collector_bin");
  cfg.reverse_payload_ed25519_public_key =
      extract_json_string(json, "reverse_payload_ed25519_public_key");
  return cfg;
}

void apply_env_overrides(AppConfig& cfg) {
  if (const std::string v = env_or_empty("INGESTION_URL"); !v.empty()) {
    cfg.ingestion_url = v;
  }
  if (const std::string v = env_or_empty("TENANT_ID"); !v.empty()) {
    cfg.tenant_id = v;
  }
  if (const std::string v = env_or_empty("CASE_ID"); !v.empty()) {
    cfg.case_id = v;
  }
  if (const std::string v = env_or_empty("PORTAL_SPAWN_COLLECTOR"); !v.empty()) {
    cfg.spawn_collector = (v != "0" && v != "false");
  }
  if (const std::string v = env_or_empty("PORTAL_ENABLE_SPOOL"); !v.empty()) {
    cfg.enable_spool = (v != "0" && v != "false");
  }
  if (const std::string v = env_or_empty("PORTAL_SPOOL_DIR"); !v.empty()) {
    cfg.spool_dir = v;
  }
  if (const std::string v = env_or_empty("PORTAL_OS_LOG_LAST"); !v.empty()) {
    cfg.os_log_last = v;
  }
  if (const std::string v = env_or_empty("PORTAL_OS_LOG_FIXTURE"); !v.empty()) {
    cfg.os_log_fixture = v;
  }
  if (const std::string v = env_or_empty("PORTAL_DEVICE_CACHE"); !v.empty()) {
    cfg.device_cache_path = v;
  }
  if (const std::string v = env_or_empty("PORTAL_COLLECTOR_BIN"); !v.empty()) {
    cfg.collector_bin = v;
  }
  if (const std::string v = env_or_empty("REVERSE_PAYLOAD_ED25519_PUBLIC_KEY"); !v.empty()) {
    cfg.reverse_payload_ed25519_public_key = v;
  }
}

}  // namespace

std::vector<std::string> AppConfigLoader::default_search_paths(const std::string& executable_dir) {
  std::vector<std::string> paths;
  if (const std::string explicit_path = env_or_empty("PORTAL_APP_CONFIG"); !explicit_path.empty()) {
    paths.push_back(explicit_path);
  }
  paths.push_back(executable_dir + "/app.config.json");
#if defined(__APPLE__)
  if (const char* home = std::getenv("HOME")) {
    paths.push_back(std::string(home) + "/Library/Application Support/PortalCollector/app.config.json");
  }
#elif defined(_WIN32)
  if (const char* pd = std::getenv("PROGRAMDATA")) {
    paths.push_back(std::string(pd) + "\\PortalCollector\\app.config.json");
  }
#endif
  paths.push_back("config/app.config.json");
  return paths;
}

AppConfigLoadResult AppConfigLoader::load_file(const std::string& path) {
  AppConfigLoadResult result;
  const std::string json = read_file(path);
  if (json.empty()) {
    result.error_message = "cannot read app config: " + path;
    return result;
  }
  result.config = parse_app_config_json(json);
  result.loaded_from_path = path;
  result.success = true;
  return result;
}

AppConfigLoadResult AppConfigLoader::load() {
  const auto paths = default_search_paths(executable_directory());
  for (const auto& path : paths) {
    if (path.empty()) {
      continue;
    }
    auto attempt = load_file(path);
    if (attempt.success) {
      apply_env_overrides(attempt.config);
      return attempt;
    }
  }
  AppConfigLoadResult fallback;
  fallback.config = AppConfig::defaults();
  apply_env_overrides(fallback.config);
  fallback.success = true;
  fallback.error_message = "app.config.json not found; using defaults";
  return fallback;
}

AppConfig AppConfigLoader::current() {
  static AppConfig cached = [] {
    auto loaded = load();
    return loaded.config;
  }();
  return cached;
}

}  // namespace app
}  // namespace log_collector
