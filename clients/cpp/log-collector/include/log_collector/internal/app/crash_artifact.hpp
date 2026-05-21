#pragma once

#include <string>

#include "log_collector/internal/app/parent_capture.hpp"

namespace log_collector {
namespace app {

/**
 * Persist parent capture to spool artifacts (Crashpad/Breakpad-style POC).
 * Production: replace with out-of-process minidump handler.
 */
std::string persist_crash_artifact(const ParentCapture& capture,
                                     const std::string& error_instance_id);

}  // namespace app
}  // namespace log_collector
