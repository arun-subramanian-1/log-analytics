import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export default function DashboardPage() {
  const { data: cases = [] } = useQuery({ queryKey: ["cases"], queryFn: () => api.listCases() });
  const { data: devices = [] } = useQuery({ queryKey: ["devices"], queryFn: api.listDevices });

  const open = cases.filter((c) => c.status === "open" || c.status === "analyzing").length;
  const resolved = cases.filter((c) => c.status === "resolved").length;
  const needsCollection = cases.filter((c) => c.status === "needs_collection").length;

  return (
    <div>
      <header className="page-header">
        <h1>Dashboard</h1>
        <p className="page-header-desc">Overview of active cases and registered fleet agents.</p>
      </header>

      <div className="stat-grid">
        <div className="stat-card">
          <h3>{cases.length}</h3>
          <p>Total cases</p>
        </div>
        <div className="stat-card">
          <h3>{open}</h3>
          <p>Open / analyzing</p>
        </div>
        <div className="stat-card">
          <h3>{resolved}</h3>
          <p>Resolved</p>
        </div>
        <div className="stat-card">
          <h3>{needsCollection}</h3>
          <p>Needs collection</p>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Recent cases</h2>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {cases.slice(0, 5).map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link to={`/cases/${c.id}`}>{c.title}</Link>
                  </td>
                  <td>
                    <span className={`status status-${c.status}`}>{c.status}</span>
                  </td>
                  <td>{new Date(c.updated_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">
            Fleet ({devices.length} {devices.length === 1 ? "device" : "devices"}){" "}
            <Link to="/devices" className="card-subtitle" style={{ fontWeight: 400, marginLeft: "0.5rem" }}>
              Events &amp; devices →
            </Link>
          </h2>
        </div>
        {devices.length === 0 ? (
          <p className="card-subtitle">No agents registered yet.</p>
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
