import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";

export default function PlaybookDetailPage() {
  const { playbookId } = useParams<{ playbookId: string }>();
  const { data: playbooks = [], isLoading } = useQuery({
    queryKey: ["playbooks"],
    queryFn: api.listPlaybooks,
  });

  const playbook = playbooks.find((pb) => pb.playbook_id === playbookId);

  if (isLoading) {
    return <p className="loading-text">Loading playbook…</p>;
  }

  if (!playbook) {
    return (
      <div>
        <Link to="/playbooks" className="back-link">
          ← All playbooks
        </Link>
        <div className="empty-state" style={{ marginTop: "1.5rem" }}>
          <strong>Playbook not found</strong>
          <p>No playbook matches ID {playbookId ?? "(missing)"}.</p>
        </div>
      </div>
    );
  }

  return (
    <div>
      <Link to="/playbooks" className="back-link">
        ← All playbooks
      </Link>

      <header className="playbook-detail-header">
        <div className="playbook-meta">
          <span className="playbook-id">{playbook.playbook_id}</span>
          <span className="playbook-steps-count">
            {playbook.steps.length} step{playbook.steps.length === 1 ? "" : "s"}
          </span>
        </div>
        <h1>{playbook.title}</h1>
        <p className="playbook-detail-root-cause">{playbook.root_cause}</p>
      </header>

      <section className="card">
        <h2 className="card-title">Remediation steps</h2>
        <ol className="playbook-steps">
          {playbook.steps.map((s) => (
            <li key={s.order} className="playbook-step">
              <span className="playbook-step-num" aria-hidden>
                {s.order}
              </span>
              <div>
                <div className="playbook-step-title">{s.title}</div>
                <div className="playbook-step-desc">{s.description}</div>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
