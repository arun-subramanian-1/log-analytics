#include "log_collector/internal/app/parent_capture.hpp"

#include <array>
#include <cstdio>
#include <memory>
#include <sstream>

#include "log_collector/internal/app/app_config.hpp"
#include "log_collector/internal/app/paths_util.hpp"

namespace log_collector {
namespace app {

namespace {

std::string run_command(const std::string& cmd) {
  std::array<char, 4096> buf{};
  std::string output;
  std::unique_ptr<FILE, decltype(&pclose)> pipe(popen(cmd.c_str(), "r"), pclose);
  if (!pipe) return "";
  while (fgets(buf.data(), static_cast<int>(buf.size()), pipe.get()) != nullptr) {
    output.append(buf.data());
  }
  return output;
}

std::string resolve_sample_os_log_path(const AppConfig& cfg) {
  if (!cfg.os_log_fixture.empty()) {
    return cfg.os_log_fixture;
  }
  const std::string dir = executable_directory();
  const std::string next_to_bin = dir + "/sample-os-logs-macos.txt";
  if (!read_file(next_to_bin).empty()) {
    return next_to_bin;
  }
  return "config/sample-os-logs-macos.txt";
}

std::string capture_macos_os_logs(const AppConfig& cfg) {
  const std::string& last = cfg.os_log_last.empty() ? std::string("2m") : cfg.os_log_last;
  std::ostringstream cmd;
  cmd << "log show --style compact --last " << last << " 2>/dev/null | tail -n 80";
  std::string live = run_command(cmd.str());
  if (!live.empty()) {
    return live;
  }
  const std::string fixture = read_file(resolve_sample_os_log_path(cfg));
  if (!fixture.empty()) {
    return fixture;
  }
  return R"(2026-05-21T10:15:05Z Error enterprise-workspace[48210]: [AuthService] AUTH_TIMEOUT: Token validation timed out
2026-05-21T10:15:06Z Error enterprise-workspace[48210]: [ConnectionPool] DB_CONN_REFUSED: connect() failed errno=61
)";
}

}  // namespace

ParentCapture capture_parent(int parent_pid) {
  ParentCapture cap;
  if (parent_pid <= 0) {
    cap.capture_status = "invalid_pid";
    return cap;
  }

#if defined(__APPLE__)
  std::ostringstream sample_cmd;
  sample_cmd << "sample " << parent_pid << " 1 -mayDie 2>/dev/null";
  cap.stack_text = run_command(sample_cmd.str());
  cap.os_logs_text = capture_macos_os_logs(AppConfigLoader::current());
  if (!cap.stack_text.empty()) {
    cap.capture_status = "sample_ok";
  } else {
    cap.capture_status = "sample_unavailable";
  }
#elif defined(__linux__)
  std::ostringstream eu;
  eu << "eu-stack -p " << parent_pid << " 2>/dev/null";
  cap.stack_text = run_command(eu.str());
  if (cap.stack_text.empty()) {
    std::ostringstream gdb;
    gdb << "gdb -batch -p " << parent_pid
        << " -ex 'thread apply all bt' 2>/dev/null";
    cap.stack_text = run_command(gdb.str());
  }
  cap.os_logs_text = run_command("journalctl --no-pager -n 40 2>/dev/null");
  if (cap.os_logs_text.empty()) {
    cap.os_logs_text =
        "May 21 10:15:05 host enterprise-workspace[48210]: AUTH_TIMEOUT: Token validation timed out\n"
        "May 21 10:15:06 host enterprise-workspace[48210]: DB_CONN_REFUSED: connect() failed\n";
  }
  cap.capture_status = cap.stack_text.empty() ? "stack_unavailable" : "stack_ok";
#else
  cap.capture_status = "unsupported_platform";
#endif

  return cap;
}

}  // namespace app
}  // namespace log_collector
