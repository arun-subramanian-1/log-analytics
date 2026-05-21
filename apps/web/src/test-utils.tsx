import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, type MemoryRouterProps } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";

export function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}

export function seedAuth(roles: string[] = ["support"]) {
  localStorage.setItem("token", "test-token");
  localStorage.setItem("tenantId", "default-tenant");
  localStorage.setItem("roles", JSON.stringify(roles));
}

export function clearAuth() {
  localStorage.clear();
}

type Options = {
  route?: string;
  queryClient?: QueryClient;
  routerProps?: MemoryRouterProps;
} & Omit<RenderOptions, "wrapper">;

export function renderWithProviders(ui: ReactElement, options: Options = {}) {
  const { route = "/", queryClient = createTestQueryClient(), routerProps, ...renderOptions } =
    options;
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[route]} {...routerProps}>
          {ui}
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
    renderOptions,
  );
}
