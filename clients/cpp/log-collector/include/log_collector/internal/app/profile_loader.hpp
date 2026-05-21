#pragma once

#include <string>
#include <vector>

#include "log_collector/internal/app/install_profile.hpp"

namespace log_collector {
namespace app {

struct ProfileLoadResult {
  InstallProfile profile;
  std::string loaded_from_path;
  bool success = false;
  std::string error_message;
};

/**
 * Loads install profile JSON at collector startup.
 *
 * Resolution order:
 *  1. PORTAL_COLLECTOR_PROFILE env (explicit path — dev/CI)
 *  2. Next to executable: portal-collector-profile.json
 *  3. Platform install dir (see profile_loader.cpp)
 *  4. Optional relative fallback paths (POC)
 *
 * Production: replace (2–3) with signed app-bundled resource or secure store
 * (macOS: signed resource in .app bundle; Windows: ProgramData + catalog signature).
 */
class ProfileLoader {
 public:
  static ProfileLoadResult load(const std::vector<std::string>& extra_search_paths = {});

  static ProfileLoadResult load_file(const std::string& path);

  /** Paths tried when load() is called (for logging / support). */
  static std::vector<std::string> default_search_paths(const std::string& executable_dir);
};

}  // namespace app
}  // namespace log_collector
