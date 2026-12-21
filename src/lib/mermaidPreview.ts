import { $prose } from "@milkdown/kit/utils";
import { Plugin, PluginKey } from "@milkdown/kit/prose/state";
import type { EditorView } from "@milkdown/kit/prose/view";
import type { ThemeName } from "../types";
import { renderMermaidSvg } from "./mermaid";

interface DiagramRecord {
  dom: HTMLElement;
  host: HTMLElement;
  body: HTMLElement;
  source: string;
  theme: ThemeName;
  version: number;
  timer: number | null;
  observer: MutationObserver;
}

function currentTheme(): ThemeName {
  const value = document.documentElement.dataset.theme;
  return value === "night" || value === "sepia" ? value : "paper";
}

export const mermaidPreviewPlugin = $prose(() => new Plugin({
  key: new PluginKey("inkstone-mermaid-preview"),
  view(editorView) {
    const records = new Map<HTMLElement, DiagramRecord>();
    let disposed = false;

    const paint = async (record: DiagramRecord, version: number) => {
      if (disposed || version !== record.version) return;
      const source = record.source.trim();
      if (!source) {
        record.host.dataset.state = "empty";
        record.body.textContent = "在 Mermaid 代码块中编写图表，停顿后在这里预览。";
        return;
      }
      record.host.dataset.state = "loading";
      record.body.textContent = "正在渲染图表…";
      try {
        const svg = await renderMermaidSvg(source, record.theme);
        if (disposed || version !== record.version) return;
        record.body.innerHTML = svg;
        record.host.dataset.state = "ready";
      } catch (error) {
        if (disposed || version !== record.version) return;
        record.host.dataset.state = "error";
        const message = document.createElement("div");
        message.className = "mermaid-preview-error";
        message.textContent = "Mermaid 暂时无法渲染：" + String(error instanceof Error ? error.message : error).split("\n")[0].slice(0, 180);
        const hint = document.createElement("small");
        hint.textContent = "检查代码块语言是否为 mermaid，并确认语法正确；源码会原样保存。";
        record.body.replaceChildren(message, hint);
      }
    };

    const schedule = (record: DiagramRecord) => {
      if (record.timer !== null) window.clearTimeout(record.timer);
      const version = ++record.version;
      record.timer = window.setTimeout(() => {
        record.timer = null;
        void paint(record, version);
      }, 240);
    };

    const sync = (view: EditorView) => {
      if (disposed) return;
      const blocks = new Map<HTMLElement, string>();
      view.state.doc.descendants((node, pos) => {
        if (node.type.name !== "code_block") return;
        const language = String(node.attrs.language ?? "").trim().toLowerCase();
        if (language !== "mermaid") return;
        const candidate = view.nodeDOM(pos);
        if (!(candidate instanceof HTMLElement)) return;
        const block = candidate.matches(".milkdown-code-block") ? candidate : candidate.closest<HTMLElement>(".milkdown-code-block");
        if (block) blocks.set(block, node.textContent);
      });

      for (const [dom, record] of records) {
        if (!blocks.has(dom) || !dom.isConnected) {
          record.observer.disconnect();
          if (record.timer !== null) window.clearTimeout(record.timer);
          record.host.remove();
          records.delete(dom);
        }
      }

      const theme = currentTheme();
      for (const [dom, source] of blocks) {
        let record = records.get(dom);
        if (!record) {
          const host = document.createElement("div");
          host.className = "mermaid-preview";
          host.contentEditable = "false";
          host.setAttribute("aria-label", "Mermaid 图表预览");
          const label = document.createElement("div");
          label.className = "mermaid-preview-label";
          label.textContent = "Mermaid 预览";
          const body = document.createElement("div");
          body.className = "mermaid-preview-body";
          host.append(label, body);
          const created: DiagramRecord = {
            dom, host, body, source: "", theme: "paper", version: 0, timer: null,
            observer: new MutationObserver(() => {
              // Milkdown tears down its CodeMirror subtree off-screen. Reattach
              // the observer layer without touching the Markdown node.
              if (!created.host.isConnected && created.dom.isConnected && !disposed) created.dom.appendChild(created.host);
            })
          };
          created.observer.observe(dom, { childList: true });
          records.set(dom, created);
          record = created;
        }
        if (!record.host.isConnected) dom.appendChild(record.host);
        if (record.source !== source || record.theme !== theme) {
          record.source = source;
          record.theme = theme;
          schedule(record);
        }
      }
    };

    const themeObserver = new MutationObserver(() => {
      const theme = currentTheme();
      for (const record of records.values()) {
        if (record.theme !== theme) {
          record.theme = theme;
          schedule(record);
        }
      }
    });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    sync(editorView);

    return {
      update(view: EditorView) { sync(view); },
      destroy() {
        disposed = true;
        themeObserver.disconnect();
        for (const record of records.values()) {
          record.observer.disconnect();
          if (record.timer !== null) window.clearTimeout(record.timer);
          record.host.remove();
        }
        records.clear();
      }
    };
  }
}));
