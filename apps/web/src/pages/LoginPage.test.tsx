import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import LoginPage from "./LoginPage";
import { clearAuth, renderWithProviders } from "../test-utils";

const mockLogin = vi.fn();
const mockGetOidcConfig = vi.fn();

vi.mock("../api/client", () => ({
  api: {
    getOidcConfig: (...args: unknown[]) => mockGetOidcConfig(...args),
    login: vi.fn(),
  },
}));

vi.mock("../auth/AuthContext", async () => {
  const actual = await vi.importActual<typeof import("../auth/AuthContext")>("../auth/AuthContext");
  return {
    ...actual,
    useAuth: () => ({
      login: mockLogin,
      isAuthenticated: false,
      token: null,
      tenantId: null,
      roles: [],
      logout: vi.fn(),
    }),
  };
});

describe("LoginPage", () => {
  beforeEach(() => {
    clearAuth();
    mockLogin.mockReset();
    mockGetOidcConfig.mockResolvedValue({ enabled: false });
  });

  it("renders sign-in form", async () => {
    renderWithProviders(<LoginPage />, { route: "/login" });
    expect(await screen.findByRole("heading", { name: /log analytics portal/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("shows OIDC badge when enabled", async () => {
    mockGetOidcConfig.mockResolvedValue({ enabled: true, issuer: "https://idp.example" });
    renderWithProviders(<LoginPage />, { route: "/login" });
    expect(await screen.findByText(/OIDC/i)).toBeInTheDocument();
  });

  it("submits credentials via auth login", async () => {
    mockLogin.mockResolvedValue(undefined);
    renderWithProviders(<LoginPage />, { route: "/login" });
    const inputs = screen.getAllByRole("textbox");
    fireEvent.change(inputs[1], { target: { value: "admin" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() =>
      expect(mockLogin).toHaveBeenCalledWith("admin", "demo", "default-tenant"),
    );
  });

  it("displays error when login fails", async () => {
    mockLogin.mockRejectedValue(new Error("Invalid credentials"));
    renderWithProviders(<LoginPage />, { route: "/login" });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/invalid credentials/i)).toBeInTheDocument();
  });
});
