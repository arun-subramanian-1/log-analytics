#pragma once

#include <vector>

#include "log_collector/internal/publisher.hpp"

namespace log_collector {
namespace test {

class MockPublisher : public ILogPublisher {
 public:
  UploadResult upload_log_batch(const ClientContext& ctx, const std::string& case_id,
                                const std::string& log_body, const std::string& log_type,
                                const std::string& error_id) override;

  bool publish_error_report(const ClientContext& ctx, const std::string& case_id,
                            const ErrorReport& report) override;

  std::vector<std::string> uploads;
  std::vector<ErrorReport> errors;
  bool should_fail = false;

 private:
  UploadResult last_upload_{};
};

}  // namespace test
}  // namespace log_collector
