import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on :3000; API calls proxy to the FastAPI backend on :8000.
// The backend must be running: uvicorn app.main:app --port 8000
const API_PATHS = [
  "/ask",
  "/ask/stream",
  "/chat",
  "/ingest",
  "/sessions",
  "/approvals",
  "/health",
  "/metrics",
  "/stats",
];

const proxy = {};
for (const path of API_PATHS) {
  proxy[path] = "http://localhost:8000";
}

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy,
  },
});
