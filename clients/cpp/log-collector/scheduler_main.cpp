/**
 * Drains pending trigger files from the spool and runs log-collector on each.
 * Use when product apps set spawn_collector=false in app.config.json (spool-only) or for retry.
 *
 *   portal-spool-scheduler --once
 *   portal-spool-scheduler --interval 30
 */
#include <sys/wait.h>

#include <chrono>
#include <cstdlib>
#include <iostream>
#include <thread>
#include <unistd.h>
#include <vector>

#include "log_collector/internal/app/app_config.hpp"
#include "log_collector/internal/app/spool.hpp"

#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

namespace {

std::string collector_binary() {
  const auto& cfg = log_collector::app::AppConfigLoader::current();
  if (!cfg.collector_bin.empty()) {
    return cfg.collector_bin;
  }
#if defined(__APPLE__)
  char path[4096];
  uint32_t size = sizeof(path);
  if (_NSGetExecutablePath(path, &size) == 0) {
    std::string p(path);
    size_t slash = p.find_last_of('/');
    if (slash != std::string::npos) {
      return p.substr(0, slash) + "/log-collector";
    }
  }
#endif
  return "./log-collector";
}

int drain_once(const std::string& collector_bin) {
  const auto pending = log_collector::app::list_pending_triggers();
  int processed = 0;
  for (const auto& path : pending) {
    pid_t pid = fork();
    if (pid < 0) {
      std::cerr << "fork failed for " << path << "\n";
      continue;
    }
    if (pid == 0) {
      execl(collector_bin.c_str(), collector_bin.c_str(), path.c_str(), nullptr);
      _exit(127);
    }
    int status = 0;
    waitpid(pid, &status, 0);
    if (status == 0) {
      log_collector::app::mark_trigger_done(path);
      ++processed;
    } else {
      std::cerr << "collector failed for " << path << " status=" << status << "\n";
    }
  }
  return processed;
}

}  // namespace

int main(int argc, char* argv[]) {
  int interval_sec = 0;
  for (int i = 1; i < argc; ++i) {
    if (std::string(argv[i]) == "--once") {
      interval_sec = 0;
    } else if (std::string(argv[i]) == "--interval" && i + 1 < argc) {
      interval_sec = std::atoi(argv[++i]);
    }
  }

  const std::string collector_bin = collector_binary();
  std::cout << "portal-spool-scheduler spool=" << log_collector::app::spool_directory()
            << " collector=" << collector_bin << "\n";

  if (interval_sec <= 0) {
    const int n = drain_once(collector_bin);
    std::cout << "drained " << n << " trigger(s)\n";
    return 0;
  }

  while (true) {
    const int n = drain_once(collector_bin);
    if (n > 0) {
      std::cout << "drained " << n << " trigger(s)\n";
    }
    std::this_thread::sleep_for(std::chrono::seconds(interval_sec));
  }
}
