import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export default function DevicesPage() {
  const { data: devices = [], isLoading, isError, error } = useQuery({
    queryKey: ["devices"],
    queryFn: api.listDevices,
    retry: 1,
  });

  return (
    <div>
      <header className="page-header">
        <h1>Device fleet</h1>
        <p className="page-header-desc">Registered desktop agents and last-seen telemetry.</p>
      </header>
      <div className="card">
        {isLoading ? (
          <p className="loading-text">Loading devices…</p>
        ) : isError ? (
          <p style={{ color: "var(--danger)" }}>
            Failed to load devices: {error instanceof Error ? error.message : "Unknown error"}
            . If you see &quot;Invalid token&quot;, sign out and sign in again (stale session in browser).
            For empty fleet after login, run DB migrations on case-management.
          </p>
        ) : devices.length === 0 ? (
          <p className="card-subtitle">No agents registered. Deploy the desktop agent to endpoints.</p>
        ) : (
          <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Hostname</th>
                <th>OS</th>
                <th>Agent</th>
                <th>Last seen</th>
              </tr>
            </thead>
            <tbody>
              {devices.map((d) => (
                <tr key={d.id}>
                  <td>{d.hostname}</td>
                  <td>{d.os}</td>
                  <td>{d.agent_version}</td>
                  <td>{d.last_seen_at ? new Date(d.last_seen_at).toLocaleString() : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        )}
      </div>
    </div>
  );
}
