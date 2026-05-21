import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3-3" />
    </svg>
  );
}

function truncate(text: string, maxLen: number) {
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen).trimEnd()}…`;
}

export default function PlaybooksPage() {
  const { roles } = useAuth();
  const [query, setQuery] = useState("");
  const { data: playbooks = [], isLoading } = useQuery({
    queryKey: ["playbooks"],
    queryFn: api.listPlaybooks,
  });

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return playbooks;
    return playbooks.filter(
      (pb) =>
        pb.title.toLowerCase().includes(q) ||
        pb.root_cause.toLowerCase().includes(q) ||
        pb.playbook_id.toLowerCase().includes(q) ||
        pb.steps.some(
          (s) =>
            s.title.toLowerCase().includes(q) || s.description.toLowerCase().includes(q)
        )
    );
  }, [playbooks, query]);

  return (
    <div>
      <header className="page-header">
        <div className="page-header-row">
          <div>
            <h1>Knowledge base — Playbooks</h1>
            <p className="page-header-desc">
              Curated remediation guides matched to error signatures. Select a playbook to view
              full steps.
            </p>
          </div>
          <div className="page-toolbar">
            <div className="search-input-wrap">
              <SearchIcon />
              <input
                className="search-input"
                type="search"
                placeholder="Search playbooks…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Search playbooks"
              />
            </div>
            {!roles.includes("kb_admin") && (
              <span className="badge badge-warning">Read-only (kb_admin required to edit)</span>
            )}
          </div>
        </div>
      </header>

      {isLoading ? (
        <p className="loading-text">Loading playbooks…</p>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <strong>{query ? "No matching playbooks" : "No playbooks yet"}</strong>
          <p>
            {query
              ? "Try a different search term or clear the filter."
              : "Playbooks will appear here once published to the knowledge base."}
          </p>
        </div>
      ) : (
        <div className="playbook-tiles">
          {filtered.map((pb) => (
            <Link
              key={pb.playbook_id}
              to={`/playbooks/${encodeURIComponent(pb.playbook_id)}`}
              className="playbook-tile"
            >
              <div className="playbook-tile-top">
                <span className="playbook-id">{pb.playbook_id}</span>
                <span className="playbook-steps-count">
                  {pb.steps.length} step{pb.steps.length === 1 ? "" : "s"}
                </span>
              </div>
              <h2 className="playbook-tile-title">{pb.title}</h2>
              <p className="playbook-tile-summary">{truncate(pb.root_cause, 140)}</p>
              <span className="playbook-tile-cta">View playbook →</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
