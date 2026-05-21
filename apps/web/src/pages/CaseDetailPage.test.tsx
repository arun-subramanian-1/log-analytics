import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import CaseDetailPage from "./CaseDetailPage";
import { createTestQueryClient, renderWithProviders, seedAuth } from "../test-utils";

const mockGetCase = vi.fn();
const mockDiagnose = vi.fn();
const mockSubscribe = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    getCase: (...args: unknown[]) => mockGetCase(...args),
    diagnose: (...args: unknown[]) => mockDiagnose(...args),
    subscribeCaseEvents: (...args: unknown[]) => mockSubscribe(...args),
  },
  caseCore: (d: { case?: { title: string; status: string; id: string }; title?: string; status?: string; id?: string }) =>
    d.case ?? { title: d.title!, status: d.status!, id: d.id!, tenant_id: "t1", created_at: "", updated_at: "" },
}));

function renderCaseDetail(id = "case-1") {
  seedAuth();
  return renderWithProviders(
    <Routes>
      <Route path="/cases/:id" element={<CaseDetailPage />} />
    </Routes>,
    { route: `/cases/${id}`, queryClient: createTestQueryClient() },
  );
}

const baseDetail = {
  case: {
    id: "case-1",
    tenant_id: "t1",
    title: "Auth timeout",
    status: "analyzing",
    created_at: "2024-01-01T00:00:00Z",
    updated_at: "2024-01-02T00:00:00Z",
  },
  error_id: "AUTH_TIMEOUT.V1",
  product: "log-insights",
  jira: { jira_key: "EAR-1", jira_url: "https://jira.example/browse/EAR-1" },
  log_batches: [
    {
      batch_id: "b1",
      s3_uri: "s3://bucket/key",
      checksum: "abc",
      log_types: ["raw_text"],
      parsed_status: "parsed",
      log_excerpt: "2024-01-02 ERROR AUTH_TIMEOUT token validation failed",
    },
  ],
  resolutions: [
    {
      resolution_id: "r1",
      playbook_id: "pb-auth-timeout",
      confidence: 0.92,
      tier: "rule",
      applied_at: "2024-01-02T01:00:00Z",
    },
  ],
  timeline: [
    {
      event_id: "e1",
      timestamp: "2024-01-02T00:30:00Z",
      level: "ERROR",
      message: "Token validation timed out",
      error_code: "AUTH_TIMEOUT",
      module: "AuthService",
    },
  ],
  correlation_summary: [
    {
      error_code: "AUTH_TIMEOUT",
      module: "AuthService",
      event_count: 1,
      sample_message: "Token validation timed out",
    },
  ],
  collection_requests: [],
};

describe("CaseDetailPage", () => {
  beforeEach(() => {
    mockSubscribe.mockReturnValue(() => {});
    mockDiagnose.mockResolvedValue({
      case_id: "case-1",
      hypotheses: [],
      manifest: { customer_message: "Please collect logs", items: [] },
    });
  });

  it("renders ingest metadata, jira, resolution, and log events", async () => {
    mockGetCase.mockResolvedValue(baseDetail);
    renderCaseDetail();
    expect(await screen.findByRole("heading", { name: /auth timeout/i })).toBeInTheDocument();
    expect(screen.getByText("AUTH_TIMEOUT.V1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "EAR-1" })).toHaveAttribute(
      "href",
      "https://jira.example/browse/EAR-1"
    );
    expect(screen.getByText(/pb-auth-timeout/i)).toBeInTheDocument();
    expect(screen.getByText(/log viewer — uploaded files/i)).toBeInTheDocument();
    expect(screen.getByText(/AUTH_TIMEOUT token validation failed/i)).toBeInTheDocument();
    expect(screen.getByText(/log viewer — parsed events/i)).toBeInTheDocument();
  });

  it("runs diagnostic", async () => {
    mockGetCase.mockResolvedValue(baseDetail);
    renderCaseDetail();
    await screen.findByRole("button", { name: /run diagnostic/i });
    fireEvent.click(screen.getByRole("button", { name: /run diagnostic/i }));
    await waitFor(() => expect(mockDiagnose).toHaveBeenCalled());
  });

  it("shows live events from SSE callback", async () => {
    mockGetCase.mockResolvedValue({ ...baseDetail, case: { ...baseDetail.case, status: "open" } });
    mockSubscribe.mockImplementation((_id: string, onEvent: (e: unknown) => void) => {
      onEvent({ type: "resolution.matched", title: "Playbook found" });
      return () => {};
    });
    renderCaseDetail();
    expect(await screen.findByText(/resolution.matched/i)).toBeInTheDocument();
  });
});
