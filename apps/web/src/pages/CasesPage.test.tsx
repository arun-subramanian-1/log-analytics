import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import CasesPage from "./CasesPage";
import { createTestQueryClient, renderWithProviders, seedAuth } from "../test-utils";

const mockListCases = vi.fn();
const mockCreateCase = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    listCases: (...args: unknown[]) => mockListCases(...args),
    createCase: (...args: unknown[]) => mockCreateCase(...args),
  },
}));

describe("CasesPage", () => {
  it("lists cases and creates a new case", async () => {
    mockListCases.mockResolvedValue([
      {
        id: "c1",
        tenant_id: "t1",
        title: "Existing",
        status: "open",
        app_version: "1.4.2",
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-02T00:00:00Z",
      },
    ]);
    mockCreateCase.mockResolvedValue({
      id: "c2",
      tenant_id: "t1",
      title: "New ticket",
      status: "open",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-02T00:00:00Z",
    });

    seedAuth();
    const queryClient = createTestQueryClient();
    renderWithProviders(<CasesPage />, { queryClient });

    expect(await screen.findByText("Existing")).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText(/describe the issue/i), {
      target: { value: "New ticket" },
    });
    fireEvent.click(screen.getByRole("button", { name: /create case/i }));

    await waitFor(() => expect(mockCreateCase).toHaveBeenCalledWith("New ticket"));
    await waitFor(() => expect(mockListCases.mock.calls.length).toBeGreaterThan(1));
  });

  it("shows loading state", () => {
    mockListCases.mockReturnValue(new Promise(() => {}));
    seedAuth();
    renderWithProviders(<CasesPage />);
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });
});
