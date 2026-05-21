import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, caseCore } from "../api/client";

export default function CaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [events, setEvents] = useState<Array<{ type: string; title?: string; message?: string }>>([]);

  const { data: caseData, isLoading } = useQuery({
    queryKey: ["case", id],
    queryFn: () => api.getCase(id!),
    enabled: !!id,
    refetchInterval: (q) => {
      const c = q.state.data ? caseCore(q.state.data) : null;
      return c?.status === "resolved" ? false : 5000;
    },
  });

  useEffect(() => {
    if (!id) return;
    return api.subscribeCaseEvents(id, (evt) => {
      setEvents((prev) => [...prev.slice(-19), evt as { type: string; title?: string }]);
      qc.invalidateQueries({ queryKey: ["case", id] });
    });
  }, [id, qc]);

  const core = caseData ? caseCore(caseData) : null;
  const sig = caseData?.correlation_summary?.[0];
  const timeline = caseData?.timeline ?? [];
  const batches = caseData?.log_batches ?? [];
  const correlation = caseData?.correlation_summary ?? [];

  const diagnose = useMutation({
    mutationFn: () =>
      api.diagnose(
        id!,
        sig?.error_code || caseData?.error_id || undefined,
        sig?.module || undefined
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["case", id] }),
  });

  if (isLoading || !caseData || !core) return <p>Loading case...</p>;

  return (
    <div>
      <h1>{core.title}</h1>
      <p>
        <span className={`status status-${core.status}`}>{core.status}</span>
        <span className="badge">{core.id}</span>
      </p>

      <p className="page-hint">
        <strong>Log triage:</strong> upload logs on{" "}
        <Link to="/upload">Upload</Link>, then open this case. Parsed events appear below after
        parser → correlation workers run (~30s).
      </p>

      <div className="card">
        <h2>Ingest &amp; error context</h2>
        <table className="meta-table">
          <tbody>
            <tr>
              <th>error_id</th>
              <td>{caseData.error_id || "—"}</td>
            </tr>
            <tr>
              <th>product</th>
              <td>{caseData.product || "—"}</td>
            </tr>
            <tr>
              <th>app_version</th>
              <td>{core.app_version || "—"}</td>
            </tr>
            <tr>
              <th>Jira</th>
              <td>
                {caseData.jira?.jira_url ? (
                  <a href={caseData.jira.jira_url} target="_blank" rel="noreferrer">
                    {caseData.jira.jira_key}
                  </a>
                ) : (
                  "Not linked"
                )}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card log-viewer-card">
        <h2>Log viewer — uploaded files (S3)</h2>
        {batches.length === 0 ? (
          <p className="empty-hint">
            No log batches yet. Use <Link to="/upload">Upload</Link> and select this case (or upload
            with matching <code>error_id</code>).
          </p>
        ) : (
          batches.map((b) => (
            <div key={b.batch_id} className="log-excerpt-block">
              <div className="log-excerpt-meta">
                <span className={`status status-${b.parsed_status || "pending"}`}>
                  {b.parsed_status || "pending"}
                </span>
                <span className="badge">{(b.log_types || []).join(", ")}</span>
                <span style={{ fontSize: "0.8rem", color: "#8b949e" }}>{b.s3_uri}</span>
              </div>
              {b.log_excerpt ? (
                <pre className="log-excerpt-pre">{b.log_excerpt}</pre>
              ) : (
                <p className="empty-hint">Preview unavailable (S3 read failed or still uploading).</p>
              )}
            </div>
          ))
        )}
      </div>

      <div className="card log-viewer-card">
        <h2>Log viewer — parsed events (OpenSearch)</h2>
        {timeline.length === 0 ? (
          <p className="empty-hint">
            No indexed events yet. Confirm parser-worker and correlation-worker are running; check{" "}
            <code>logs/docker/parser-worker/app.log</code> on the host.
          </p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Level</th>
                <th>Code</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {timeline.slice(0, 100).map((ev) => (
                <tr key={ev.event_id}>
                  <td>{new Date(ev.timestamp).toLocaleString()}</td>
                  <td>{ev.level}</td>
                  <td>{ev.error_code || "—"}</td>
                  <td className="log-message-cell">{ev.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h2>Correlation summary</h2>
        {correlation.length === 0 ? (
          <p className="empty-hint">No signatures yet — appears after correlation indexes ERROR lines.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>error_code</th>
                <th>module</th>
                <th>events</th>
                <th>sample</th>
              </tr>
            </thead>
            <tbody>
              {correlation.map((row, i) => (
                <tr key={i}>
                  <td>{row.error_code || "—"}</td>
                  <td>{row.module || "—"}</td>
                  <td>{row.event_count}</td>
                  <td className="log-message-cell">{row.sample_message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {caseData.resolutions && caseData.resolutions.length > 0 && (
        <div className="card">
          <h2>Resolution</h2>
          {caseData.resolutions.map((r) => (
            <div key={r.resolution_id} className="timeline-item">
              <strong>{r.playbook_id}</strong>
              <span className="badge">
                {Math.round(r.confidence * 100)}% · {r.tier}
              </span>
              {r.applied_at && (
                <span style={{ color: "#8b949e", marginLeft: "0.5rem" }}>
                  {new Date(r.applied_at).toLocaleString()}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="card">
        <h2>Live pipeline (SSE)</h2>
        {events.length === 0 ? (
          <p className="empty-hint">Waiting for resolution / notification events…</p>
        ) : (
          events.map((e, i) => (
            <div key={i} className="timeline-item">
              <strong>{e.type}</strong> {e.title}
            </div>
          ))
        )}
      </div>

      {core.status !== "resolved" && (
        <button className="btn" onClick={() => diagnose.mutate()} disabled={diagnose.isPending}>
          Run diagnostic
        </button>
      )}

      {caseData.collection_requests?.length > 0 && (
        <div className="card">
          <h2>Collection requests</h2>
          {caseData.collection_requests.map((r) => (
            <div key={r.id} className="timeline-item">
              <strong>{r.status}</strong>
              <pre style={{ fontSize: "0.8rem", overflow: "auto" }}>
                {JSON.stringify(r.manifest, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
