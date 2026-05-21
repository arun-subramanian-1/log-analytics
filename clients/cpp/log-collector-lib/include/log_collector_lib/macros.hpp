#pragma once

#include "log_collector_lib/launcher.hpp"

#define PORTAL_LOG_DISPATCH(sev, error_id, msg) \
  ::log_collector_lib::dispatch(sev, error_id, __FILE__, __LINE__, __func__, msg)

// App log only (Lane A buffer) — does not open a case. Flushed on next REPORT_*.
#define LOG_INFO(module, msg) ::log_collector_lib::log_app_info(module, msg)

#define REPORT_WARNING(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Warning, error_id, msg)

#define REPORT_ERROR(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Error, error_id, msg)

#define REPORT_FATAL(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Fatal, error_id, msg)

// User-reported issue: no exception fired in the app — the user clicked a
// "Report a problem" affordance. Reuses the Lane B pipeline so the server
// gets a case_id + reverse-payload manifest the same way as any other report.
//   symptom: short slug, e.g. "login_slow", "save_failed", "other"
//   msg:     free-text description from the user
#define REPORT_USER_ISSUE(symptom, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Warning, \
                      ("user.reported." symptom), (msg))
