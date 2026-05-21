import { describe, expect, it, vi, beforeEach } from "vitest";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import PlaybookDetailPage from "./PlaybookDetailPage";
import { createTestQueryClient, renderWithProviders, seedAuth } from "../test-utils";

const mockListPlaybooks = vi.hoisted(() => vi.fn());

vi.mock("../api/client", () => ({
  api: {
    listPlaybooks: (...args: unknown[]) => mockListPlaybooks(...args),
  },
}));

describe("PlaybookDetailPage", () => {
  beforeEach(() => {
    seedAuth();
    mockListPlaybooks.mockResolvedValue([
      {
        playbook_id: "pb-auth",
        title: "Auth timeout",
        root_cause: "Token validation timed out",
        steps: [
          { order: 1, title: "Refresh token", description: "Re-authenticate user" },
          { order: 2, title: "Check logs", description: "Review auth service logs" },
        ],
      },
    ]);
  });

  it("renders playbook steps and metadata", async () => {
    renderWithProviders(
      <Routes>
        <Route path="/playbooks/:playbookId" element={<PlaybookDetailPage />} />
      </Routes>,
      { route: "/playbooks/pb-auth", queryClient: createTestQueryClient() }
    );
    expect(await screen.findByRole("heading", { name: /auth timeout/i, level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/token validation timed out/i)).toBeInTheDocument();
    expect(screen.getByText(/refresh token/i)).toBeInTheDocument();
    expect(screen.getByText(/check logs/i)).toBeInTheDocument();
    expect(screen.getByText("pb-auth")).toBeInTheDocument();
    expect(screen.getByText(/2 steps/i)).toBeInTheDocument();
  });
});
