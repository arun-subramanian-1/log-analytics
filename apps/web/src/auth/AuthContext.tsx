import React, { createContext, useContext, useMemo, useState } from "react";
import { api } from "../api/client";

interface AuthState {
  token: string | null;
  tenantId: string | null;
  roles: string[];
  login: (username: string, password: string, tenantId: string) => Promise<void>;
  logout: () => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(localStorage.getItem("token"));
  const [tenantId, setTenantId] = useState<string | null>(localStorage.getItem("tenantId"));
  const [roles, setRoles] = useState<string[]>(
    JSON.parse(localStorage.getItem("roles") || "[]")
  );

  const login = async (username: string, password: string, tenant: string) => {
    const data = await api.login(username, password, tenant);
    setToken(data.access_token);
    setTenantId(data.tenant_id);
    setRoles(data.roles);
    localStorage.setItem("token", data.access_token);
    localStorage.setItem("tenantId", data.tenant_id);
    localStorage.setItem("roles", JSON.stringify(data.roles));
  };

  const logout = () => {
    setToken(null);
    setTenantId(null);
    setRoles([]);
    localStorage.removeItem("token");
    localStorage.removeItem("tenantId");
    localStorage.removeItem("roles");
  };

  const value = useMemo(
    () => ({
      token,
      tenantId,
      roles,
      login,
      logout,
      isAuthenticated: !!token,
    }),
    [token, tenantId, roles]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
