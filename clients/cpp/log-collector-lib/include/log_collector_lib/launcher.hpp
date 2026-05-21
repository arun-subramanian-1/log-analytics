#pragma once

#include <functional>
#include <string>

namespace log_collector_lib {

enum class Severity { Info, Warning, Error, Fatal };

/**
 * Identity of the product binary that links log_collector_lib.
 *
 * Set by the product app via compile-time defines (CMake
 * `target_compile_definitions`) and registered with `init()` once at startup.
 * log_collector_lib writes these into every trigger file so the collector
 * can attribute each report to the calling binary's build.
 */
struct ProductIdentity {
  std::string product_id;        // e.g. "workspace-desktop"
  std::string product_version;   // e.g. "1.4.2"
  std::string commit_sha;        // git SHA of this product binary
  std::string build_hash;        // CI build id of this product binary
};

/** Register product identity once (typically from main()). Safe to call multiple times. */
void init(const ProductIdentity& identity);

/** Currently registered identity (empty fields if init() was never called). */
const ProductIdentity& current_identity();

/** Result of spawn attempt (for tests). */
struct SpawnResult {
  bool launched = false;
  std::string trigger_path;
  std::string collector_bin;
  std::string error_message;
};

using SpawnHook = std::function<SpawnResult(const std::string& collector_bin, const std::string& trigger_path)>;

/** Default: fork+exec on POSIX, CreateProcess on Windows. */
SpawnResult default_spawn(const std::string& collector_bin, const std::string& trigger_path);

/** Install spawn hook (nullptr restores default). For unit tests only. */
void set_spawn_hook(SpawnHook hook);

/** Append an in-memory app log line (Lane A). Included in the next REPORT_* upload. */
void log_app_info(const char* module, const std::string& message);

/** Clear buffered app log lines (tests). */
void clear_app_log_buffer();

/**
 * Write trigger file and spawn log-collector. Returns immediately.
 * Only Warning / Error / Fatal — not Info (use log_app_info).
 */
void dispatch(Severity severity, const std::string& error_id, const char* file, int line,
              const char* func, const std::string& message);

}  // namespace log_collector_lib
