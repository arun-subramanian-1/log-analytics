#pragma once

#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "log_collector/internal/client_context.hpp"
#include "log_collector/internal/publisher.hpp"

namespace log_collector {

/**
 * Shared log collector used by enterprise desktop apps (workspace, insights, etc.).
 * Buffers application log lines and flushes to the portal ingestion API.
 */
class LogCollector {
 public:
  LogCollector(ClientContext ctx, std::string case_id,
               std::shared_ptr<ILogPublisher> publisher);

  void set_device_id(const std::string& device_id);
  void log_info(const std::string& module, const std::string& message);
  void log_error(const std::string& module, const std::string& error_code,
                 const std::string& message);
  /** Lane B: publish client-declared error_id with current buffer as context. */
  bool report_error(const ErrorReport& report);
  /** Flush buffered lines as a raw_text batch (Lane A). */
  UploadResult flush();

  const std::vector<std::string>& buffer() const { return lines_; }
  size_t line_count() const { return lines_.size(); }

 private:
  std::string format_line(const std::string& level, const std::string& module,
                          const std::string& message,
                          const std::string& error_code = "") const;

  ClientContext ctx_;
  std::string case_id_;
  std::shared_ptr<ILogPublisher> publisher_;
  std::vector<std::string> lines_;
  mutable std::mutex mutex_;
};

}  // namespace log_collector
