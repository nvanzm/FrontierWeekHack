import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// In development the UI runs on :5173 and proxies /api to the Python server (qradar_dashboard.py on :8091).
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8091" } },
  build: { outDir: "dist", emptyOutDir: true },
  test: { environment: "node", include: ["tests/**/*.test.ts"] },
});
