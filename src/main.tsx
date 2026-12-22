import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./ios.css";
import "./daynight.css";
import "./studio.css";
import {
  installWindowProbe,
  metricsEnabled,
  observeLongTasks,
  recordCommit
} from "./lib/editorMetrics";
import { logDiagnostic } from "./lib/api";

try {
  const stored = JSON.parse(localStorage.getItem("inkstone.settings.v1") ?? "null") as { theme?: string } | null;
  // 青花 is the default day identity; 墨玉 is night. Legacy sepia settings migrate to 青花.
  document.documentElement.dataset.theme = stored?.theme === "night" ? "night" : "paper";
} catch {
  // Invalid local settings fall back to the 青花 day theme without blocking startup.
  document.documentElement.dataset.theme = "paper";
}

if ("__TAURI_INTERNALS__" in window && !("__PERF_FS" in window)) {
  document.documentElement.dataset.desktopFrame = "true";
}

installWindowProbe();
observeLongTasks();

if ("__TAURI_INTERNALS__" in window && !("__PERF_FS" in window)) {
  window.addEventListener("error", (event) => {
    void logDiagnostic("error", "renderer_error", event.error instanceof Error ? event.error.name : "unknown");
  });
  window.addEventListener("unhandledrejection", (event) => {
    void logDiagnostic("error", "renderer_rejection", event.reason instanceof Error ? event.reason.name : "unknown");
  });
}

const tree = (
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  metricsEnabled ? (
    <React.Profiler id="inkstone" onRender={recordCommit}>
      {tree}
    </React.Profiler>
  ) : (
    tree
  )
);
