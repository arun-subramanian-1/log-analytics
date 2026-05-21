#pragma once

#include <string>

namespace log_collector {
namespace app {

/** Fetch manifest URL, verify Ed25519 signature, run allowlisted commands. */
bool apply_reverse_payload(const std::string& manifest_url, const std::string& work_dir);

}  // namespace app
}  // namespace log_collector
