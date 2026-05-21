#include "log_collector/internal/app/trigger_event.hpp"

#include <fstream>
#include <sstream>

namespace log_collector {
namespace app {

namespace {

std::string trim(const std::string& s) {
  size_t start = s.find_first_not_of(" \t\r\n");
  if (start == std::string::npos) return "";
  size_t end = s.find_last_not_of(" \t\r\n");
  return s.substr(start, end - start + 1);
}

}  // namespace

bool TriggerEvent::load_from_file(const std::string& path, TriggerEvent& out) {
  std::ifstream in(path);
  if (!in) return false;
  std::string line;
  while (std::getline(in, line)) {
    const size_t eq = line.find('=');
    if (eq == std::string::npos) continue;
    const std::string key = trim(line.substr(0, eq));
    const std::string val = trim(line.substr(eq + 1));
    if (key == "parent_pid")
      out.parent_pid = std::stoi(val);
    else if (key == "parent_exe")
      out.parent_exe = val;
    else if (key == "severity")
      out.severity = val;
    else if (key == "error_id")
      out.error_id = val;
    else if (key == "file")
      out.file = val;
    else if (key == "line")
      out.line = std::stoi(val);
    else if (key == "func")
      out.func = val;
    else if (key == "message")
      out.message = val;
    else if (key == "error_instance_id")
      out.error_instance_id = val;
    else if (key == "profile_env_hint")
      out.profile_env_hint = val;
    else if (key == "caller_product")
      out.caller_product = val;
    else if (key == "caller_version")
      out.caller_version = val;
    else if (key == "caller_commit_sha")
      out.caller_commit_sha = val;
    else if (key == "caller_build_hash")
      out.caller_build_hash = val;
    else if (key == "app_log_line")
      out.app_log_lines.push_back(val);
  }
  return !out.error_id.empty();
}

}  // namespace app
}  // namespace log_collector
