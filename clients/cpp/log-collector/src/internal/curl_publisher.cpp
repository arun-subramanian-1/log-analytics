#include "log_collector/internal/publisher.hpp"

#include <curl/curl.h>

#include <cstdio>
#include <fstream>
#include <sstream>
#include <unistd.h>

namespace log_collector {

namespace {

size_t write_callback(char* ptr, size_t size, size_t nmemb, void* userdata) {
  auto* out = static_cast<std::string*>(userdata);
  out->append(ptr, size * nmemb);
  return size * nmemb;
}

std::string temp_log_file(const std::string& body) {
  char path[] = "/tmp/portal_log_XXXXXX";
  int fd = mkstemp(path);
  if (fd < 0) return "";
  std::string p(path);
  std::ofstream f(p, std::ios::binary);
  f << body;
  f.close();
  close(fd);
  return p;
}

}  // namespace

CurlPublisher::CurlPublisher(std::string base_url) : base_url_(std::move(base_url)) {}

UploadResult CurlPublisher::upload_log_batch(const ClientContext& ctx,
                                           const std::string& case_id,
                                           const std::string& log_body,
                                           const std::string& log_type,
                                           const std::string& error_id) {
  UploadResult result;
  std::string tmp = temp_log_file(log_body);
  if (tmp.empty()) {
    result.error_message = "failed to create temp log file";
    return result;
  }

  CURL* curl = curl_easy_init();
  if (!curl) {
    result.error_message = "curl init failed";
    std::remove(tmp.c_str());
    return result;
  }

  std::string url = base_url_ + "/api/v1/batches/upload";
  curl_mime* mime = curl_mime_init(curl);
  curl_mimepart* part = curl_mime_addpart(mime);
  curl_mime_name(part, "file");
  curl_mime_filedata(part, tmp.c_str());
  curl_mime_filename(part, "app.log");
  curl_mime_type(part, "text/plain");

  part = curl_mime_addpart(mime);
  curl_mime_name(part, "case_id");
  curl_mime_data(part, case_id.c_str(), CURL_ZERO_TERMINATED);

  part = curl_mime_addpart(mime);
  curl_mime_name(part, "log_type");
  curl_mime_data(part, log_type.c_str(), CURL_ZERO_TERMINATED);

  if (!error_id.empty()) {
    part = curl_mime_addpart(mime);
    curl_mime_name(part, "error_id");
    curl_mime_data(part, error_id.c_str(), CURL_ZERO_TERMINATED);
  }

  part = curl_mime_addpart(mime);
  curl_mime_name(part, "app_version");
  curl_mime_data(part, ctx.version.c_str(), CURL_ZERO_TERMINATED);

  struct curl_slist* headers = nullptr;
  std::string tenant_hdr = "X-Tenant-ID: " + ctx.tenant_id;
  headers = curl_slist_append(headers, tenant_hdr.c_str());
  if (!ctx.device_id.empty()) {
    std::string dev_hdr = "X-Device-ID: " + ctx.device_id;
    headers = curl_slist_append(headers, dev_hdr.c_str());
  }
  std::string ctx_hdr = "X-Client-Context: " + to_json(ctx);
  headers = curl_slist_append(headers, ctx_hdr.c_str());

  std::string response;
  curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
  curl_easy_setopt(curl, CURLOPT_MIMEPOST, mime);
  curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
  curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
  curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response);
  curl_easy_setopt(curl, CURLOPT_TIMEOUT, 30L);

  CURLcode code = curl_easy_perform(curl);
  long http_code = 0;
  curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &http_code);

  curl_slist_free_all(headers);
  curl_mime_free(mime);
  curl_easy_cleanup(curl);
  std::remove(tmp.c_str());

  if (code != CURLE_OK || http_code < 200 || http_code >= 300) {
    result.error_message = "upload failed http=" + std::to_string(http_code) + " " + response;
    return result;
  }
  result.success = true;
  result.batch_id = "uploaded";
  return result;
}

bool CurlPublisher::publish_error_report(const ClientContext& ctx, const std::string& case_id,
                                          const ErrorReport& report) {
  // Lane B Adapter: prefer dedicated errors API; fall back to log batch for older gateways
  (void)ctx;
  (void)case_id;
  (void)report;
  std::ostringstream body;
  body << "ERROR error_id=" << report.error_id << " module=client severity=" << report.severity
       << " " << report.message;
  auto r = upload_log_batch(ctx, case_id, body.str(), "raw_text", report.error_id);
  return r.success;
}

}  // namespace log_collector
