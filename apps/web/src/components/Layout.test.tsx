import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import Layout from "./Layout";
import { clearAuth, renderWithProviders, seedAuth } from "../test-utils";

vi.mock("../api/client", () => ({
  api: { getOidcConfig: vi.fn().mockResolvedValue({ enabled: false }) },
}));

function RoutesUnderLayout() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<p>Home content</p>} />
        <Route path="cases" element={<p>Cases content</p>} />
      </Route>
    </Routes>
  );
}

describe("Layout", () => {
  it("renders navigation and outlet", () => {
    seedAuth(["support", "kb_admin"]);
    renderWithProviders(<RoutesUnderLayout />, { route: "/" });
    expect(screen.getByText(/log analytics/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /dashboard/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /cases/i })).toBeInTheDocument();
    expect(screen.getByText("Home content")).toBeInTheDocument();
    expect(screen.getByText(/support, kb_admin/i)).toBeInTheDocument();
  });

  it("sign out clears auth", () => {
    seedAuth();
    renderWithProviders(<RoutesUnderLayout />, { route: "/" });
    fireEvent.click(screen.getByRole("button", { name: /sign out/i }));
    expect(localStorage.getItem("token")).toBeNull();
  });
});
