import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import DashboardPage from "./DashboardPage";
import { renderWithProviders, seedAuth } from "../test-utils";

vi.mock("../api/client", () => ({
  api: {
    listCases: vi.fn().mockResolvedValue([
      {
        id: "c1",
        tenant_id: "t1",
        title: "VPN issue",
        status: "open",
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-02T00:00:00Z",
      },
      {
        id: "c2",
        tenant_id: "t1",
        title: "Resolved",
        status: "resolved",
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-03T00:00:00Z",
      },
      {
        id: "c3",
        tenant_id: "t1",
        title: "Collect logs",
        status: "needs_collection",
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-04T00:00:00Z",
      },
    ]),
    listDevices: vi.fn().mockResolvedValue([
      { id: "d1", hostname: "laptop-1", os: "macos", agent_version: "1.0.0" },
    ]),
  },
}));

describe("DashboardPage", () => {
  it("shows case metrics and recent cases", async () => {
    seedAuth();
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByRole("heading", { name: /dashboard/i })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("3")).toBeInTheDocument());
    expect(screen.getByText("VPN issue")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /vpn issue/i })).toHaveAttribute("href", "/cases/c1");
    expect(screen.getByText(/fleet \(1 devices\)/i)).toBeInTheDocument();
    expect(screen.getByText("laptop-1")).toBeInTheDocument();
  });
});
