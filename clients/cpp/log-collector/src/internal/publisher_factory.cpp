#include "log_collector/internal/publisher_factory.hpp"

namespace log_collector {

std::shared_ptr<ILogPublisher> PublisherFactory::create(Backend backend, const std::string& base_url) {
  switch (backend) {
    case Backend::Curl:
      return std::make_shared<CurlPublisher>(base_url);
    case Backend::Mock:
      return nullptr;  // tests inject MockPublisher directly
  }
  return std::make_shared<CurlPublisher>(base_url);
}

}  // namespace log_collector
