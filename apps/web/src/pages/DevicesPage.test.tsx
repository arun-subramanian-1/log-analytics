import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import DevicesPage from "./DevicesPage";
import { renderWithProviders, seedAuth } from "../test-utils";

const mockListDevices = vi.fn();
const mockListDeviceEvents = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    listDevices: (...args: unknown[]) => mockListDevices(...args),
    listDeviceEvents: (...args: unknown[]) => mockListDeviceEvents(...args),
  },
}));

describe("DevicesPage", () => {
  it("shows empty fleet message on devices tab", async () => {
    mockListDevices.mockResolvedValue([]);
    mockListDeviceEvents.mockResolvedValue([]);
    seedAuth();
    renderWithProviders(<DevicesPage />);
    expect(await screen.findByText(/no agents registered/i)).toBeInTheDocument();
  });

  it("lists registered devices with device id", async () => {
    mockListDeviceEvents.mockResolvedValue([]);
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
    expect(screen.getByText(/Device ID/i)).toBeInTheDocument();
  });

  it("lists recent events on events tab", async () => {
    mockListDevices.mockResolvedValue([]);
    mockListDeviceEvents.mockResolvedValue([
      {
        id: "ev1",
        device_id: "d1",
        hostname: "mac.lan",
        product: "workspace",
        error_id: "AUTH_TIMEOUT",
        case_id: "case-1",
        event_type: "error_declared",
        created_at: "2024-06-01T12:00:00Z",
      },
    ]);
    seedAuth();
    renderWithProviders(<DevicesPage />);
    expect(screen.getByRole("tab", { name: /events \(1\)/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /events/i }));
    await waitFor(() => expect(mockListDeviceEvents).toHaveBeenCalled());
    expect(await screen.findByText("mac.lan")).toBeInTheDocument();
    expect(screen.getByText(/Error declared/i)).toBeInTheDocument();
  });
});
