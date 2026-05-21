#pragma once

#include <memory>
#include <string>

#include "log_collector/internal/publisher.hpp"

namespace log_collector {

/** Factory Method: create HTTP or test publishers without exposing libcurl to apps. */
class PublisherFactory {
 public:
  enum class Backend { Curl, Mock };

  static std::shared_ptr<ILogPublisher> create(Backend backend, const std::string& base_url = "");
};

}  // namespace log_collector
