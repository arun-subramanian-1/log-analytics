#include "log_collector/internal/app/profile_loader.hpp"

#include "log_collector/internal/app/json_flat.hpp"
#include "log_collector/internal/app/paths_util.hpp"

namespace log_collector {
namespace app {

namespace {

InstallProfile parse_profile_json(const std::string& json) {
  InstallProfile p;
  p.product_id = extract_json_string(json, "product_id");
  p.version = extract_json_string(json, "version");
  p.build_number = extract_json_string(json, "build_number");
  p.sku = extract_json_string(json, "sku");
  p.license_id = extract_json_string(json, "license_id");
  p.install_id = extract_json_string(json, "install_id");
  p.device_id = extract_json_string(json, "device_id");
  p.os = extract_json_string(json, "os");
  p.os_version = extract_json_string(json, "os_version");
  p.layout = extract_json_string(json, "layout");
  p.release_channel = extract_json_string(json, "release_channel");
  p.environment = extract_json_string(json, "environment");
  p.agent_version = extract_json_string(json, "agent_version");
  if (p.layout.empty()) {
    p.layout = "desktop";
  }
  if (p.release_channel.empty()) {
    p.release_channel = "stable";
  }
  if (p.environment.empty()) {
    p.environment = "prod";
  }
  return p;
}

}  // namespace

std::vector<std::string> ProfileLoader::default_search_paths(const std::string& executable_dir) {
  std::vector<std::string> paths;
  if (const std::string explicit_path = env_or_empty("PORTAL_COLLECTOR_PROFILE"); !explicit_path.empty()) {
    paths.push_back(explicit_path);
  }
  paths.push_back(executable_dir + "/portal-collector-profile.json");
#if defined(__APPLE__)
  if (const char* home = std::getenv("HOME")) {
    paths.push_back(std::string(home) +
                     "/Library/Application Support/PortalCollector/portal-collector-profile.json");
  }
#elif defined(_WIN32)
  if (const char* pd = std::getenv("PROGRAMDATA")) {
    paths.push_back(std::string(pd) + "\\PortalCollector\\portal-collector-profile.json");
  }
#endif
  paths.push_back("config/portal-collector-profile.json");
  return paths;
}

ProfileLoadResult ProfileLoader::load_file(const std::string& path) {
  ProfileLoadResult result;
  const std::string json = read_file(path);
  if (json.empty()) {
    result.error_message = "cannot read profile: " + path;
    return result;
  }
  result.profile = parse_profile_json(json);
  if (!result.profile.valid()) {
    result.error_message = "invalid profile (product_id and version required): " + path;
    return result;
  }
  result.loaded_from_path = path;
  result.success = true;
  return result;
}

ProfileLoadResult ProfileLoader::load(const std::vector<std::string>& extra_search_paths) {
  auto paths = default_search_paths(executable_directory());
  paths.insert(paths.end(), extra_search_paths.begin(), extra_search_paths.end());
  for (const auto& path : paths) {
    if (path.empty()) {
      continue;
    }
    auto attempt = load_file(path);
    if (attempt.success) {
      return attempt;
    }
  }
  ProfileLoadResult fail;
  fail.error_message = "install profile not found in search paths";
  return fail;
}

}  // namespace app
}  // namespace log_collector
