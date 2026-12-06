// Vite = the dev server and build tool for the React app.
// The proxy forwards every /api request to the FastAPI backend on port 8000,
// so the browser only ever talks to one address (no CORS setup needed).
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
