import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import App from "./App";
import { clearAuth, renderWithProviders, seedAuth } from "./test-utils";

vi.mock("./api/client", () => ({
  api: {
    getOidcConfig: vi.fn().mockResolvedValue({ enabled: false }),
    listCases: vi.fn().mockResolvedValue([]),
    listDevices: vi.fn().mockResolvedValue([]),
    listPlaybooks: vi.fn().mockResolvedValue([]),
  },
}));

describe("App", () => {
  it("redirects unauthenticated users to login", async () => {
    clearAuth();
    renderWithProviders(<App />, { route: "/" });
    expect(await screen.findByRole("heading", { name: /log analytics portal/i })).toBeInTheDocument();
  });

  it("renders dashboard when authenticated", async () => {
    seedAuth();
    renderWithProviders(<App />, { route: "/" });
    expect(await screen.findByRole("heading", { name: /dashboard/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /cases/i })).toBeInTheDocument();
  });
});
