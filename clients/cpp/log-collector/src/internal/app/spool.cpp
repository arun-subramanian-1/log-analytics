#include "log_collector/internal/app/spool.hpp"

#include "log_collector/internal/app/app_config.hpp"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>

#if defined(__APPLE__)
#include <copyfile.h>
#endif

namespace log_collector {
namespace app {

namespace {

bool ensure_dir(const std::string& path) {
  if (path.empty()) return false;
  std::string cmd = "mkdir -p \"" + path + "\"";
  return system(cmd.c_str()) == 0;
}

std::string read_file(const std::string& path) {
  std::ifstream in(path);
  if (!in) return "";
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

void write_file(const std::string& path, const std::string& body) {
  std::ofstream out(path);
  out << body;
}

bool copy_file(const std::string& src, const std::string& dst) {
#if defined(__APPLE__)
  if (copyfile(src.c_str(), dst.c_str(), nullptr, COPYFILE_ALL) == 0) {
    return true;
  }
#endif
  std::ifstream in(src, std::ios::binary);
  std::ofstream out(dst, std::ios::binary);
  if (!in || !out) return false;
  out << in.rdbuf();
  return true;
}

}  // namespace

std::string spool_directory() {
  if (!AppConfigLoader::current().spool_dir.empty()) {
    return AppConfigLoader::current().spool_dir;
  }
#if defined(__APPLE__)
  if (const char* home = std::getenv("HOME")) {
    return std::string(home) + "/Library/Caches/PortalCollector/spool";
  }
#elif defined(_WIN32)
  if (const char* local = std::getenv("LOCALAPPDATA")) {
    return std::string(local) + "\\PortalCollector\\spool";
  }
#else
  if (const char* home = std::getenv("HOME")) {
    return std::string(home) + "/.portal-collector/spool";
  }
#endif
  return "/tmp/portal_spool";
}

std::string spool_artifacts_directory() {
  const std::string dir = spool_directory() + "/artifacts";
  ensure_dir(dir);
  return dir;
}

std::string enqueue_trigger_copy(const std::string& trigger_path) {
  const std::string dir = spool_directory();
  ensure_dir(dir);

  const std::string body = read_file(trigger_path);
  if (body.empty()) return "";

  std::string id = "evt";
  const std::string key = "error_instance_id=";
  size_t pos = body.find(key);
  if (pos != std::string::npos) {
    size_t start = pos + key.size();
    size_t end = body.find('\n', start);
    id = body.substr(start, end == std::string::npos ? std::string::npos : end - start);
  }

  const std::string dest = dir + "/" + id + ".pending";
  if (!copy_file(trigger_path, dest)) {
    write_file(dest, body);
  }
  return dest;
}

std::vector<std::string> list_pending_triggers() {
  std::vector<std::string> out;
  const std::string dir = spool_directory();
  std::string cmd = "ls -1 \"" + dir + "\"/*.pending 2>/dev/null";
  FILE* pipe = popen(cmd.c_str(), "r");
  if (!pipe) return out;
  char line[4096];
  while (fgets(line, sizeof(line), pipe) != nullptr) {
    std::string path = line;
    while (!path.empty() && (path.back() == '\n' || path.back() == '\r')) {
      path.pop_back();
    }
    if (!path.empty()) out.push_back(path);
  }
  pclose(pipe);
  return out;
}

void mark_trigger_done(const std::string& spool_trigger_path) {
  if (spool_trigger_path.size() > 8 &&
      spool_trigger_path.substr(spool_trigger_path.size() - 8) == ".pending") {
    const std::string done = spool_trigger_path.substr(0, spool_trigger_path.size() - 8) + ".done";
    std::rename(spool_trigger_path.c_str(), done.c_str());
  }
}

}  // namespace app
}  // namespace log_collector
