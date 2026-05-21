import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

export default function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("support");
  const [password, setPassword] = useState("demo");
  const [tenantId, setTenantId] = useState("default-tenant");
  const [error, setError] = useState("");
  const [oidc, setOidc] = useState<{ enabled: boolean; issuer?: string }>({ enabled: false });

  useEffect(() => {
    if (isAuthenticated) navigate("/");
    api.getOidcConfig().then(setOidc).catch(() => {});
  }, [isAuthenticated, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await login(username, password, tenantId);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    }
  };

  return (
    <div className="login-shell">
      <div className="login-page card">
        <div className="login-brand">
          <div className="sidebar-brand-mark" aria-hidden>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
              <path d="M4 18 L12 6 L20 18" />
              <path d="M8 14 L16 14" opacity="0.6" />
            </svg>
          </div>
          <div>
            <h1>Log Analytics Portal</h1>
            <p className="page-header-desc" style={{ margin: 0 }}>
              Enterprise log troubleshooting &amp; resolution
            </p>
          </div>
        </div>
        {oidc.enabled && <p className="badge badge-info">OIDC: {oidc.issuer}</p>}
        <form onSubmit={handleSubmit}>
          <label htmlFor="tenant">Tenant ID</label>
          <input id="tenant" value={tenantId} onChange={(e) => setTenantId(e.target.value)} />
          <label htmlFor="username">Username</label>
          <input id="username" value={username} onChange={(e) => setUsername(e.target.value)} />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error && (
            <p style={{ color: "var(--danger)", fontSize: "0.875rem", marginBottom: "0.75rem" }}>
              {error}
            </p>
          )}
          <button className="btn" type="submit" style={{ width: "100%" }}>
            Sign in
          </button>
        </form>
        <p className="page-header-desc" style={{ fontSize: "0.8rem", marginTop: "1.25rem" }}>
          Demo users: support / customer / admin (any password)
        </p>
      </div>
    </div>
  );
}
