#include <iostream>

#include "log_collector_lib/launcher.hpp"
#include "log_collector_lib/macros.hpp"

#ifndef PORTAL_PRODUCT_ID
#define PORTAL_PRODUCT_ID "workspace-desktop"
#endif
#ifndef PORTAL_PRODUCT_VERSION
#define PORTAL_PRODUCT_VERSION "0.0.0-dev"
#endif
#ifndef PORTAL_PRODUCT_COMMIT_SHA
#define PORTAL_PRODUCT_COMMIT_SHA "dev-unset"
#endif
#ifndef PORTAL_PRODUCT_BUILD_HASH
#define PORTAL_PRODUCT_BUILD_HASH "0"
#endif

int main() {
  log_collector_lib::init({PORTAL_PRODUCT_ID, PORTAL_PRODUCT_VERSION, PORTAL_PRODUCT_COMMIT_SHA,
                          PORTAL_PRODUCT_BUILD_HASH});

  LOG_INFO("Bootstrap", "Enterprise Workspace started");
  LOG_INFO("AuthService", "User session opened");
  REPORT_ERROR("AUTH_TIMEOUT.LOGIN.V1", "Token validation timed out");
  std::cout << "workspace-desktop scenario dispatched to log-collector\n";
  return 0;
}
