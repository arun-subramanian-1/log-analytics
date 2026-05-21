#pragma once

#include <string>
#include <vector>

namespace log_collector {
namespace app {

/**
 * Trigger file written by log_collector_lib in the product process,
 * consumed by the collector.
 *
 * The `caller_*` fields identify the calling product binary (per-build SHA,
 * version, build hash, product id). They are set by the product app via
 * log_collector_lib::init(ProductIdentity{...}).
 */
struct TriggerEvent {
  int parent_pid = 0;
  std::string parent_exe;
  std::string severity;
  std::string error_id;
  std::string file;
  int line = 0;
  std::string func;
  std::string message;
  std::string error_instance_id;
  std::string profile_env_hint = "PORTAL_COLLECTOR_PROFILE";

  // Caller identity (product binary that linked log_collector_lib).
  std::string caller_product;
  std::string caller_version;
  std::string caller_commit_sha;
  std::string caller_build_hash;

  /** Lane A app log lines buffered in the product process before this report. */
  std::vector<std::string> app_log_lines;

  static bool load_from_file(const std::string& path, TriggerEvent& out);
};

}  // namespace app
}  // namespace log_collector
