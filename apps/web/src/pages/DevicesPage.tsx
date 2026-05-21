import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

type FleetTab = "devices" | "events";

function eventTypeLabel(eventType: string): string {
  switch (eventType) {
    case "error_declared":
      return "Error declared";
    case "error_counted":
      return "Error counted";
    case "batch_uploaded":
      return "Batch uploaded";
    case "device_registered":
      return "Device registered";
    case "device_refreshed":
      return "Device refreshed";
    default:
      return eventType;
  }
}

export default function DevicesPage() {
  const [tab, setTab] = useState<FleetTab>("devices");

  const devicesQuery = useQuery({
    queryKey: ["devices"],
    queryFn: api.listDevices,
    retry: 1,
  });

  const eventsQuery = useQuery({
    queryKey: ["device-events"],
    queryFn: () => api.listDeviceEvents(100),
    retry: 1,
  });

  const { data: devices = [], isLoading: devicesLoading, isError: devicesError, error: devicesErr } =
    devicesQuery;
  const { data: events = [], isLoading: eventsLoading, isError: eventsError, error: eventsErr } =
    eventsQuery;

  const isLoading = tab === "devices" ? devicesLoading : eventsLoading;
  const isError = tab === "devices" ? devicesError : eventsError;
  const error = tab === "devices" ? devicesErr : eventsErr;

  return (
    <div>
      <header className="page-header">
        <h1>Events &amp; Devices</h1>
        <p className="page-header-desc">
          One fleet row per installer device ID (hostname is informational). Per-publish audit below.
        </p>
      </header>

      <div className="tab-bar" role="tablist" aria-label="Fleet views">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "devices"}
          className={tab === "devices" ? "tab active" : "tab"}
          onClick={() => setTab("devices")}
        >
          Devices ({devices.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "events"}
          className={tab === "events" ? "tab active" : "tab"}
          onClick={() => setTab("events")}
        >
          Events ({events.length})
        </button>
      </div>

      <div className="card">
        {isLoading ? (
          <p className="loading-text">{tab === "devices" ? "Loading devices…" : "Loading events…"}</p>
        ) : isError ? (
          <p style={{ color: "var(--danger)" }}>
            Failed to load {tab}: {error instanceof Error ? error.message : "Unknown error"}
            . If you see &quot;Invalid token&quot;, sign out and sign in again. For empty data after login,
            run DB migrations on case-management (revision 004).
          </p>
        ) : tab === "devices" ? (
          devices.length === 0 ? (
            <p className="card-subtitle">No agents registered. Deploy the desktop agent to endpoints.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Device ID</th>
                    <th>Hostname</th>
                    <th>OS</th>
                    <th>Agent</th>
                    <th>Last seen</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((d) => (
                    <tr key={d.id}>
                      <td>
                        <code className="mono-sm">{d.id.slice(0, 8)}…</code>
                      </td>
                      <td>{d.hostname}</td>
                      <td>{d.os}</td>
                      <td>{d.agent_version}</td>
                      <td>{d.last_seen_at ? new Date(d.last_seen_at).toLocaleString() : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : events.length === 0 ? (
          <p className="card-subtitle">No telemetry events yet. Run the desktop agent to publish errors or uploads.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Hostname</th>
                  <th>Device ID</th>
                  <th>Type</th>
                  <th>Product</th>
                  <th>Error ID</th>
                  <th>Case</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e) => (
                  <tr key={e.id}>
                    <td>{new Date(e.created_at).toLocaleString()}</td>
                    <td>{e.hostname ?? "—"}</td>
                    <td>
                      {e.device_id ? (
                        <code className="mono-sm">{e.device_id.slice(0, 8)}…</code>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{eventTypeLabel(e.event_type)}</td>
                    <td>{e.product ?? "—"}</td>
                    <td>
                      <code className="mono-sm">{e.error_id ?? "—"}</code>
                    </td>
                    <td>
                      {e.case_id ? (
                        <Link to={`/cases/${e.case_id}`}>{e.case_id.slice(0, 8)}…</Link>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="card-subtitle" style={{ marginTop: "0.75rem" }}>
              Showing up to 100 most recent events (newest first).
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
