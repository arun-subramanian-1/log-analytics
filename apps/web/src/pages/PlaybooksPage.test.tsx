import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import PlaybooksPage from "./PlaybooksPage";
import PlaybookDetailPage from "./PlaybookDetailPage";
import { createTestQueryClient, renderWithProviders, seedAuth } from "../test-utils";

const mockListPlaybooks = vi.hoisted(() => vi.fn());

vi.mock("../api/client", () => ({
  api: {
    listPlaybooks: (...args: unknown[]) => mockListPlaybooks(...args),
  },
}));

const samplePlaybooks = [
  {
    playbook_id: "pb-auth",
    title: "Auth timeout",
    root_cause: "Token validation timed out",
    steps: [{ order: 1, title: "Refresh token", description: "Re-authenticate user" }],
  },
];

function renderPlaybooksRoutes(initialRoute = "/playbooks") {
  seedAuth(["support"]);
  return renderWithProviders(
    <Routes>
      <Route path="/playbooks" element={<PlaybooksPage />} />
      <Route path="/playbooks/:playbookId" element={<PlaybookDetailPage />} />
    </Routes>,
    { route: initialRoute, queryClient: createTestQueryClient() }
  );
}

describe("PlaybooksPage", () => {
  beforeEach(() => {
    mockListPlaybooks.mockResolvedValue(samplePlaybooks);
  });

  it("shows read-only badge and playbook tiles without step details", async () => {
    renderPlaybooksRoutes();
    expect(await screen.findByText(/read-only/i)).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /auth timeout/i })).toBeInTheDocument();
    expect(screen.getByText(/view playbook/i)).toBeInTheDocument();
    expect(screen.queryByText(/refresh token/i)).not.toBeInTheDocument();
  });

  it("navigates to detail view when a tile is clicked", async () => {
    renderPlaybooksRoutes();
    const tile = await screen.findByRole("link", { name: /auth timeout/i });
    fireEvent.click(tile);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /auth timeout/i, level: 1 })).toBeInTheDocument();
    });
    expect(screen.getByText(/refresh token/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /all playbooks/i })).toBeInTheDocument();
  });

  it("hides read-only badge for kb_admin", async () => {
    seedAuth(["kb_admin"]);
    renderWithProviders(<PlaybooksPage />, { queryClient: createTestQueryClient() });
    expect(await screen.findByRole("link", { name: /auth timeout/i })).toBeInTheDocument();
    expect(screen.queryByText(/read-only/i)).not.toBeInTheDocument();
  });
});

describe("PlaybookDetailPage", () => {
  beforeEach(() => {
    mockListPlaybooks.mockResolvedValue(samplePlaybooks);
  });

  it("shows not found for unknown playbook id", async () => {
    renderPlaybooksRoutes("/playbooks/unknown-id");
    expect(await screen.findByText(/playbook not found/i)).toBeInTheDocument();
  });
});
