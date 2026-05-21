import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useState } from "react";
import { api, type CaseFilters } from "../api/client";

export default function CasesPage() {
  const qc = useQueryClient();
  const [filters, setFilters] = useState<CaseFilters>({});
  const [title, setTitle] = useState("");

  const { data: cases = [], isLoading } = useQuery({
    queryKey: ["cases", filters],
    queryFn: () => api.listCases(filters),
  });

  const create = useMutation({
    mutationFn: () => api.createCase(title || "New support case"),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["cases"] });
      setTitle("");
    },
  });

  return (
    <div>
      <header className="page-header">
        <h1>Cases</h1>
        <p className="page-header-desc">Search, filter, and create support cases.</p>
      </header>

      <div className="card">
        <h2>Filter</h2>
        <div className="filter-row">
          <label>
            Status
            <select
              value={filters.status || ""}
              onChange={(e) =>
                setFilters((f) => ({ ...f, status: e.target.value || undefined }))
              }
            >
              <option value="">All</option>
              <option value="open">open</option>
              <option value="analyzing">analyzing</option>
              <option value="resolved">resolved</option>
              <option value="needs_collection">needs_collection</option>
            </select>
          </label>
          <label>
            Product
            <input
              value={filters.product || ""}
              onChange={(e) =>
                setFilters((f) => ({ ...f, product: e.target.value || undefined }))
              }
              placeholder="log-insights"
            />
          </label>
          <label>
            error_id
            <input
              value={filters.error_id || ""}
              onChange={(e) =>
                setFilters((f) => ({ ...f, error_id: e.target.value || undefined }))
              }
              placeholder="DB_CONN.REFUSED.V1"
            />
          </label>
        </div>
      </div>

      <div className="card inline-actions">
        <div className="field-grow">
          <label>New case title</label>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Describe the issue" />
        </div>
        <button type="button" className="btn" onClick={() => create.mutate()} disabled={create.isPending}>
          Create case
        </button>
      </div>
      {isLoading ? (
        <p className="loading-text">Loading cases…</p>
      ) : (
        <div className="card">
          <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>App version</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link to={`/cases/${c.id}`}>{c.title}</Link>
                  </td>
                  <td>
                    <span className={`status status-${c.status}`}>{c.status}</span>
                  </td>
                  <td>{c.app_version || "—"}</td>
                  <td>{new Date(c.updated_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      )}
    </div>
  );
}
