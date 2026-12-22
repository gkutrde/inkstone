import { useEffect, useState } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";

interface WindowControlsProps {
  onClose: () => void;
}

function inTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

/**
 * R4 caption glyphs on a fixed 24x24 CSS-pixel box. Coordinates are snapped to device
 * pixels at 1x so hairline geometry never straddles two pixel rows/columns:
 * minimize is a true 10x1 bar (covers row 12 exactly), maximize a 9x9 pitch hollow
 * square with 1px strokes centered on half-pixels, restore a matching offset double
 * frame with no collinear overlap, and close a crisp 10x10 X.
 */
function MinimizeGlyph() {
  return (
    <svg className="window-glyph" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true" focusable="false">
      <path d="M7 12.5h10" strokeWidth={1} strokeLinecap="butt" />
    </svg>
  );
}

function MaximizeGlyph() {
  return (
    <svg className="window-glyph" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true" focusable="false">
      <rect x="7.5" y="7.5" width="9" height="9" strokeWidth={1} />
    </svg>
  );
}

function RestoreGlyph() {
  return (
    <svg className="window-glyph" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true" focusable="false">
      <path d="M9.5 9.5V5.5h9v9h-4" strokeWidth={1} strokeLinecap="butt" strokeLinejoin="miter" />
      <rect x="5.5" y="9.5" width="9" height="9" strokeWidth={1} />
    </svg>
  );
}

function CloseGlyph() {
  return (
    <svg className="window-glyph" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true" focusable="false">
      <path d="M7 7l10 10M17 7 7 17" strokeWidth={1.1} strokeLinecap="round" />
    </svg>
  );
}

/* Scoped component contract: wins over legacy studio/ios/styles layers by specificity + order,
   without editing shared stylesheets owned by other tasks. */
const WINDOW_CONTROLS_CSS = `
.window-controls, html[data-theme] .app.studio-r3 .window-controls {
  display: flex;
  align-items: stretch;
  align-self: flex-start;
  height: 44px;
  gap: 0;
  margin: 0 0 0 4px;
  padding: 0;
  border-left: 1px solid var(--rule, rgba(31, 30, 27, 0.08));
  background: transparent;
  box-shadow: none;
  flex: 0 0 auto;
}
html:not([data-desktop-frame="true"]) .window-controls {
  display: none;
}
.window-controls .window-control,
html[data-theme] .app.studio-r3 .window-controls .window-control {
  width: 46px;
  min-width: 46px;
  flex: 0 0 46px;
  height: 100%;
  align-self: stretch;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  margin: 0;
  border: 0;
  border-radius: 0;
  background-color: transparent;
  background-image: none;
  color: var(--ink-2, var(--ink, #3f3d38));
  opacity: 1;
  box-shadow: none;
  cursor: default;
  -webkit-app-region: no-drag;
  transition: background-color 90ms ease;
}
.window-control .window-glyph {
  display: block;
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  pointer-events: none;
}
.window-controls .window-control:not(.window-close):hover,
html[data-theme] .app.studio-r3 .window-controls .window-control:not(.window-close):hover {
  background-color: var(--bg-subtle, rgba(31, 30, 27, 0.06));
  color: var(--ink, #1f1e1b);
}
.window-controls .window-control.window-close:hover,
html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:hover {
  background-color: #c42b1c;
  color: #ffffff;
}
.window-controls .window-control:not(.window-close):active,
html[data-theme] .app.studio-r3 .window-controls .window-control:not(.window-close):active {
  background-color: var(--bg-subtle, rgba(31, 30, 27, 0.06));
}
.window-controls .window-control.window-close:active,
html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:active {
  background-color: #a82417;
  color: #ffffff;
}
.window-controls .window-control:focus-visible,
html[data-theme] .app.studio-r3 .window-controls .window-control:focus-visible {
  outline: 2px solid var(--accent, var(--ring, #2c5b84));
  outline-offset: -2px;
  opacity: 1;
}
.window-controls .window-control.window-close:focus-visible,
html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:focus-visible {
  outline-color: #c42b1c;
}
.window-controls .window-control.window-close:hover:focus-visible,
html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:hover:focus-visible {
  outline-color: #ffffff;
}

/* Compact pill inside focus mode (not the full-height header row). */
.focus-window-bar .window-controls,
html[data-theme] .app.studio-r3 .focus-window-bar .window-controls {
  height: 100%;
  align-self: center;
  gap: 2px;
  margin: 0;
  padding: 0;
  border-left: 0;
}
.focus-window-bar .window-controls .window-control,
html[data-theme] .app.studio-r3 .focus-window-bar .window-controls .window-control {
  width: 40px;
  min-width: 40px;
  flex: 0 0 40px;
  height: 28px;
  align-self: center;
  border-radius: 6px;
}

@media (pointer: coarse) {
  .app-header .window-controls .window-control,
  html[data-theme] .app.studio-r3 .app-header .window-controls .window-control {
    width: 46px;
    min-width: 44px;
    flex-basis: 46px;
    min-height: 44px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .window-controls .window-control,
  html[data-theme] .app.studio-r3 .window-controls .window-control {
    transition: none !important;
  }
}

@media (forced-colors: active) {
  .window-controls,
  html[data-theme] .app.studio-r3 .window-controls {
    border-left-color: ButtonText;
    background: transparent;
  }
  .window-controls .window-control,
  html[data-theme] .app.studio-r3 .window-controls .window-control,
  .window-controls .window-control.window-close:hover,
  html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:hover {
    background-color: transparent;
    color: ButtonText;
  }
  .window-controls .window-control:hover,
  html[data-theme] .app.studio-r3 .window-controls .window-control:hover,
  .window-controls .window-control.window-close:hover,
  html[data-theme] .app.studio-r3 .window-controls .window-control.window-close:hover {
    background-color: Highlight;
    color: HighlightText;
  }
  .window-controls .window-control:focus-visible,
  html[data-theme] .app.studio-r3 .window-controls .window-control:focus-visible {
    outline: 2px solid Highlight;
    outline-offset: -2px;
  }
}
`;

export default function WindowControls({ onClose }: WindowControlsProps) {
  const [maximized, setMaximized] = useState(false);

  useEffect(() => {
    if (!inTauri()) return;
    const appWindow = getCurrentWindow();
    let alive = true;
    let unlisten: (() => void) | undefined;

    const syncMaximized = () => {
      void appWindow.isMaximized()
        .then((value) => {
          if (!alive) return;
          setMaximized(value);
          document.documentElement.dataset.windowMaximized = value ? "true" : "false";
        })
        .catch(() => undefined);
    };

    syncMaximized();
    void appWindow.onResized(syncMaximized)
      .then((stop) => { unlisten = stop; })
      .catch(() => undefined);
    return () => {
      alive = false;
      unlisten?.();
    };
  }, []);

  if (!inTauri()) return null;
  const appWindow = getCurrentWindow();

  return (
    <div className="window-controls" role="group" aria-label="窗口控制">
      <style>{WINDOW_CONTROLS_CSS}</style>
      <button
        type="button"
        className="window-control window-minimize"
        title="最小化"
        aria-label="最小化"
        onClick={() => { void appWindow.minimize().catch(() => undefined); }}
      >
        <MinimizeGlyph />
      </button>
      <button
        type="button"
        className="window-control window-maximize"
        title={maximized ? "还原" : "最大化"}
        aria-label={maximized ? "还原窗口" : "最大化窗口"}
        onClick={() => { void appWindow.toggleMaximize().catch(() => undefined); }}
      >
        {maximized ? <RestoreGlyph /> : <MaximizeGlyph />}
      </button>
      <button
        type="button"
        className="window-control window-close"
        title="关闭"
        aria-label="关闭窗口"
        onClick={onClose}
      >
        <CloseGlyph />
      </button>
    </div>
  );
}