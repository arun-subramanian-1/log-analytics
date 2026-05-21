#include "log_collector/internal/client_context.hpp"

#include <sstream>

namespace log_collector {

static std::string escape_json(const std::string& s) {
  std::string out;
  out.reserve(s.size() + 8);
  for (char c : s) {
    if (c == '"')
      out += "\\\"";
    else if (c == '\\')
      out += "\\\\";
    else
      out += c;
  }
  return out;
}

std::string to_json(const ClientContext& ctx) {
  std::ostringstream os;
  os << "{"
     << "\"tenant_id\":\"" << escape_json(ctx.tenant_id) << "\","
     << "\"product\":\"" << escape_json(ctx.product) << "\","
     << "\"version\":\"" << escape_json(ctx.version) << "\","
     << "\"event_time\":\"" << escape_json(ctx.event_time) << "\","
     << "\"sku\":\"" << escape_json(ctx.sku) << "\","
     << "\"license_id\":\"" << escape_json(ctx.license_id) << "\","
     << "\"install_id\":\"" << escape_json(ctx.install_id) << "\","
     << "\"device_id\":\"" << escape_json(ctx.device_id) << "\","
     << "\"os\":\"" << escape_json(ctx.os) << "\","
     << "\"os_version\":\"" << escape_json(ctx.os_version) << "\","
     << "\"environment\":\"" << escape_json(ctx.environment) << "\","
     << "\"release_channel\":\"" << escape_json(ctx.release_channel) << "\","
     << "\"layout\":\"" << escape_json(ctx.layout) << "\","
     << "\"commit_sha\":\"" << escape_json(ctx.commit_sha) << "\","
     << "\"build_hash\":\"" << escape_json(ctx.build_hash) << "\""
     << "}";
  return os.str();
}

}  // namespace log_collector
