import path from "path";
import { defineConfig } from "vitest/config";

// api.test.ts exercises apiFetch's browser behaviour (localStorage,
// window.location) — it needs a DOM. Shipped in v1.0.2 without any
// runner config, so it had never actually run until this landed.
//
// B350: the "@/" alias, as in vite.config.ts, so a component can be
// tested (BackgroundJobsBanner.test.tsx).
export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  test: {
    environment: "jsdom",
  },
});
