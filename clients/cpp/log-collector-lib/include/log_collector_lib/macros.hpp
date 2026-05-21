#pragma once

#include "log_collector_lib/launcher.hpp"

#define PORTAL_LOG_DISPATCH(sev, error_id, msg) \
  ::log_collector_lib::dispatch(sev, error_id, __FILE__, __LINE__, __func__, msg)

#define PORTAL_STR2(x) #x
#define PORTAL_STR(x) PORTAL_STR2(x)

#define LOG_INFO(module, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Info, \
                      ("LOG." module "." PORTAL_STR(__LINE__)), (msg))

#define REPORT_WARNING(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Warning, error_id, msg)

#define REPORT_ERROR(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Error, error_id, msg)

#define REPORT_FATAL(error_id, msg) \
  PORTAL_LOG_DISPATCH(::log_collector_lib::Severity::Fatal, error_id, msg)
