#include "log_collector/internal/app/runtime_config.hpp"

#include "log_collector/internal/app/app_config.hpp"

namespace log_collector {
namespace app {

RuntimeConfig::RuntimeConfig(std::string ingestion_url, std::string tenant_id, std::string case_id)
    : ingestion_url_(std::move(ingestion_url)),
      tenant_id_(std::move(tenant_id)),
      case_id_(std::move(case_id)) {}

RuntimeConfig RuntimeConfig::from_environment() {
  const AppConfig cfg = AppConfigLoader::current();
  return RuntimeConfig{cfg.ingestion_url, cfg.tenant_id, cfg.case_id};
}

}  // namespace app
}  // namespace log_collector
