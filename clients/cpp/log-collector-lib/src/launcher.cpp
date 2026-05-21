#include "log_collector_lib/launcher.hpp"

#include "log_collector/internal/app/app_config.hpp"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <random>
#include <sstream>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

namespace log_collector_lib {
namespace {

SpawnHook g_spawn_hook;
ProductIdentity g_identity;
std::vector<std::string> g_app_log_buffer;

std::string severity_string(Severity s) {
  switch (s) {
    case Severity::Info:
      return "info";
    case Severity::Warning:
      return "warning";
    case Severity::Error:
      return "error";
    case Severity::Fatal:
      return "fatal";
  }
  return "error";
}

std::string random_uuid() {
  static std::mt19937 rng{std::random_device{}()};
  std::uniform_int_distribution<int> dist(0, 15);
  const char* hex = "0123456789abcdef";
  std::string u;
  u.reserve(36);
  for (int i = 0; i < 32; ++i) {
    if (i == 8 || i == 12 || i == 16 || i == 20) u += '-';
    u += hex[dist(rng)];
  }
  return u;
}

std::string parent_executable_path() {
#if defined(__APPLE__)
  char path[4096];
  uint32_t size = sizeof(path);
  if (_NSGetExecutablePath(path, &size) == 0) {
    return std::string(path);
  }
#endif
  char link[64];
  std::snprintf(link, sizeof(link), "/proc/%d/exe", getpid());
  char buf[4096];
  ssize_t n = readlink(link, buf, sizeof(buf) - 1);
  if (n > 0) {
    buf[n] = '\0';
    return std::string(buf);
  }
  return "unknown";
}

std::string executable_directory() {
#if defined(__APPLE__)
  char path[4096];
  uint32_t size = sizeof(path);
  if (_NSGetExecutablePath(path, &size) == 0) {
    std::string p(path);
    size_t slash = p.find_last_of('/');
    if (slash != std::string::npos) return p.substr(0, slash);
  }
#endif
  return ".";
}

std::string resolve_collector_binary() {
  const auto& cfg = log_collector::app::AppConfigLoader::current();
  if (!cfg.collector_bin.empty()) {
    return cfg.collector_bin;
  }
  return executable_directory() + "/log-collector";
}

std::string default_spool_directory() {
  const auto& cfg = log_collector::app::AppConfigLoader::current();
  if (!cfg.spool_dir.empty()) {
    return cfg.spool_dir;
  }
#if defined(__APPLE__)
  if (const char* home = std::getenv("HOME")) {
    return std::string(home) + "/Library/Caches/PortalCollector/spool";
  }
#endif
  return "/tmp/portal_spool";
}

void copy_trigger_to_spool(const std::string& trigger_path) {
  if (!log_collector::app::AppConfigLoader::current().enable_spool) {
    return;
  }
  const std::string dir = default_spool_directory();
  std::string cmd = "mkdir -p \"" + dir + "\"";
  (void)system(cmd.c_str());

  std::ifstream in(trigger_path);
  if (!in) return;
  std::ostringstream body;
  body << in.rdbuf();
  const std::string content = body.str();
  if (content.empty()) return;

  std::string id = "evt";
  const std::string key = "error_instance_id=";
  size_t pos = content.find(key);
  if (pos != std::string::npos) {
    size_t start = pos + key.size();
    size_t end = content.find('\n', start);
    id = content.substr(start, end == std::string::npos ? std::string::npos : end - start);
  }

  const std::string dest = dir + "/" + id + ".pending";
  std::ofstream out(dest);
  out << content;
}

bool spawn_collector_enabled() {
  return log_collector::app::AppConfigLoader::current().spawn_collector;
}

std::string iso_timestamp_now() {
  using clock = std::chrono::system_clock;
  auto t = clock::to_time_t(clock::now());
  std::tm tm{};
#if defined(_WIN32)
  gmtime_s(&tm, &t);
#else
  gmtime_r(&t, &tm);
#endif
  std::ostringstream os;
  os << std::put_time(&tm, "%Y-%m-%dT%H:%M:%SZ");
  return os.str();
}

std::string escape_trigger_value(const std::string& s) {
  std::string out;
  for (char c : s) {
    if (c == '\n')
      out += "\\n";
    else if (c == '\r')
      out += "\\r";
    else if (c == '\\')
      out += "\\\\";
    else
      out += c;
  }
  return out;
}

std::string write_trigger_file(Severity severity, const std::string& error_id, const char* file,
                               int line, const char* func, const std::string& message,
                               const std::vector<std::string>& app_log_lines) {
  char tmpl[] = "/tmp/portal_trigger_XXXXXX";
  int fd = mkstemp(tmpl);
  if (fd < 0) return "";
  close(fd);

  std::ostringstream body;
  body << "parent_pid=" << getpid() << "\n"
       << "parent_exe=" << parent_executable_path() << "\n"
       << "severity=" << severity_string(severity) << "\n"
       << "error_id=" << error_id << "\n"
       << "file=" << file << "\n"
       << "line=" << line << "\n"
       << "func=" << func << "\n"
       << "message=" << message << "\n"
       << "error_instance_id=" << random_uuid() << "\n"
       << "caller_product=" << g_identity.product_id << "\n"
       << "caller_version=" << g_identity.product_version << "\n"
       << "caller_commit_sha=" << g_identity.commit_sha << "\n"
       << "caller_build_hash=" << g_identity.build_hash << "\n"
       << "profile_env_hint=portal-collector-profile.json\n"
       << "app_config_hint=app.config.json\n";
  for (const std::string& log_line : app_log_lines) {
    body << "app_log_line=" << escape_trigger_value(log_line) << "\n";
  }

  std::ofstream out(tmpl);
  out << body.str();
  out.close();
  return std::string(tmpl);
}

}  // namespace

void init(const ProductIdentity& identity) { g_identity = identity; }
const ProductIdentity& current_identity() { return g_identity; }

void set_spawn_hook(SpawnHook hook) { g_spawn_hook = std::move(hook); }

SpawnResult default_spawn(const std::string& collector_bin, const std::string& trigger_path) {
  SpawnResult result;
  result.collector_bin = collector_bin;
  result.trigger_path = trigger_path;

#if defined(_WIN32)
  (void)collector_bin;
  result.error_message = "Windows spawn not implemented in POC";
  return result;
#else
  pid_t pid = fork();
  if (pid < 0) {
    result.error_message = "fork failed";
    return result;
  }
  if (pid == 0) {
    execl(collector_bin.c_str(), collector_bin.c_str(), trigger_path.c_str(), nullptr);
    _exit(127);
  }
  result.launched = true;
  return result;
#endif
}

void log_app_info(const char* module, const std::string& message) {
  std::ostringstream line;
  line << iso_timestamp_now() << " [" << (module ? module : "app") << "] " << message;
  g_app_log_buffer.push_back(line.str());
  std::fprintf(stderr, "[INFO][%s] %s\n", module ? module : "app", message.c_str());
}

void clear_app_log_buffer() { g_app_log_buffer.clear(); }

void dispatch(Severity severity, const std::string& error_id, const char* file, int line,
              const char* func, const std::string& message) {
  if (severity == Severity::Info) {
    log_app_info("dispatch", message);
    return;
  }

  std::vector<std::string> app_logs = g_app_log_buffer;
  g_app_log_buffer.clear();

  const std::string trigger =
      write_trigger_file(severity, error_id, file, line, func, message, app_logs);
  if (trigger.empty()) return;

  copy_trigger_to_spool(trigger);

  if (!spawn_collector_enabled()) {
    return;
  }

  const std::string bin = resolve_collector_binary();
  SpawnHook hook = g_spawn_hook ? g_spawn_hook : SpawnHook(default_spawn);
  (void)hook(bin, trigger);
}

}  // namespace log_collector_lib
