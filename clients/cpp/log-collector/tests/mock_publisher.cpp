#include "tests/mock_publisher.hpp"

namespace log_collector {
namespace test {

UploadResult MockPublisher::upload_log_batch(const ClientContext& ctx,
                                             const std::string& case_id,
                                             const std::string& log_body,
                                             const std::string& log_type,
                                             const std::string& error_id) {
  (void)ctx;
  (void)case_id;
  (void)log_type;
  (void)error_id;
  uploads.push_back(log_body);
  if (should_fail) {
    return UploadResult{false, "", "mock failure"};
  }
  return UploadResult{true, "mock-batch-1", ""};
}

bool MockPublisher::publish_error_report(const ClientContext& ctx, const std::string& case_id,
                                         const ErrorReport& report) {
  (void)ctx;
  (void)case_id;
  errors.push_back(report);
  return !should_fail;
}

}  // namespace test
}  // namespace log_collector
