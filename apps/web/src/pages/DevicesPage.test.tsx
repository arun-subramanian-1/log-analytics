import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import DevicesPage from "./DevicesPage";
import { renderWithProviders, seedAuth } from "../test-utils";

const mockListDevices = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    listDevices: (...args: unknown[]) => mockListDevices(...args),
  },
}));

describe("DevicesPage", () => {
  it("shows empty fleet message", async () => {
    mockListDevices.mockResolvedValue([]);
    seedAuth();
    renderWithProviders(<DevicesPage />);
    expect(await screen.findByText(/no agents registered/i)).toBeInTheDocument();
  });

  it("lists registered devices", async () => {
    mockListDevices.mockResolvedValue([
      {
        id: "d1",
        hostname: "ws-laptop",
        os: "windows",
        agent_version: "2.0.1",
        last_seen_at: "2024-06-01T12:00:00Z",
      },
    ]);
    seedAuth();
    renderWithProviders(<DevicesPage />);
    expect(await screen.findByText("ws-laptop")).toBeInTheDocument();
    expect(screen.getByText("windows")).toBeInTheDocument();
    expect(screen.getByText("2.0.1")).toBeInTheDocument();
  });
});
