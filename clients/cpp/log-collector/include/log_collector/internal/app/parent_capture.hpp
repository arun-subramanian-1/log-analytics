#pragma once

#include <string>

namespace log_collector {
namespace app {

struct ParentCapture {
  std::string capture_status;
  std::string stack_text;
  std::string os_logs_text;
  std::string dump_path;
};

/** Best-effort stack sample + OS log excerpt from parent_pid. Non-fatal on failure. */
ParentCapture capture_parent(int parent_pid);

}  // namespace app
}  // namespace log_collector
