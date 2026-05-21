#pragma once

#include <cstring>
#include <string>

namespace insights_desktop {

constexpr const char* kReportIssueFlag = "--report-issue=";

/**
 * Parse `--report-issue=<symptom>[:<description>]` out of an argv vector.
 *
 * Used by the product app to simulate a "Report a problem" UI affordance.
 * Returns true and fills `symptom` / `description` when the flag is present
 * and the symptom slug is non-empty.
 */
inline bool parse_user_report_flag(int argc, char* argv[], std::string& symptom,
                                   std::string& description) {
  for (int i = 1; i < argc; ++i) {
    if (argv[i] == nullptr) continue;
    const std::string arg = argv[i];
    if (arg.rfind(kReportIssueFlag, 0) != 0) {
      continue;
    }
    const std::string value = arg.substr(std::strlen(kReportIssueFlag));
    const size_t colon = value.find(':');
    if (colon == std::string::npos) {
      symptom = value;
      description = "User-reported issue (no description provided)";
    } else {
      symptom = value.substr(0, colon);
      description = value.substr(colon + 1);
    }
    return !symptom.empty();
  }
  return false;
}

}  // namespace insights_desktop
