#pragma once

#include <string>

#include "log_collector/internal/app/install_profile.hpp"
#include "log_collector/internal/app/trigger_event.hpp"
#include "log_collector/internal/client_context.hpp"

namespace log_collector {
namespace app {

struct HandshakeResponse {
  bool success = false;
  std::string case_id;
  std::string throttle_decision;
  std::string source_url;
  std::string reverse_payload_url;
  std::string error_message;
};

/**
 * Build a ClientContext for the upcoming handshake.
 *
 * Product / version / commit_sha / build_hash come from the trigger's
 * caller_* fields (set by log_collector_lib::init() in the product app).
 * The install profile is used as a fallback for these fields and supplies
 * all other ClientContext values (tenant, license, OS, …).
 */
ClientContext build_client_context(const InstallProfile& profile, const TriggerEvent& trigger,
                                   const std::string& tenant_id);

ClientContext build_client_context(const InstallProfile& profile, const std::string& tenant_id);

HandshakeResponse post_error_report(const std::string& ingestion_url, const ClientContext& ctx,
                                    const TriggerEvent& trigger, const std::string& capture_body);

}  // namespace app
}  // namespace log_collector
