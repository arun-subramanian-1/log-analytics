#pragma once

#include <string>

namespace log_collector {
namespace app {

/** Runtime settings from environment (ingestion URL, tenant, case). */
class RuntimeConfig {
 public:
  RuntimeConfig(std::string ingestion_url, std::string tenant_id, std::string case_id);

  /** Loads app.config.json (env overrides optional). */
  static RuntimeConfig from_environment();

  const std::string& ingestion_url() const { return ingestion_url_; }
  const std::string& tenant_id() const { return tenant_id_; }
  const std::string& case_id() const { return case_id_; }

  void set_case_id(std::string case_id) { case_id_ = std::move(case_id); }

 private:
  std::string ingestion_url_;
  std::string tenant_id_;
  std::string case_id_;
};

}  // namespace app
}  // namespace log_collector
