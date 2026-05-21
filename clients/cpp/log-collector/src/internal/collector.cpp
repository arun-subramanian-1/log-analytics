#include "log_collector/internal/collector.hpp"

#include <chrono>
#include <iomanip>
#include <sstream>

namespace log_collector {

namespace {

std::string iso_timestamp() {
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

}  // namespace

LogCollector::LogCollector(ClientContext ctx, std::string case_id,
                           std::shared_ptr<ILogPublisher> publisher)
    : ctx_(std::move(ctx)), case_id_(std::move(case_id)), publisher_(std::move(publisher)) {
  if (ctx_.event_time.empty()) {
    ctx_.event_time = iso_timestamp();
  }
}

void LogCollector::set_device_id(const std::string& device_id) {
  std::lock_guard<std::mutex> lock(mutex_);
  ctx_.device_id = device_id;
}

void LogCollector::log_info(const std::string& module, const std::string& message) {
  std::lock_guard<std::mutex> lock(mutex_);
  lines_.push_back(format_line("INFO", module, message));
}

void LogCollector::log_error(const std::string& module, const std::string& error_code,
                             const std::string& message) {
  std::lock_guard<std::mutex> lock(mutex_);
  lines_.push_back(format_line("ERROR", module, message, error_code));
}

std::string LogCollector::format_line(const std::string& level, const std::string& module,
                                      const std::string& message,
                                      const std::string& error_code) const {
  std::ostringstream os;
  os << iso_timestamp() << " " << level << " module=" << module;
  if (!error_code.empty()) {
    os << " error_code=" << error_code;
  }
  os << " " << message;
  return os.str();
}

bool LogCollector::report_error(const ErrorReport& report) {
  flush();
  return publisher_->publish_error_report(ctx_, case_id_, report);
}

UploadResult LogCollector::flush() {
  std::lock_guard<std::mutex> lock(mutex_);
  if (lines_.empty()) {
    return UploadResult{true, "", ""};
  }
  std::ostringstream body;
  for (size_t i = 0; i < lines_.size(); ++i) {
    if (i > 0) body << "\n";
    body << lines_[i];
  }
  lines_.clear();
  ctx_.event_time = iso_timestamp();
  return publisher_->upload_log_batch(ctx_, case_id_, body.str(), "raw_text");
}

}  // namespace log_collector
