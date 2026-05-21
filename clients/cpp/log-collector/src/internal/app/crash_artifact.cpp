#include "log_collector/internal/app/crash_artifact.hpp"

#include <fstream>

#include "log_collector/internal/app/spool.hpp"

namespace log_collector {
namespace app {

std::string persist_crash_artifact(const ParentCapture& capture,
                                   const std::string& error_instance_id) {
  if (capture.stack_text.empty()) {
    return "";
  }
  const std::string dir = spool_artifacts_directory();
  const std::string path = dir + "/crash-" + error_instance_id + ".txt";
  std::ofstream out(path);
  out << "capture_status=" << capture.capture_status << "\n"
      << "handler=portal-crash-artifact-poc\n"
      << "--- stack/crash capture ---\n"
      << capture.stack_text;
  return path;
}

}  // namespace app
}  // namespace log_collector
