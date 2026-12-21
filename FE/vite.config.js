import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend has no CORS setup, so we proxy /api to FastAPI.
// Browser -> localhost:5173/api/... -> 127.0.0.1:8000/api/...
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
