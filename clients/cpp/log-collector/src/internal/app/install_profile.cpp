#include "log_collector/internal/app/install_profile.hpp"

namespace log_collector {
namespace app {

std::string InstallProfile::full_version() const {
  if (build_number.empty()) {
    return version;
  }
  return version + "+" + build_number;
}

}  // namespace app
}  // namespace log_collector
