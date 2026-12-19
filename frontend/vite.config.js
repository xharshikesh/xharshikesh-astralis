import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: "../backend/static", emptyOutDir: true },
  test: { environment: "jsdom", globals: true, include: ["src/**/*.test.jsx"] },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
