import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import UploadPage from "./UploadPage";
import { renderWithProviders, seedAuth } from "../test-utils";

const mockListCases = vi.fn();
const mockUploadLogs = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    listCases: (...args: unknown[]) => mockListCases(...args),
    uploadLogs: (...args: unknown[]) => mockUploadLogs(...args),
  },
}));

describe("UploadPage", () => {
  it("uploads selected log file for a case", async () => {
    mockListCases.mockResolvedValue([
      {
        id: "case-1",
        tenant_id: "t1",
        title: "VPN logs",
        status: "open",
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-02T00:00:00Z",
      },
    ]);
    mockUploadLogs.mockResolvedValue({ batch_id: "batch-99" });

    seedAuth();
    renderWithProviders(<UploadPage />);

    await screen.findByRole("heading", { name: /upload logs/i });
    await waitFor(() => expect(screen.getByText("VPN logs")).toBeInTheDocument());
    const selects = screen.getAllByRole("combobox");
    fireEvent.change(selects[0], { target: { value: "case-1" } });
    const file = new File(["2024 ERROR timeout"], "app.log", { type: "text/plain" });
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: /upload & analyze/i }));

    await waitFor(() => expect(mockUploadLogs).toHaveBeenCalledWith("case-1", file, "raw_text"));
    expect(await screen.findByText(/batch-99/i)).toBeInTheDocument();
  });
});
