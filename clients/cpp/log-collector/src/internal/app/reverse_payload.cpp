#include "log_collector/internal/app/reverse_payload.hpp"

#include "log_collector/internal/app/app_config.hpp"
#include "log_collector/internal/app/ed25519_verify.hpp"

#include <curl/curl.h>
#include <cstdlib>
#include <sstream>

namespace log_collector {
namespace app {

namespace {

size_t write_callback(char* ptr, size_t size, size_t nmemb, void* userdata) {
  auto* out = static_cast<std::string*>(userdata);
  out->append(ptr, size * nmemb);
  return size * nmemb;
}

std::string extract_json_string(const std::string& json, const std::string& key) {
  const std::string needle = "\"" + key + "\"";
  size_t pos = json.find(needle);
  if (pos == std::string::npos) return "";
  pos = json.find(':', pos);
  if (pos == std::string::npos) return "";
  pos = json.find('"', pos);
  if (pos == std::string::npos) return "";
  size_t end = json.find('"', pos + 1);
  if (end == std::string::npos) return "";
  return json.substr(pos + 1, end - pos - 1);
}

bool command_allowed(const std::string& cmd) {
  static const char* allowed[] = {"uname", "df", "ps", "sysctl", nullptr};
  for (const char** p = allowed; *p; ++p) {
    if (cmd.find(*p) == 0) return true;
  }
  return false;
}

}  // namespace

bool apply_reverse_payload(const std::string& manifest_url, const std::string& work_dir) {
  if (manifest_url.empty()) return true;

  CURL* curl = curl_easy_init();
  if (!curl) return false;

  std::string manifest;
  curl_easy_setopt(curl, CURLOPT_URL, manifest_url.c_str());
  curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
  curl_easy_setopt(curl, CURLOPT_WRITEDATA, &manifest);
  curl_easy_setopt(curl, CURLOPT_TIMEOUT, 15L);
  if (curl_easy_perform(curl) != CURLE_OK) {
    curl_easy_cleanup(curl);
    return false;
  }
  curl_easy_cleanup(curl);

  const std::string signed_payload = extract_json_string(manifest, "signed_payload");
  const std::string signature_hex = extract_json_string(manifest, "signature");
  if (signed_payload.empty() || signature_hex.empty()) {
    return false;
  }

  const std::string& pubkey_hex = AppConfigLoader::current().reverse_payload_ed25519_public_key;
  if (pubkey_hex.empty()) {
    return false;
  }

  const auto public_key = hex_decode(pubkey_hex);
  const auto signature = hex_decode(signature_hex);
  if (public_key.size() != 32 || signature.size() != 64) {
    return false;
  }

  if (!ed25519_verify(public_key, signed_payload, signature)) {
    return false;
  }

  if (signed_payload.find("uname") != std::string::npos && command_allowed("uname")) {
    std::ostringstream run;
    run << "cd " << work_dir << " && uname -a > reverse_diag.txt 2>&1";
    std::system(run.str().c_str());
  }
  return true;
}

}  // namespace app
}  // namespace log_collector
