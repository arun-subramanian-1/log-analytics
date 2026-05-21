#pragma once

#include <string>

namespace log_collector {
namespace app {

/**
 * Install-time profile loaded by the log-collector process at startup.
 *
 * Production should load from a signed / tamper-resistant location (app bundle
 * resource, ProgramData with ACLs, etc.).
 *
 * Per-build product identity (commit_sha, build_hash, product_id, version of
 * the calling binary) is supplied by the product app via
 * log_collector_lib::init(ProductIdentity{...}) and travels in the trigger
 * file as the `caller_*` fields. Source URL templates are server-side
 * per-(tenant, product) configuration.
 */
struct InstallProfile {
  std::string product_id;
  std::string version;       // semver, e.g. 1.4.2
  std::string build_number;  // CI/build id, e.g. 4821 or 20240520.3
  std::string sku;
  std::string license_id;
  std::string install_id;
  std::string device_id;  // installer-generated UUID; populated into ClientContext.device_id
  std::string os;
  std::string os_version;
  std::string layout = "desktop";
  std::string release_channel = "stable";
  std::string environment = "prod";
  std::string agent_version;  // reported on device register (default from env if empty)

  /** Semver + build, sent as ClientContext.version (e.g. 1.4.2+4821). */
  std::string full_version() const;
  bool valid() const { return !product_id.empty() && !version.empty(); }
};

}  // namespace app
}  // namespace log_collector
