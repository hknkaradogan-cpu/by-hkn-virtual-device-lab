import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Geliştirmede /api ve /ws istekleri backend'e (8000) yönlendirilir.
const target = process.env.BYHKN_API || "http://127.0.0.1:8000";
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: { "/api": target, "/ws": { target, ws: true } },
  },
});
