import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server proxies /api to Flask, so the browser never needs the backend
// origin and no API keys are ever present in frontend code.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:5000" } },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/setupTests.js" },
});
