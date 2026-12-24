import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState
} from "react";
import type { CSSProperties } from "react";
import { AlignCenter, AlignLeft, AlignRight, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Minus } from "./IosIcons";
import { CrepeBuilder } from "@milkdown/crepe/builder";
import { blockEdit } from "@milkdown/crepe/feature/block-edit";
import { codeMirror } from "@milkdown/crepe/feature/code-mirror";
import { cursor } from "@milkdown/crepe/feature/cursor";
import { imageBlock } from "@milkdown/crepe/feature/image-block";
import { linkTooltip } from "@milkdown/crepe/feature/link-tooltip";
import { listItem } from "@milkdown/crepe/feature/list-item";
import { placeholder } from "@milkdown/crepe/feature/placeholder";
import { table } from "@milkdown/crepe/feature/table";
import { toolbar } from "@milkdown/crepe/feature/toolbar";
import { codeTheme } from "../lib/codeTheme";
import { keepEditorLanguageMenusVisible } from "../lib/editorFloatingMenus";
import { codeEditingExtensions, codeLanguages } from "../lib/codeEditing";
import { isImeKeyEvent } from "../lib/keyboard";
import { findCaseInsensitiveRanges } from "../lib/textSearch";
import { latex as lazyLatex } from "../lib/lazyLatex";
import { editorViewCtx, remarkCtx, schemaCtx, serializerCtx } from "@milkdown/kit/core";
import { insertImageInputRule } from "@milkdown/kit/preset/commonmark";
import { TextSelection } from "@milkdown/kit/prose/state";
import { redo as historyRedo, undo as historyUndo } from "@milkdown/kit/prose/history";
import type { EditorView } from "@milkdown/kit/prose/view";
import { getHTML, replaceAll } from "@milkdown/kit/utils";
import { convertFileSrc, invoke } from "@tauri-apps/api/core";
import "@milkdown/crepe/theme/common/style.css";
import "@milkdown/crepe/theme/classic.css";
import { documentAssetPath, markdownAssetPath } from "../lib/path";
import { restoreFrontmatter, splitFrontmatter } from "../lib/frontmatter";
import { saveImage, openExternalUrl } from "../lib/api";
import { inkstoneImageBlockSchema, syncImageAltText } from "../lib/imageBlockSchema";
import { definitionSchema, imageReferenceSchema, installReferencePreservingRemark, linkReferenceSchema, syncReferenceDocument } from "../lib/referenceSchema";
import { createMarkdownSnapshotCache } from "../lib/markdownSnapshot";
import { tableSoftBreakRemark } from "../lib/tableSoftBreak";
import { mermaidPreviewPlugin } from "../lib/mermaidPreview";
import { autolinkInputRule, bareUrlInputRule, configureDoubleTildeOnly, enforceDoubleTildeInputRule, linkInputRule } from "../lib/markdownRules";
import {
  getTableColumnAlignment,
  getTableContext,
  deleteTableTarget,
  handleTableKeyDown,
  insertTableDirection,
  setTableColumnAlignment,
  type TableAlignment,
  type TableDeleteTarget,
  type TableInsertDirection
} from "../lib/tableEditing";
import {
  markInputStart,
  markTransaction,
  metricsEnabled,
  record,
  registerSerializeProbe,
  sinceInput,
  sinceModeSwitch,
  sinceTransaction,
  timeSync
} from "../lib/editorMetrics";

export interface RichEditorHandle {
  getHtml: () => string;
  /** Serializes the live document on demand; explicit flushes may include settled IME text. */
  getMarkdown: (allowComposing?: boolean) => string | null;
  /** The Markdown this instance was mounted with (used to detect stale peers). */
  getInitialMarkdown: () => string;
  /** True when the live doc differs from the last getMarkdown() result. */
  hasPendingChanges: () => boolean;
  replaceContent: (markdown: string, resetHistory?: boolean) => void;
  undo: () => boolean;
  redo: () => boolean;
  countMatches: (query: string) => number;
  replaceAllVisible: (query: string, replacement: string) => number;
  replaceCurrentVisible: (query: string, replacement: string) => boolean;
  findNext: (query: string, backwards?: boolean) => boolean;
  focus: () => void;
  scrollToHeading: (index: number) => boolean;
}

interface TableBarState {
  top: number;
  left: number;
  canInsertRowBefore: boolean;
  deleteRowDisabledReason: string | null;
  deleteColumnDisabledReason: string | null;
  alignment: TableAlignment;
}

interface RichEditorProps {
  initialMarkdown: string;
  workspace: string | null;
  documentPath: string | null;
  onChange: (markdown: string) => void;
  /** Fired after a document change settles; carries size and a costing sample. */
  onDocChanged?: (docSize: number, sampleText?: string) => void;
  onReady?: () => void;
  onUseSource?: () => void;
  /** Read-only mode: keeps rich rendering and text selection, blocks all edits. */
  readOnly?: boolean;
}

async function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

interface TextMatch { from: number; to: number }

function findTextMatches(view: EditorView, query: string): TextMatch[] {
  if (!query) return [];
  const segments: { docPos: number; searchPos: number; length: number }[] = [];
  let searchable = "";
  view.state.doc.descendants((node, pos) => {
    if (!node.isText) return;
    const value = node.text ?? "";
    const previous = segments[segments.length - 1];
    const contiguous = previous && previous.docPos + previous.length === pos;
    if (!contiguous) searchable += "\u0000";
    segments.push({ docPos: pos, searchPos: searchable.length, length: value.length });
    searchable += value;
  });
  const matches: TextMatch[] = [];
  // Match against the original UTF-16 text. Lowercasing can change string
  // length (for example İ -> i + combining dot), so lowered indices are not
  // valid ProseMirror positions or slice offsets.
  for (const { from, to } of findCaseInsensitiveRanges(searchable, query)) {
    const first = segments.find((segment) => from >= segment.searchPos && from < segment.searchPos + segment.length);
    const last = segments.find((segment) => to - 1 >= segment.searchPos && to - 1 < segment.searchPos + segment.length);
    if (first && last) {
      matches.push({
        from: first.docPos + from - first.searchPos,
        to: last.docPos + to - last.searchPos
      });
    }
  }
  return matches;
}

const RichEditor = forwardRef<RichEditorHandle, RichEditorProps>(function RichEditor(
  { initialMarkdown, workspace, documentPath, onChange, onDocChanged, onReady, onUseSource, readOnly = false },
  ref
) {
  const rootRef = useRef<HTMLDivElement>(null);
  const crepeRef = useRef<CrepeBuilder | null>(null);
  const readyRef = useRef(false);
  const readOnlyRef = useRef(readOnly);
  const userInteractedRef = useRef(false);
  const composingRef = useRef(false);
  // Set on every doc-changing transaction, cleared only by a successful
  // getMarkdown(). This is the exact "is there unsaved editor state?" signal;
  // the 200 ms debounce notification is too late for a switch/close race.
  const docChangedSinceSnapshotRef = useRef(false);
  const snapshotCacheRef = useRef(createMarkdownSnapshotCache());
  const initialMarkdownRef = useRef(initialMarkdown);
  const initialPartsRef = useRef(splitFrontmatter(initialMarkdown));
  const frontmatterRef = useRef(initialPartsRef.current.prefix);
  const [frontmatterKind, setFrontmatterKind] = useState(initialPartsRef.current.kind);
  const onReadyRef = useRef(onReady);
  const onChangeRef = useRef(onChange);
  const onDocChangedRef = useRef(onDocChanged);
  const workspaceRef = useRef(workspace);
  const documentPathRef = useRef(documentPath);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [tableBar, setTableBar] = useState<TableBarState | null>(null);
  const [tableHint, setTableHint] = useState<string | null>(null);
  const tableBarRef = useRef<HTMLDivElement>(null);
  const liveViewRef = useRef<EditorView | null>(null);
  const refreshTableBarRef = useRef<() => void>(() => undefined);
  const commitTableBar = (next: TableBarState | null) => {
    setTableBar((current) => current === next || (current && next &&
      current.top === next.top && current.left === next.left &&
      current.canInsertRowBefore === next.canInsertRowBefore &&
      current.alignment === next.alignment) ? current : next);
  };

  useEffect(() => {
    sinceModeSwitch("mode_switch_chunk_ready");
  }, []);

  useEffect(() => {
    readOnlyRef.current = readOnly;
    const crepe = crepeRef.current;
    if (!crepe) return;
    crepe.setReadonly(readOnly);
    if (readOnly) {
      setTableBar(null);
      setTableHint(null);
    }
  }, [readOnly]);

  onChangeRef.current = onChange;
  onDocChangedRef.current = onDocChanged;
  onReadyRef.current = onReady;
  workspaceRef.current = workspace;
  documentPathRef.current = documentPath;
  readOnlyRef.current = readOnly;

  useImperativeHandle(ref, () => ({
    getHtml: () => {
      if (!crepeRef.current) return "";
      return crepeRef.current.editor.action(getHTML());
    },
    getInitialMarkdown: () => initialMarkdownRef.current,
    hasPendingChanges: () => docChangedSinceSnapshotRef.current,
    getMarkdown: (allowComposing = false) => {
      // Never hand back "" for a failed read: callers use null to mean
      // "keep whatever snapshot you already have".
      if (!crepeRef.current || !readyRef.current) return null;
      // A half-converted IME composition must never reach disk or an export.
      if (composingRef.current && !allowComposing) return null;
      try {
        const markdown = crepeRef.current.editor.action((ctx) =>
          snapshotCacheRef.current.serialize(ctx.get(schemaCtx), ctx.get(remarkCtx), ctx.get(editorViewCtx).state.doc)
        );
        docChangedSinceSnapshotRef.current = false;
        return restoreFrontmatter(frontmatterRef.current, markdown);
      } catch {
        return null;
      }
    },
    replaceContent: (markdown: string, resetHistory = true) => {
      if (!crepeRef.current) return;
      const parts = splitFrontmatter(markdown);
      frontmatterRef.current = parts.prefix;
      setFrontmatterKind(parts.kind);
      userInteractedRef.current = true;
      // Only cross-editor rebuilds reset history. User edits stay one undoable step.
      crepeRef.current.editor.action(replaceAll(parts.body, resetHistory));
      docChangedSinceSnapshotRef.current = !resetHistory;
      onChangeRef.current(markdown);
    },
    undo: () => {
      const view = liveViewRef.current;
      if (!view || readOnlyRef.current) return false;
      userInteractedRef.current = true;
      const applied = historyUndo(view.state, view.dispatch);
      if (applied) refreshTableBarRef.current();
      view.focus();
      return applied;
    },
    redo: () => {
      const view = liveViewRef.current;
      if (!view || readOnlyRef.current) return false;
      userInteractedRef.current = true;
      const applied = historyRedo(view.state, view.dispatch);
      if (applied) refreshTableBarRef.current();
      view.focus();
      return applied;
    },
    countMatches: (query: string) => {
      const view = liveViewRef.current;
      return view ? findTextMatches(view, query).length : 0;
    },
    replaceAllVisible: (query: string, replacement: string) => {
      const view = liveViewRef.current;
      if (!view || readOnlyRef.current || !query || composingRef.current) return 0;
      const matches = findTextMatches(view, query);
      if (!matches.length) return 0;
      const tr = view.state.tr;
      for (let index = matches.length - 1; index >= 0; index -= 1) {
        const match = matches[index];
        tr.insertText(replacement, match.from, match.to);
      }
      userInteractedRef.current = true;
      view.dispatch(tr.scrollIntoView());
      return matches.length;
    },
    replaceCurrentVisible: (query: string, replacement: string) => {
      const view = liveViewRef.current;
      if (!view || readOnlyRef.current || !query || composingRef.current) return false;
      const matches = findTextMatches(view, query);
      if (!matches.length) return false;
      const selection = view.state.selection;
      const match = matches.find((item) => item.from === selection.from && item.to === selection.to) ?? matches[0];
      userInteractedRef.current = true;
      view.dispatch(view.state.tr.insertText(replacement, match.from, match.to).scrollIntoView());
      return true;
    },
    findNext: (query: string, backwards = false) => {
      const view = liveViewRef.current;
      if (!view || !query) return false;
      const matches = findTextMatches(view, query);
      if (!matches.length) return false;
      const selection = view.state.selection;
      const match = backwards
        ? [...matches].reverse().find((item) => item.from < selection.from) ?? matches[matches.length - 1]
        : matches.find((item) => item.from >= selection.to) ?? matches[0];
      view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, match.from, match.to)).scrollIntoView());
      return true;
    },
    focus: () => {
      const view = rootRef.current?.querySelector(".ProseMirror") as HTMLElement | null;
      view?.focus();
    },
    scrollToHeading: (index: number) => {
      const headings = rootRef.current?.querySelectorAll(
        ".milkdown h1, .milkdown h2, .milkdown h3, .milkdown h4, .milkdown h5, .milkdown h6"
      );
      const target = headings?.[index] as HTMLElement | undefined;
      if (!target) return false;
      target.scrollIntoView({ behavior: "smooth", block: "start" });
      return true;
    }
  }));

  useEffect(() => {
    const attachProbes = (crepe: CrepeBuilder) => {
      // Track doc changes synchronously for the flush decision; metrics are
      // optional on top of that.
      const view = crepe.editor.action((ctx) => ctx.get(editorViewCtx));
      liveView = view;
      liveViewRef.current = view;
      const originalDispatch = view.dispatch.bind(view);
      view.dispatch = (transaction) => {
        if (transaction.getMeta("inkstoneReferenceSync")) return originalDispatch(transaction);
        if (transaction.docChanged) docChangedSinceSnapshotRef.current = true;
        markTransaction();
        try {
          const result = originalDispatch(transaction);
          syncReferenceDocument(view);
          scheduleTableBar();
          return result;
        } catch (error) {
          // Crepe's table NodeView schedules a selection-only transaction from a
          // captured state in the next frame. If an undo lands first, that stale
          // selection transaction would otherwise surface as a runtime error.
          if (error instanceof RangeError && error.message.includes("mismatched transaction")) {
            scheduleTableBar();
            return;
          }
          throw error;
        }
      };
      syncReferenceDocument(view);
      if (!metricsEnabled) return;
      registerSerializeProbe(() => {
        let full = "";
        timeSync(
          "markdown_serialize",
          () => {
            full = crepe.editor.action((ctx) => ctx.get(serializerCtx)(ctx.get(editorViewCtx).state.doc));
          },
          { docSize: view.state.doc.content.size }
        );
        const incremental = timeSync(
          "markdown_incremental",
          () => crepe.editor.action((ctx) =>
            snapshotCacheRef.current.serialize(ctx.get(schemaCtx), ctx.get(remarkCtx), ctx.get(editorViewCtx).state.doc)
          ),
          { docSize: view.state.doc.content.size }
        );
        record("snapshot_parity_mismatch", full === incremental ? 0 : 1, { docSize: view.state.doc.content.size });
      });
    };

    if (!rootRef.current) return;
    let disposed = false;
    const root = rootRef.current;
    root.innerHTML = "";
    setLoading(true);
    setError(null);
    let liveView: EditorView | null = null;
    let imageAltObserver: MutationObserver | null = null;
    let releaseLanguageMenus: (() => void) | null = null;
    let tableFrame = 0;
    let tableHintTimer = 0;
    let prewarmTimer = 0;
    let prewarmIdleId: number | null = null;
    const schedulePrewarm = () => {
      const run = () => {
        prewarmIdleId = null;
        prewarmTimer = 0;
        if (disposed) return;
        const done = crepe.editor.action((ctx) =>
          snapshotCacheRef.current.prewarm(ctx.get(schemaCtx), ctx.get(remarkCtx), ctx.get(editorViewCtx).state.doc, 4)
        );
        if (!done) schedulePrewarm();
      };
      const requestIdle = window.requestIdleCallback;
      if (requestIdle) prewarmIdleId = requestIdle(run, { timeout: 120 });
      else prewarmTimer = window.setTimeout(run, 16);
    };

    const showTableHint = (message: string) => {
      setTableHint(message);
      if (tableHintTimer) window.clearTimeout(tableHintTimer);
      tableHintTimer = window.setTimeout(() => setTableHint(null), 4200);
    };

    const updateTableBar = () => {
      if (!liveView) {
        commitTableBar(null);
        return;
      }
      const context = getTableContext(liveView.state);
      if (!context) {
        commitTableBar(null);
        return;
      }
      try {
        const node = liveView.nodeDOM(context.cell.pos);
        const cellElement = node instanceof HTMLElement
          ? node.matches("td, th") ? node : node.closest("td, th")
          : null;
        const tableElement = cellElement?.closest(".milkdown-table-block") as HTMLElement | null;
        if (!cellElement || !tableElement) {
          commitTableBar(null);
          return;
        }
        tableElement.querySelectorAll<HTMLButtonElement>('[data-role="row-drag-handle"] .button-group button').forEach((button) => {
          const locked = context.rowIndex === 0;
          button.disabled = locked;
          button.title = locked ? "表头不可删除；可清空文字或删除整表" : "删除当前行";
          button.setAttribute("aria-label", button.title);
        });
        const tableRect = tableElement.getBoundingClientRect();
        const toolbarHeight = 34;
        const toolbarWidth = 470;
        const minTop = Number.parseFloat(getComputedStyle(root).getPropertyValue("--h-chrome")) + 10 || 148;
        let top = tableRect.top - toolbarHeight - 10;
        if (top < minTop) top = tableRect.bottom + 10;
        top = Math.max(8, Math.min(top, window.innerHeight - toolbarHeight - 8));
        const left = Math.max(
          8,
          Math.min(tableRect.left + tableRect.width / 2 - toolbarWidth / 2, window.innerWidth - toolbarWidth - 8)
        );
        commitTableBar({
          top,
          left,
          canInsertRowBefore: context.rowIndex > 0,
          deleteRowDisabledReason: context.rowIndex === 0
            ? "表头行不能删除"
            : context.rowCount <= 2
              ? "至少保留一行数据"
              : null,
          deleteColumnDisabledReason: context.colCount <= 1 ? "至少保留一列" : null,
          alignment: getTableColumnAlignment(context)
        });
      } catch {
        commitTableBar(null);
      }
    };

    const scheduleTableBar = () => {
      if (tableFrame) window.cancelAnimationFrame(tableFrame);
      tableFrame = window.requestAnimationFrame(() => {
        tableFrame = 0;
        updateTableBar();
      });
    };
    refreshTableBarRef.current = scheduleTableBar;

    const uploadImage = async (file: File): Promise<string> => {
      const activeWorkspace = workspaceRef.current;
      if (!activeWorkspace) return fileToDataUrl(file);
      const bytes = Array.from(new Uint8Array(await file.arrayBuffer()));
      const saved = await saveImage(activeWorkspace, file.name, bytes);
      return markdownAssetPath(documentPathRef.current, activeWorkspace, saved);
    };

    const proxyImage = (url: string): string => {
      if (!url) return url;
      if (/^(https?:|data:|blob:|asset:|file:)/i.test(url)) return url;
      const activeWorkspace = workspaceRef.current;
      if (!activeWorkspace) return url;
      return convertFileSrc(documentAssetPath(documentPathRef.current, activeWorkspace, url));
    };

    installReferencePreservingRemark();
    const crepe = new CrepeBuilder({
      root,
      defaultValue: initialPartsRef.current.body
    })
      .addFeature(cursor)
      .addFeature(listItem)
      .addFeature(linkTooltip)
      .addFeature(imageBlock, {
        onUpload: uploadImage,
        blockOnUpload: uploadImage,
        inlineOnUpload: uploadImage,
        proxyDomURL: proxyImage
      })
      .addFeature(blockEdit)
      .addFeature(placeholder, {
        text: "从这里开始写。输入 / 可以打开块菜单。",
        mode: "doc"
      })
      .addFeature(toolbar)
      .addFeature(codeMirror, {
        theme: codeTheme,
        languages: codeLanguages,
        extensions: codeEditingExtensions
      })
      .addFeature(table)
      .addFeature(lazyLatex);
    crepe.editor.config(configureDoubleTildeOnly);
    // Register after Crepe's image feature so the compatible schema takes precedence.
    crepe.editor.use(inkstoneImageBlockSchema);
    crepe.editor.use(linkReferenceSchema);
    crepe.editor.use(imageReferenceSchema);
    crepe.editor.use(definitionSchema);
    crepe.editor.use(tableSoftBreakRemark);
    crepe.editor.use(mermaidPreviewPlugin);
    // Typora-style immediate rendering for CommonMark links, images and autolinks.
    crepe.editor.use(linkInputRule);
    crepe.editor.use(autolinkInputRule);
    crepe.editor.use(bareUrlInputRule);
    crepe.editor.use(insertImageInputRule);

    const markInteraction = () => {
      userInteractedRef.current = true;
    };
    const onCompositionStart = () => {
      composingRef.current = true;
    };
    const onCompositionEnd = () => {
      composingRef.current = false;
      window.setTimeout(() => {
        const editor = crepeRef.current;
        if (!editor) return;
        try {
          const doc = editor.editor.action((ctx) => ctx.get(editorViewCtx).state.doc);
          const sample = doc.textBetween(0, Math.min(doc.content.size, 4000), "\n", "\n");
          onDocChangedRef.current?.(doc.content.size, sample);
        } catch {
          /* editor tore down between compositionend and the timer */
        }
      }, 0);
    };
    root.addEventListener("pointerdown", markInteraction);
    root.addEventListener("keydown", markInteraction);
    root.addEventListener("beforeinput", markInteraction);
    // Capture phase so the timestamp is taken before ProseMirror handles input.
    root.addEventListener("keydown", markInputStart, true);
    root.addEventListener("beforeinput", markInputStart, true);
    root.addEventListener("compositionstart", onCompositionStart, true);
    root.addEventListener("compositionend", onCompositionEnd, true);

    const focusTableBar = () => {
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          tableBarRef.current?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus();
        });
      });
    };

    const onTableKeyDown = (event: KeyboardEvent) => {
      if (readOnlyRef.current) {
        // Block ProseMirror history keymaps in capture phase; selection, copy,
        // find and Ctrl+Alt+R must keep working in reading mode.
        const mod = event.ctrlKey || event.metaKey;
        if (mod && !event.altKey) {
          const key = event.key.toLowerCase();
          if (key === "z" || key === "y") {
            event.preventDefault();
            event.stopPropagation();
          }
        }
        return;
      }
      if (!liveView || !readyRef.current) return;
      const isMenuKey = (event.key === "F10" && event.shiftKey) || event.key === "ContextMenu";
      if (isMenuKey) {
        if (!getTableContext(liveView.state)) return;
        event.preventDefault();
        event.stopPropagation();
        scheduleTableBar();
        focusTableBar();
        return;
      }
      if (handleTableKeyDown(liveView, event, showTableHint)) {
        event.preventDefault();
        event.stopPropagation();
        scheduleTableBar();
      }
    };
    const onSelectionChange = () => {
      if (liveView) scheduleTableBar();
    };
    const onDocumentPointerDown = (event: PointerEvent) => {
      const target = event.target;
      if (target instanceof Element && target.closest(".rich-editor-shell")) return;
      commitTableBar(null);
    };
    const viewport = root.closest(".editor-viewport");
    root.addEventListener("keydown", onTableKeyDown, true);
    // Prevent DOM-level input, paste and file/image drop before Crepe/PM handlers run.
    const blockReadOnlyDomEdit = (event: Event) => {
      if (!readOnlyRef.current || !event.cancelable) return;
      event.preventDefault();
      event.stopPropagation();
    };
    root.addEventListener("beforeinput", blockReadOnlyDomEdit, true);
    root.addEventListener("paste", blockReadOnlyDomEdit, true);
    root.addEventListener("drop", blockReadOnlyDomEdit, true);
    root.addEventListener("dragover", blockReadOnlyDomEdit, true);
    // With contenteditable=false, ProseMirror no longer blocks native anchor
    // navigation; never let a link click replace the app's own webview page.
    const onReadOnlyLinkClick = (event: MouseEvent) => {
      if (!readOnlyRef.current) return;
      const anchor = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>("a[href]") : null;
      if (!anchor) return;
      event.preventDefault();
      event.stopPropagation();
      const rawHref = (anchor.getAttribute("href") || "").trim();
      if (!/^https?:\/\//i.test(rawHref)) return;
      void openExternalUrl(rawHref).then((opened) => {
        if (!opened && !("__TAURI_INTERNALS__" in window)) {
          window.open(rawHref, "_blank", "noopener,noreferrer");
        }
      });
    };
    root.addEventListener("click", onReadOnlyLinkClick, true);
    document.addEventListener("selectionchange", onSelectionChange);
    document.addEventListener("pointerdown", onDocumentPointerDown, true);
    viewport?.addEventListener("scroll", scheduleTableBar, { passive: true });
    window.addEventListener("resize", scheduleTableBar);

    crepe.on((listener) => {
      // Deliberately NOT markdownUpdated: that listener makes Milkdown serialize
      // the whole document (300+ ms at 1 MB) on every debounce tick. We only
      // need to know that the doc changed; the snapshot is produced on demand.
      listener.updated((_ctx, doc) => {
        sinceInput("input_to_editor_notify", 1500);
        sinceTransaction("transaction_to_editor_notify");
        if (!readyRef.current || !userInteractedRef.current) return;
        // During an IME composition ProseMirror may expose provisional text;
        // snapshotting it would persist half-converted pinyin. compositionend
        // publishes the settled document instead.
        if (composingRef.current) return;
        const sample = doc.textBetween(0, Math.min(doc.content.size, 4000), "\n", "\n");
        onDocChangedRef.current?.(doc.content.size, sample);
      });
    });

    crepeRef.current = crepe;
    crepe.setReadonly(readOnlyRef.current);
    crepe
      .create()
      .then(() => {
        if (disposed) return;
        crepe.editor.action((ctx) => enforceDoubleTildeInputRule(ctx));
        attachProbes(crepe);
        crepe.setReadonly(readOnlyRef.current);
        readyRef.current = true;
        imageAltObserver = new MutationObserver((mutations) => {
          const imageChanged = mutations.some((mutation) =>
            [...mutation.addedNodes, ...mutation.removedNodes].some((node) =>
              node instanceof HTMLElement && (node.matches('img[data-type="image-block"]') || node.querySelector('img[data-type="image-block"]'))
            )
          );
          if (imageChanged && liveView) syncImageAltText(liveView);
        });
        imageAltObserver.observe(root, { childList: true, subtree: true });
        releaseLanguageMenus = keepEditorLanguageMenusVisible(root);
        if (liveView) syncImageAltText(liveView);
        setLoading(false);
        schedulePrewarm();
        scheduleTableBar();
        onReadyRef.current?.();
      })
      .catch((reason: unknown) => {
        if (disposed) return;
        setLoading(false);
        setError(reason instanceof Error ? reason.message : String(reason));
      });

    return () => {
      disposed = true;
      readyRef.current = false;
      userInteractedRef.current = false;
      liveViewRef.current = null;
      crepeRef.current = null;
      root.removeEventListener("pointerdown", markInteraction);
      root.removeEventListener("keydown", markInteraction);
      root.removeEventListener("beforeinput", markInteraction);
      root.removeEventListener("keydown", markInputStart, true);
      root.removeEventListener("beforeinput", markInputStart, true);
      root.removeEventListener("compositionstart", onCompositionStart, true);
      root.removeEventListener("compositionend", onCompositionEnd, true);
      root.removeEventListener("keydown", onTableKeyDown, true);
      root.removeEventListener("beforeinput", blockReadOnlyDomEdit, true);
      root.removeEventListener("paste", blockReadOnlyDomEdit, true);
      root.removeEventListener("drop", blockReadOnlyDomEdit, true);
      root.removeEventListener("dragover", blockReadOnlyDomEdit, true);
      root.removeEventListener("click", onReadOnlyLinkClick, true);
      document.removeEventListener("selectionchange", onSelectionChange);
      document.removeEventListener("pointerdown", onDocumentPointerDown, true);
      viewport?.removeEventListener("scroll", scheduleTableBar);
      window.removeEventListener("resize", scheduleTableBar);
      if (tableFrame) window.cancelAnimationFrame(tableFrame);
      if (tableHintTimer) window.clearTimeout(tableHintTimer);
      if (prewarmTimer) window.clearTimeout(prewarmTimer);
      if (prewarmIdleId !== null) window.cancelIdleCallback(prewarmIdleId);
      snapshotCacheRef.current = createMarkdownSnapshotCache();
      imageAltObserver?.disconnect();
      imageAltObserver = null;
      releaseLanguageMenus?.();
      releaseLanguageMenus = null;
      refreshTableBarRef.current = () => undefined;
      commitTableBar(null);
      setTableHint(null);
      registerSerializeProbe(null);
      void crepe.destroy();
    };
  }, [attempt]);

  const applyTableDirection = (direction: TableInsertDirection) => {
    const editor = crepeRef.current;
    if (!editor || readOnlyRef.current) return;
    const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
    insertTableDirection(view, direction);
    refreshTableBarRef.current();
  };

  const applyTableDelete = (target: TableDeleteTarget) => {
    const editor = crepeRef.current;
    if (!editor || readOnlyRef.current) return;
    const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
    deleteTableTarget(view, target);
    refreshTableBarRef.current();
  };

  const applyTableAlignment = (alignment: TableAlignment) => {
    const editor = crepeRef.current;
    if (!editor || readOnlyRef.current) return;
    const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
    setTableColumnAlignment(view, alignment);
    refreshTableBarRef.current();
  };

  const closeTableBar = (focusEditor = true) => {
    commitTableBar(null);
    if (!focusEditor) return;
    const editor = crepeRef.current;
    if (!editor) return;
    const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
    window.requestAnimationFrame(() => view.focus());
  };

  return (
    <div className={"rich-editor-shell" + (readOnly ? " is-readonly" : "")}>
      {frontmatterKind && (
        <div className="frontmatter-note" role="note">
          <span>{frontmatterKind} 前言已原样保留，富文本模式不会改写元数据。</span>
          {onUseSource && <button type="button" onClick={onUseSource}>{readOnly ? "在源码中查看" : "在源码中编辑"}</button>}
        </div>
      )}
      <div ref={rootRef} className="rich-editor-root" />
      {tableHint && !readOnly && (
        <div className="table-input-hint" role="status" aria-live="polite">
          {tableHint}
        </div>
      )}
      {tableBar && !readOnly && (
        <div
          ref={tableBarRef}
          className="table-quickbar"
          style={{ top: tableBar.top, left: tableBar.left } as CSSProperties}
          role="toolbar"
          aria-label="表格行列与对齐操作"
          aria-keyshortcuts="Shift+F10"
          onKeyDown={(event) => {
            if (isImeKeyEvent(event)) return;
            if (event.key !== "Escape") return;
            event.preventDefault();
            event.stopPropagation();
            closeTableBar();
          }}
        >
          <button
            type="button"
            className="table-quickbar-button"
            title={tableBar.canInsertRowBefore ? "在上方插入行" : "表头不能在表格上方插入行"}
            aria-label="在上方插入行"
            disabled={!tableBar.canInsertRowBefore}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDirection("row-before")}
          >
            <ArrowUp size={13} />
            <span>行</span>
          </button>
          <button
            type="button"
            className="table-quickbar-button"
            title="在下方插入行"
            aria-label="在下方插入行"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDirection("row-after")}
          >
            <ArrowDown size={13} />
            <span>行</span>
          </button>
          <span className="table-quickbar-separator" aria-hidden="true" />
          <button
            type="button"
            className="table-quickbar-button"
            title="在左侧插入列"
            aria-label="在左侧插入列"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDirection("col-before")}
          >
            <ArrowLeft size={13} />
            <span>列</span>
          </button>
          <button
            type="button"
            className="table-quickbar-button"
            title="在右侧插入列"
            aria-label="在右侧插入列"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDirection("col-after")}
          >
            <ArrowRight size={13} />
            <span>列</span>
          </button>
          <span className="table-quickbar-separator" aria-hidden="true" />
          <button
            type="button"
            className="table-quickbar-button"
            title={tableBar.deleteRowDisabledReason ?? "删除当前行"}
            aria-label="删除当前行"
            disabled={tableBar.deleteRowDisabledReason !== null}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDelete("row")}
          >
            <Minus size={13} />
            <span>行</span>
          </button>
          <button
            type="button"
            className="table-quickbar-button"
            title={tableBar.deleteColumnDisabledReason ?? "删除当前列"}
            aria-label="删除当前列"
            disabled={tableBar.deleteColumnDisabledReason !== null}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableDelete("column")}
          >
            <Minus size={13} />
            <span>列</span>
          </button>
          <span className="table-quickbar-separator" aria-hidden="true" />
          <button
            type="button"
            className="table-quickbar-button table-quickbar-align"
            title="当前列居左"
            aria-label="当前列居左"
            aria-pressed={tableBar.alignment === "left"}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableAlignment("left")}
          >
            <AlignLeft size={13} />
            <span>左</span>
          </button>
          <button
            type="button"
            className="table-quickbar-button table-quickbar-align"
            title="当前列居中"
            aria-label="当前列居中"
            aria-pressed={tableBar.alignment === "center"}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableAlignment("center")}
          >
            <AlignCenter size={13} />
            <span>中</span>
          </button>
          <button
            type="button"
            className="table-quickbar-button table-quickbar-align"
            title="当前列居右"
            aria-label="当前列居右"
            aria-pressed={tableBar.alignment === "right"}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applyTableAlignment("right")}
          >
            <AlignRight size={13} />
            <span>右</span>
          </button>
        </div>
      )}
      {loading && <div className="editor-loading">正在铺开纸面…</div>}
      {error && (
        <div className="editor-error" role="alert">
          <div className="editor-error-content">
            <h3>编辑器初始化失败</h3>
            <p>{error}</p>
            <div className="editor-error-actions">
              <button className="text-button" onClick={() => setAttempt((value) => value + 1)}>重试</button>
              {onUseSource && <button className="primary-button" onClick={onUseSource}>使用源码模式</button>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
});

export default RichEditor;
