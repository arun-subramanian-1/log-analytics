import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AuthProvider, useAuth } from "./AuthContext";

const mockApiLogin = vi.hoisted(() => vi.fn());

vi.mock("../api/client", () => ({
  api: {
    login: (...args: unknown[]) => mockApiLogin(...args),
  },
}));

function Probe() {
  const { isAuthenticated, tenantId, roles, logout } = useAuth();
  return (
    <div>
      <span data-testid="auth">{isAuthenticated ? "yes" : "no"}</span>
      <span data-testid="tenant">{tenantId}</span>
      <span data-testid="roles">{roles.join(",")}</span>
      <button onClick={logout}>logout</button>
    </div>
  );
}

describe("AuthContext", () => {
  beforeEach(() => {
    localStorage.clear();
    mockApiLogin.mockResolvedValue({
      access_token: "tok-abc",
      tenant_id: "tenant-1",
      roles: ["support", "kb_admin"],
    });
  });

  it("restores session from localStorage", () => {
    localStorage.setItem("token", "saved");
    localStorage.setItem("tenantId", "t1");
    localStorage.setItem("roles", '["customer"]');

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    expect(screen.getByTestId("auth")).toHaveTextContent("yes");
    expect(screen.getByTestId("tenant")).toHaveTextContent("t1");
    expect(screen.getByTestId("roles")).toHaveTextContent("customer");
  });

  it("logout clears stored credentials", async () => {
    localStorage.setItem("token", "saved");
    localStorage.setItem("tenantId", "t1");
    localStorage.setItem("roles", "[]");

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /logout/i }));
    expect(screen.getByTestId("auth")).toHaveTextContent("no");
    expect(localStorage.getItem("token")).toBeNull();
  });

  it("login persists token via api", async () => {
    function LoginProbe() {
      const { login, isAuthenticated } = useAuth();
      return (
        <button
          onClick={() => login("support", "demo", "default-tenant")}
          disabled={isAuthenticated}
        >
          sign-in
        </button>
      );
    }

    render(
      <AuthProvider>
        <LoginProbe />
      </AuthProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /sign-in/i }));
    await waitFor(() => expect(mockApiLogin).toHaveBeenCalled());
    await waitFor(() => expect(localStorage.getItem("token")).toBe("tok-abc"));
  });

  it("useAuth throws outside provider", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    function Bad() {
      useAuth();
      return null;
    }
    expect(() => render(<Bad />)).toThrow(/AuthProvider/);
    spy.mockRestore();
  });
});
