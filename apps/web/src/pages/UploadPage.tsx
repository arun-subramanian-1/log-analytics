import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export default function UploadPage() {
  const { data: cases = [] } = useQuery({ queryKey: ["cases"], queryFn: () => api.listCases() });
  const [caseId, setCaseId] = useState("");
  const [logType, setLogType] = useState("raw_text");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<string>("");
  const [uploadedCaseId, setUploadedCaseId] = useState<string | null>(null);

  const upload = useMutation({
    mutationFn: async () => {
      if (!file || !caseId) throw new Error("Select case and file");
      return api.uploadLogs(caseId, file, logType);
    },
    onSuccess: (data) => {
      const resolved = data.case_id || caseId;
      setUploadedCaseId(resolved);
      setResult(`Uploaded batch ${data.batch_id}. Pipeline will parse → correlate → resolve.`);
    },
    onError: (e) => setResult(e instanceof Error ? e.message : "Upload failed"),
  });

  return (
    <div>
      <header className="page-header">
        <h1>Upload logs</h1>
        <p className="page-header-desc">Attach log batches to an existing case for parsing and correlation.</p>
      </header>
      <div className="card">
        <label>Case</label>
        <select value={caseId} onChange={(e) => setCaseId(e.target.value)}>
          <option value="">Select case...</option>
          {cases.map((c) => (
            <option key={c.id} value={c.id}>{c.title}</option>
          ))}
        </select>
        <label>Log type</label>
        <select value={logType} onChange={(e) => setLogType(e.target.value)}>
          <option value="raw_text">Raw text</option>
          <option value="windows_event">Windows Event Log (JSONL)</option>
          <option value="macos_unified">macOS Unified Log (JSON)</option>
        </select>
        <label>Log file</label>
        <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        <button
          className="btn"
          disabled={!file || !caseId || upload.isPending}
          onClick={() => upload.mutate()}
        >
          Upload & analyze
        </button>
        {result && (
          <p style={{ marginTop: "1rem" }}>
            {result}
            {uploadedCaseId && (
              <>
                {" "}
                <Link to={`/cases/${uploadedCaseId}`}>View case (resolution &amp; logs)</Link>
              </>
            )}
          </p>
        )}
      </div>
    </div>
  );
}
