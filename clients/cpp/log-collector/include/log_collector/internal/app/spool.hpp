#pragma once

#include <string>
#include <vector>

namespace log_collector {
namespace app {

/** Root spool directory (PORTAL_SPOOL_DIR or platform default). */
std::string spool_directory();

/** Copy trigger file into spool as <id>.pending for scheduler drain. Returns spool path. */
std::string enqueue_trigger_copy(const std::string& trigger_path);

/** List pending trigger paths (sorted). */
std::vector<std::string> list_pending_triggers();

/** Mark trigger processed (.pending → .done). */
void mark_trigger_done(const std::string& spool_trigger_path);

/** Subdirectory for crash / capture artifacts. */
std::string spool_artifacts_directory();

}  // namespace app
}  // namespace log_collector
