import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    coverage: {
      provider: "v8",
      reportsDirectory: path.resolve(__dirname, "../../coverage/frontend/web"),
      reporter: ["text", "html", "json-summary", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: [
        "src/main.tsx",
        "src/test-setup.ts",
        "src/test-utils.tsx",
        "src/**/*.test.{ts,tsx}",
      ],
      thresholds: {
        lines: 95,
        statements: 95,
        functions: 90,
        branches: 85,
      },
    },
  },
});
