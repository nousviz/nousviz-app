import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
// P232: the UI fonts, bundled and served by NousViz (no Google Fonts).
// Phase 2 refresh: Inter for all text, Geist Mono for numbers and code.
// Variable fonts: one file per family covers every weight; each subset
// (Latin, Latin Extended, …) downloads only when the page uses it.
import "@fontsource-variable/inter";
import "@fontsource-variable/geist-mono";
import "./index.css";
// v0.10.1.0: react-grid-layout CSS for the dashboard builder's drag-and-resize.
import "react-grid-layout/css/styles.css";
import "react-resizable/css/styles.css";
import { PrivacyProvider } from "./lib/privacy";
import { queryClient } from "./lib/queryClient";

// Pages load on demand from hashed files. After an update the old files are
// gone, so a tab opened before the update fails to load its next page. Reload
// once to pick up the new version. The 10s guard stops a reload loop if a
// file is really missing; then the error shows as usual.
const RELOAD_GUARD_KEY = "nousviz:chunk-reload-at";
window.addEventListener("vite:preloadError", (event) => {
  const last = Number(sessionStorage.getItem(RELOAD_GUARD_KEY) || 0);
  if (Date.now() - last < 10_000) return;
  sessionStorage.setItem(RELOAD_GUARD_KEY, String(Date.now()));
  event.preventDefault();
  window.location.reload();
});

// react-grab: dev-only component inspector
// Activate with ⌘+Shift+G (Mac) / Ctrl+Shift+G (Windows)
if (import.meta.env.DEV) {
  let grabLoaded = false;
  window.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key === "G" && !grabLoaded) {
      grabLoaded = true;
      import("react-grab");
    }
  });
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <PrivacyProvider>
        <App />
      </PrivacyProvider>
    </QueryClientProvider>
  </React.StrictMode>
);
