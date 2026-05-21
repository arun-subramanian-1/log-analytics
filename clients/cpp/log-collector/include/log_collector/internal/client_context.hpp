#pragma once

#include <string>

namespace log_collector {

/**
 * Wire-format value object posted to the server (X-Client-Context / body).
 *
 * `commit_sha` and `build_hash` identify the calling product binary; they
 * come from the trigger file. The server renders `source_url` from a
 * per-(tenant, product) template.
 */
struct ClientContext {
  std::string tenant_id = "default-tenant";
  std::string product;
  std::string version;
  std::string event_time;  // ISO-8601
  std::string sku;
  std::string license_id;
  std::string install_id;
  std::string device_id;
  std::string os;
  std::string os_version;
  std::string environment = "prod";
  std::string release_channel = "stable";
  std::string layout = "desktop";
  std::string commit_sha;
  std::string build_hash;
};

/** Serialize ClientContext to compact JSON for X-Client-Context header or form fields. */
std::string to_json(const ClientContext& ctx);

}  // namespace log_collector
