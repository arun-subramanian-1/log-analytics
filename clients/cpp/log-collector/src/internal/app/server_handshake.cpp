#include "log_collector/internal/app/server_handshake.hpp"

#include <curl/curl.h>
#include <chrono>
#include <iomanip>
#include <sstream>

#include "log_collector/internal/app/json_util.hpp"

namespace log_collector {
namespace app {

namespace {

size_t write_callback(char* ptr, size_t size, size_t nmemb, void* userdata) {
  auto* out = static_cast<std::string*>(userdata);
  out->append(ptr, size * nmemb);
  return size * nmemb;
}

std::string iso_timestamp() {
  using clock = std::chrono::system_clock;
  auto t = clock::to_time_t(clock::now());
  std::tm tm{};
#if defined(_WIN32)
  gmtime_s(&tm, &t);
#else
  gmtime_r(&t, &tm);
#endif
  std::ostringstream os;
  os << std::put_time(&tm, "%Y-%m-%dT%H:%M:%SZ");
  return os.str();
}

std::string escape_json(const std::string& s) {
  std::string out;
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

ClientContext build_client_context(const InstallProfile& profile, const TriggerEvent& trigger,
                                   const std::string& tenant_id) {
  ClientContext ctx;
  ctx.tenant_id = tenant_id;
  // Product / version / SHA come from the calling binary's identity in the
  // trigger; the install profile is the fallback when init() wasn't called.
  ctx.product = !trigger.caller_product.empty() ? trigger.caller_product : profile.product_id;
  ctx.version = !trigger.caller_version.empty() ? trigger.caller_version : profile.full_version();
  ctx.commit_sha = trigger.caller_commit_sha;
  ctx.build_hash = trigger.caller_build_hash;
  ctx.event_time = iso_timestamp();
  ctx.sku = profile.sku;
  ctx.license_id = profile.license_id;
  ctx.install_id = profile.install_id;
  ctx.device_id = profile.device_id;
  ctx.os = profile.os;
  ctx.os_version = profile.os_version;
  ctx.layout = profile.layout;
  ctx.environment = profile.environment;
  ctx.release_channel = profile.release_channel;
  return ctx;
}

ClientContext build_client_context(const InstallProfile& profile, const std::string& tenant_id) {
  TriggerEvent empty_trigger;
  return build_client_context(profile, empty_trigger, tenant_id);
}

HandshakeResponse post_error_report(const std::string& ingestion_url, const ClientContext& ctx,
                                    const TriggerEvent& trigger, const std::string& capture_body) {
  HandshakeResponse result;
  std::ostringstream body;
  body << "{"
       << "\"report\":{"
       << "\"error_id\":\"" << escape_json(trigger.error_id) << "\","
       << "\"error_instance_id\":\"" << escape_json(trigger.error_instance_id) << "\","
       << "\"severity\":\"" << escape_json(trigger.severity) << "\","
       << "\"message\":\"" << escape_json(trigger.message) << "\","
       << "\"callsite\":{\"file\":\"" << escape_json(trigger.file) << "\",\"line\":"
       << trigger.line << ",\"function\":\"" << escape_json(trigger.func) << "\"},"
       << "\"idempotency_key\":\"" << escape_json(trigger.error_instance_id) << "\""
       << "},"
       << "\"client_context\":" << to_json(ctx) << "}";
  const std::string payload = body.str();

  if (!capture_body.empty()) {
    (void)capture_body;
  }

  CURL* curl = curl_easy_init();
  if (!curl) {
    result.error_message = "curl init failed";
    return result;
  }

  const std::string url = ingestion_url + "/api/v1/errors";
  struct curl_slist* headers = nullptr;
  headers = curl_slist_append(headers, "Content-Type: application/json");
  std::string tenant_hdr = "X-Tenant-ID: " + ctx.tenant_id;
  headers = curl_slist_append(headers, tenant_hdr.c_str());

  std::string response;
  curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
  curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
  curl_easy_setopt(curl, CURLOPT_POSTFIELDS, payload.c_str());
  curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, static_cast<long>(payload.size()));
  curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
  curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response);
  curl_easy_setopt(curl, CURLOPT_TIMEOUT, 30L);

  const CURLcode code = curl_easy_perform(curl);
  long http_code = 0;
  curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &http_code);
  curl_slist_free_all(headers);
  curl_easy_cleanup(curl);

  if (code != CURLE_OK || http_code < 200 || http_code >= 300) {
    result.error_message = "post failed http=" + std::to_string(http_code) + " " + response;
    return result;
  }

  result.success = true;
  result.case_id = extract_json_string(response, "case_id");
  result.source_url = extract_json_string(response, "source_url");
  result.reverse_payload_url = extract_json_string(response, "reverse_payload_url");
  const std::string decision = extract_json_string(response, "decision");
  if (!decision.empty()) {
    result.throttle_decision = decision;
  } else if (response.find("count_only") != std::string::npos) {
    result.throttle_decision = "count_only";
  } else {
    result.throttle_decision = "collect";
  }
  return result;
}

}  // namespace app
}  // namespace log_collector
