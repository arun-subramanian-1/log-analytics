#include <iostream>
#include <string>

#include "log_collector_lib/launcher.hpp"
#include "log_collector_lib/macros.hpp"
#include "user_report_args.hpp"

#ifndef PORTAL_PRODUCT_ID
#define PORTAL_PRODUCT_ID "insights-desktop"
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

int main(int argc, char* argv[]) {
  log_collector_lib::init({PORTAL_PRODUCT_ID, PORTAL_PRODUCT_VERSION, PORTAL_PRODUCT_COMMIT_SHA,
                          PORTAL_PRODUCT_BUILD_HASH});

  LOG_INFO("Bootstrap", "Log Insights desktop started");

  std::string symptom;
  std::string description;
  if (insights_desktop::parse_user_report_flag(argc, argv, symptom, description)) {
    if (symptom == "login_slow") {
      REPORT_USER_ISSUE("login_slow", description);
    } else if (symptom == "save_failed") {
      REPORT_USER_ISSUE("save_failed", description);
    } else {
      REPORT_USER_ISSUE("other", description);
    }
    std::cout << "insights-desktop user-reported issue dispatched (" << symptom << ")\n";
    return 0;
  }

  REPORT_ERROR("DB_CONN.REFUSED.V1", "Primary datastore unreachable");
  std::cout << "insights-desktop error dispatched to log-collector\n";
  return 0;
}
