import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const host = process.env.TAURI_DEV_HOST;

export default defineConfig({
  plugins: [react()],
  optimizeDeps: {
    include: [
      "marked",
      "dompurify",
      "katex",
      "@lezer/highlight",
      "@milkdown/crepe/builder",
      "@milkdown/crepe/feature/block-edit",
      "@milkdown/crepe/feature/code-mirror",
      "@milkdown/crepe/feature/cursor",
      "@milkdown/crepe/feature/image-block",
      "@milkdown/crepe/feature/link-tooltip",
      "@milkdown/crepe/feature/list-item",
      "@milkdown/crepe/feature/placeholder",
      "@milkdown/crepe/feature/table",
      "@milkdown/crepe/feature/toolbar"
    ]
  },
  // Production keeps pure dynamic import boundaries (RichEditor and SourceEditor).
  // Do not force CodeMirror/Milkdown or React into vendor chunks: the rich editor
  // shares CodeMirror asynchronously and manual grouping there risks TDZ cycles.
  // 800 kB covers the known offline editor chunk (measured ~761 kB raw); the entry
  // and source editor stay below it after the lazy-import split.
  build: {
    chunkSizeWarningLimit: 800
  },
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    host: host || false,
    hmr: host ? { protocol: "ws", host, port: 1421 } : undefined,
    watch: { ignored: ["**/src-tauri/**"] }
  },
  envPrefix: ["VITE_", "TAURI_"]
});
