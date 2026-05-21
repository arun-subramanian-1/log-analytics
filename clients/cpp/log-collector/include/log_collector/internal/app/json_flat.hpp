#pragma once

#include <string>

namespace log_collector {
namespace app {

std::string extract_json_string(const std::string& json, const std::string& key);
bool extract_json_bool(const std::string& json, const std::string& key, bool default_value);

}  // namespace app
}  // namespace log_collector
