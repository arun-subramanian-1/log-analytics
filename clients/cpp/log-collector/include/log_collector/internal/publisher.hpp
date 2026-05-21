#pragma once

#include <string>
#include <vector>

#include "log_collector/internal/client_context.hpp"

namespace log_collector {

struct UploadResult {
  bool success = false;
  std::string batch_id;
  std::string error_message;
};

struct ErrorReport {
  std::string error_id;
  std::string severity = "error";
  std::string message;
  std::string idempotency_key;
};

class ILogPublisher {
 public:
  virtual ~ILogPublisher() = default;
  virtual UploadResult upload_log_batch(const ClientContext& ctx,
                                        const std::string& case_id,
                                        const std::string& log_body,
                                        const std::string& log_type = "raw_text",
                                        const std::string& error_id = "") = 0;
  virtual bool publish_error_report(const ClientContext& ctx,
                                    const std::string& case_id,
                                    const ErrorReport& report) = 0;
};

/** HTTP publisher using libcurl (multipart upload to ingestion service). */
class CurlPublisher : public ILogPublisher {
 public:
  explicit CurlPublisher(std::string base_url);

  UploadResult upload_log_batch(const ClientContext& ctx, const std::string& case_id,
                                const std::string& log_body, const std::string& log_type,
                                const std::string& error_id) override;

  bool publish_error_report(const ClientContext& ctx, const std::string& case_id,
                            const ErrorReport& report) override;

 private:
  std::string base_url_;
};

}  // namespace log_collector
