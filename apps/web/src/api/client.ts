const API_BASE = "/api/v1";

function authHeaders(): HeadersInit {
  const token = localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...authHeaders(),
      ...(options.headers || {}),
    },
  });
  if (res.status === 401) {
    localStorage.removeItem("token");
    localStorage.removeItem("tenantId");
    localStorage.removeItem("roles");
    if (!window.location.pathname.startsWith("/login")) {
      window.location.assign("/login");
    }
    throw new Error("Session expired or invalid — sign in again.");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json();
}

export interface CaseFilters {
  status?: string;
  product?: string;
  error_id?: string;
}

export const api = {
  login: (username: string, password: string, tenant_id: string) =>
    request<{ access_token: string; tenant_id: string; roles: string[] }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password, tenant_id }),
    }),

  getOidcConfig: () => request<{ issuer?: string; client_id?: string; enabled: boolean }>("/auth/oidc-config"),

  listCases: (filters: CaseFilters = {}) => {
    const params = new URLSearchParams();
    if (filters.status) params.set("status", filters.status);
    if (filters.product) params.set("product", filters.product);
    if (filters.error_id) params.set("error_id", filters.error_id);
    const qs = params.toString();
    return request<Case[]>(`/cases${qs ? `?${qs}` : ""}`);
  },

  getCase: (id: string) => request<CaseDetail>(`/cases/${id}`),

  createCase: (title: string, app_version?: string) =>
    request<Case>("/cases", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, app_version }),
    }),

  uploadLogs: async (caseId: string, file: File, logType = "raw_text") => {
    const form = new FormData();
    form.append("file", file);
    form.append("log_type", logType);
    const res = await fetch(`${API_BASE}/cases/${caseId}/upload`, {
      method: "POST",
      headers: authHeaders(),
      body: form,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<{ batch_id: string; s3_uri: string; checksum: string; case_id?: string }>;
  },

  listDevices: () => request<Device[]>("/devices"),

  listDeviceEvents: (limit = 100) =>
    request<DeviceEvent[]>(`/device-events?limit=${limit}`),

  listPlaybooks: () => request<Playbook[]>("/playbooks"),

  diagnose: (caseId: string, error_code?: string, module?: string) => {
    const params = new URLSearchParams();
    if (error_code) params.set("error_code", error_code);
    if (module) params.set("module", module);
    return request<DiagnosticResult>(`/diagnose/${caseId}?${params}`, { method: "POST" });
  },

  subscribeCaseEvents: (caseId: string, onEvent: (data: unknown) => void) => {
    const token = localStorage.getItem("token");
    const es = new EventSource(`${API_BASE}/cases/${caseId}/events?token=${token}`);
    es.onmessage = (e) => {
      try {
        onEvent(JSON.parse(e.data));
      } catch {
        onEvent(e.data);
      }
    };
    return () => es.close();
  },
};

export interface Case {
  id: string;
  tenant_id: string;
  title: string;
  status: string;
  device_id?: string;
  app_version?: string;
  created_at: string;
  updated_at: string;
}

export interface JiraLink {
  jira_key: string;
  jira_url: string;
}

export interface LogBatchRow {
  batch_id: string;
  s3_uri: string;
  checksum: string;
  log_types: string[];
  parsed_status?: string;
  created_at?: string;
  log_excerpt?: string;
}

export interface ResolutionRow {
  resolution_id: string;
  playbook_id: string;
  confidence: number;
  tier: string;
  signature_hash?: string;
  applied_at?: string;
}

export interface TimelineEvent {
  event_id: string;
  timestamp: string;
  level: string;
  message: string;
  error_code?: string;
  module?: string;
  component?: string;
}

export interface CorrelationSummaryRow {
  error_code?: string;
  module?: string;
  event_count: number;
  sample_message: string;
}

/** BFF merges case-management /detail + OpenSearch timeline */
export interface CaseDetail {
  case?: Case;
  id?: string;
  title?: string;
  status?: string;
  tenant_id?: string;
  device_id?: string;
  app_version?: string;
  created_at?: string;
  updated_at?: string;
  error_id?: string;
  product?: string;
  jira?: JiraLink | null;
  log_batches?: LogBatchRow[];
  resolutions?: ResolutionRow[];
  timeline?: TimelineEvent[];
  correlation_summary?: CorrelationSummaryRow[];
  collection_requests: Array<{
    id: string;
    status: string;
    manifest: unknown;
  }>;
}

export function caseCore(d: CaseDetail): Case {
  if (d.case) return d.case;
  return {
    id: d.id!,
    tenant_id: d.tenant_id!,
    title: d.title!,
    status: d.status!,
    device_id: d.device_id,
    app_version: d.app_version,
    created_at: d.created_at!,
    updated_at: d.updated_at!,
  };
}

export interface Device {
  id: string;
  hostname: string;
  os: string;
  agent_version: string;
  last_seen_at?: string;
}

export interface DeviceEvent {
  id: string;
  device_id?: string;
  hostname?: string;
  product?: string;
  error_id?: string;
  case_id?: string;
  event_type: string;
  app_version?: string;
  created_at: string;
}

export interface Playbook {
  playbook_id: string;
  title: string;
  root_cause: string;
  steps: Array<{ order: number; title: string; description: string }>;
}

export interface DiagnosticResult {
  case_id: string;
  hypotheses: Array<{ id: string; summary: string; confidence: number }>;
  manifest: {
    customer_message: string;
    items: Array<{ type: string; reason: string }>;
  };
}
