import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 10,
  duration: "30s",
};

const BASE = __ENV.INGESTION_URL || "http://localhost:8001";
const TENANT = __ENV.TENANT_ID || "default-tenant";
const CASE_ID = __ENV.CASE_ID || "load-test-case";

export default function () {
  const logContent = `2024-01-15T10:00:01Z ERROR module=AuthService error_code=AUTH_TIMEOUT Connection timed out\n`;
  const formData = {
    case_id: CASE_ID,
    log_type: "raw_text",
    file: http.file(logContent, "sample.log", "text/plain"),
  };
  const res = http.post(`${BASE}/api/v1/batches/upload`, formData, {
    headers: { "X-Tenant-ID": TENANT },
  });
  check(res, { "status is 200": (r) => r.status === 200 });
  sleep(1);
}
