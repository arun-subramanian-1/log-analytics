#include "log_collector/internal/app/device_registry.hpp"

#include <curl/curl.h>
#include <unistd.h>

#include <cstdlib>
#include <fstream>
#include <sstream>

#include "log_collector/internal/app/app_config.hpp"
#include "log_collector/internal/app/json_flat.hpp"

#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

namespace log_collector {
namespace app {

namespace {

size_t write_callback(char* ptr, size_t size, size_t nmemb, void* userdata) {
  auto* out = static_cast<std::string*>(userdata);
  out->append(ptr, size * nmemb);
  return size * nmemb;
}

std::string env_or(const char* name, const char* default_value) {
  const char* v = std::getenv(name);
  return v ? std::string(v) : std::string(default_value);
}

std::string system_hostname() {
  char buf[256];
  if (gethostname(buf, sizeof(buf)) == 0) {
    buf[sizeof(buf) - 1] = '\0';
    return std::string(buf);
  }
  return "unknown-host";
}

std::string agent_version(const InstallProfile& profile) {
  if (!profile.agent_version.empty()) {
    return profile.agent_version;
  }
  return env_or("PORTAL_AGENT_VERSION", "0.2.0");
}

std::string escape_json(const std::string& s) {
  std::string out;
  out.reserve(s.size() + 8);
  for (char c : s) {
    if (c == '"')
      out += "\\\"";
    else if (c == '\\')
      out += "\\\\";
    else if (c == '\n')
      out += "\\n";
    else
      out += c;
  }
  return out;
}

}  // namespace

std::string device_cache_path() {
  if (!AppConfigLoader::current().device_cache_path.empty()) {
    return AppConfigLoader::current().device_cache_path;
  }
#if defined(__APPLE__)
  if (const char* home = std::getenv("HOME")) {
    return std::string(home) + "/Library/Application Support/PortalCollector/device_id.json";
  }
#elif defined(_WIN32)
  if (const char* appdata = std::getenv("APPDATA")) {
    return std::string(appdata) + "\\PortalCollector\\device_id.json";
  }
#else
  if (const char* home = std::getenv("HOME")) {
    return std::string(home) + "/.portal-collector/device_id.json";
  }
#endif
  return "/tmp/portal-collector-device_id.json";
}

std::string load_cached_device_id() {
  std::ifstream in(device_cache_path());
  if (!in) return "";
  std::ostringstream ss;
  ss << in.rdbuf();
  return extract_json_string(ss.str(), "device_id");
}

void save_cached_device_id(const std::string& device_id) {
  const std::string path = device_cache_path();
  const size_t slash = path.find_last_of("/\\");
  if (slash != std::string::npos) {
    const std::string dir = path.substr(0, slash);
    std::string cmd = "mkdir -p \"" + dir + "\"";
    (void)system(cmd.c_str());
  }
  std::ofstream out(path);
  out << "{\"device_id\":\"" << device_id << "\"}\n";
}

DeviceRegisterResult ensure_device_registered(const std::string& ingestion_url,
                                              const std::string& tenant_id,
                                              const InstallProfile& profile) {
  DeviceRegisterResult result;
  // Upsert fleet row by installer device_id (profile); hostname is metadata only.
  const std::string hostname = system_hostname();
  const std::string os = profile.os.empty() ? "unknown" : profile.os;
  std::ostringstream body;
  body << "{"
       << "\"tenant_id\":\"" << escape_json(tenant_id) << "\",";
  if (!profile.device_id.empty()) {
    body << "\"device_id\":\"" << escape_json(profile.device_id) << "\",";
  }
  body << "\"hostname\":\"" << escape_json(hostname) << "\","
       << "\"os\":\"" << escape_json(os) << "\","
       << "\"os_version\":\"" << escape_json(profile.os_version) << "\","
       << "\"agent_version\":\"" << escape_json(agent_version(profile)) << "\","
       << "\"app_version\":\"" << escape_json(profile.full_version()) << "\""
       << "}";
  const std::string payload = body.str();

  CURL* curl = curl_easy_init();
  if (!curl) {
    result.error_message = "curl init failed";
    return result;
  }

  const std::string url = ingestion_url + "/api/v1/agent/register";
  struct curl_slist* headers = nullptr;
  headers = curl_slist_append(headers, "Content-Type: application/json");

  std::string response;
  curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
  curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
  curl_easy_setopt(curl, CURLOPT_POSTFIELDS, payload.c_str());
  curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, static_cast<long>(payload.size()));
  curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
  curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response);
  curl_easy_setopt(curl, CURLOPT_TIMEOUT, 15L);

  const CURLcode code = curl_easy_perform(curl);
  long http_code = 0;
  curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &http_code);
  curl_slist_free_all(headers);
  curl_easy_cleanup(curl);

  if (code != CURLE_OK || http_code < 200 || http_code >= 300) {
    result.error_message = "register failed http=" + std::to_string(http_code) + " " + response;
    return result;
  }

  result.device_id = extract_json_string(response, "device_id");
  if (result.device_id.empty()) {
    result.error_message = "register response missing device_id";
    return result;
  }

  save_cached_device_id(result.device_id);
  result.success = true;
  return result;
}

}  // namespace app
}  // namespace log_collector
