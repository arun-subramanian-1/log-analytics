#include "log_collector/internal/app/json_flat.hpp"

namespace log_collector {
namespace app {

std::string extract_json_string(const std::string& json, const std::string& key) {
  // Require `"key":` so `"source_url"` does not match inside `"reverse_payload_url"`.
  const std::string needle = "\"" + key + "\":";
  size_t pos = json.find(needle);
  if (pos == std::string::npos) {
    return "";
  }
  pos = json.find(':', pos);
  if (pos == std::string::npos) {
    return "";
  }
  pos = json.find('"', pos);
  if (pos == std::string::npos) {
    return "";
  }
  const size_t end = json.find('"', pos + 1);
  if (end == std::string::npos) {
    return "";
  }
  return json.substr(pos + 1, end - pos - 1);
}

bool extract_json_bool(const std::string& json, const std::string& key, bool default_value) {
  const std::string needle = "\"" + key + "\"";
  size_t pos = json.find(needle);
  if (pos == std::string::npos) {
    return default_value;
  }
  pos = json.find(':', pos);
  if (pos == std::string::npos) {
    return default_value;
  }
  if (json.find("true", pos) != std::string::npos && json.find("true", pos) < pos + 12) {
    return true;
  }
  if (json.find("false", pos) != std::string::npos && json.find("false", pos) < pos + 12) {
    return false;
  }
  return default_value;
}

}  // namespace app
}  // namespace log_collector
