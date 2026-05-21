#include "log_collector/internal/app/paths_util.hpp"

#include <fstream>
#include <sstream>
#include <unistd.h>

#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

namespace log_collector {
namespace app {

std::string executable_directory() {
#if defined(__APPLE__)
  char path[4096];
  uint32_t size = sizeof(path);
  if (_NSGetExecutablePath(path, &size) == 0) {
    std::string p(path);
    const size_t slash = p.find_last_of('/');
    if (slash != std::string::npos) {
      return p.substr(0, slash);
    }
  }
#else
  char link[64];
  std::snprintf(link, sizeof(link), "/proc/%d/exe", getpid());
  char buf[4096];
  const ssize_t n = readlink(link, buf, sizeof(buf) - 1);
  if (n > 0) {
    buf[n] = '\0';
    std::string p(buf);
    const size_t slash = p.find_last_of('/');
    if (slash != std::string::npos) {
      return p.substr(0, slash);
    }
  }
#endif
  return ".";
}

std::string read_file(const std::string& path) {
  std::ifstream in(path);
  if (!in) {
    return "";
  }
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

std::string env_or_empty(const char* name) {
  const char* v = std::getenv(name);
  return v ? std::string(v) : std::string();
}

}  // namespace app
}  // namespace log_collector
