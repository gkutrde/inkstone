import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef
} from "react";
import { EditorState, Compartment } from "@codemirror/state";
import type { Extension } from "@codemirror/state";
import {
  EditorView,
  keymap,
  placeholder as codePlaceholder,
  lineNumbers,
  highlightActiveLineGutter,
  highlightSpecialChars,
  drawSelection,
  dropCursor,
  rectangularSelection,
  crosshairCursor,
  highlightActiveLine
} from "@codemirror/view";
import {
  defaultKeymap,
  history,
  historyKeymap,
  indentWithTab,
  redo as historyRedo,
  undo as historyUndo
} from "@codemirror/commands";
import {
  foldGutter,
  indentOnInput,
  syntaxHighlighting,
  defaultHighlightStyle,
  bracketMatching,
  foldKeymap
} from "@codemirror/language";
import { markdown } from "@codemirror/lang-markdown";
import { highlightSelectionMatches, searchKeymap } from "@codemirror/search";
import { autocompletion, closeBrackets, closeBracketsKeymap, completionKeymap } from "@codemirror/autocomplete";
import { lintKeymap } from "@codemirror/lint";
import type { ThemeName } from "../types";
import { sourceCodeTheme } from "../lib/codeTheme";
import { markInputStart, sinceModeSwitch } from "../lib/editorMetrics";
import { codeEditingExtensions, codeLanguages } from "../lib/codeEditing";
import { findCaseInsensitiveRanges } from "../lib/textSearch";

/** Crisp vector chevron in its own fixed-width gutter column (never text glyph "⌄"/"›"). */
function foldMarkerDOM(open: boolean): HTMLElement {
  const el = document.createElement("span");
  el.className = "cm-fold-chevron";
  el.dataset.foldState = open ? "open" : "closed";
  el.title = open ? "Fold line" : "Unfold line";
  el.innerHTML =
    '<svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" ' +
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' +
    '<path d="M3.25 4.5L6 7.25 8.75 4.5"/></svg>';
  return el;
}

/**
 * Same extensions, order and keymaps as basicSetup (CodeMirror documents expanding it
 * to configure foldGutter), with only foldGutter's markerDOM customized.
 */
const sourceSetup: Extension = [
  lineNumbers(),
  highlightActiveLineGutter(),
  highlightSpecialChars(),
  history(),
  foldGutter({ markerDOM: foldMarkerDOM }),
  drawSelection(),
  dropCursor(),
  EditorState.allowMultipleSelections.of(true),
  indentOnInput(),
  syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
  bracketMatching(),
  closeBrackets(),
  autocompletion(),
  rectangularSelection(),
  crosshairCursor(),
  highlightActiveLine(),
  highlightSelectionMatches(),
  keymap.of([
    ...closeBracketsKeymap,
    ...defaultKeymap,
    ...searchKeymap,
    ...historyKeymap,
    ...foldKeymap,
    ...completionKeymap,
    ...lintKeymap
  ])
];

export interface SourceEditorHandle {
  getMarkdown: () => string | null;
  hasPendingChanges: () => boolean;
  replaceAll: (value: string) => void;
  undo: () => boolean;
  redo: () => boolean;
  findNext: (query: string, backwards?: boolean) => boolean;
  replaceCurrent: (query: string, replacement: string) => boolean;
  scrollToLine: (line: number) => void;
  focus: () => void;
  getSelection: () => string;
}

interface SourceEditorProps {
  initialMarkdown: string;
  theme: ThemeName;
  fontSize: number;
  onDocChanged: (docSize: number, sampleText?: string) => void;
  onReady?: () => void;
}

function sourceEditorTheme(fontSize: number, dark: boolean) {
  const selectionBg = dark
    ? "var(--source-selection-bg, rgba(157, 185, 213, 0.22))"
    : "var(--source-selection-bg, rgba(44, 91, 132, 0.18))";
  return EditorView.theme(
    {
      "&": {
        height: "100%",
        backgroundColor: "var(--bg-paper)",
        color: "var(--syntax-fg, var(--text-primary))",
        fontFamily: "var(--font-mono)",
        fontSize: fontSize + "px",
        lineHeight: "1.75"
      },
      ".cm-scroller": {
        fontFamily: "var(--font-mono)",
        fontSize: "inherit",
        lineHeight: "1.75",
        overflow: "auto"
      },
      ".cm-content": {
        padding: "48px 0 120px",
        fontFamily: "var(--font-mono)",
        fontSize: "inherit",
        lineHeight: "inherit",
        caretColor: "var(--accent)"
      },
      ".cm-line": {
        margin: "0",
        padding: "0 0 0 4px",
        minHeight: "1.75em",
        fontFamily: "var(--font-mono)",
        fontSize: "inherit",
        lineHeight: "inherit"
      },
      ".cm-gutters": {
        backgroundColor: "var(--bg-paper)",
        color: "var(--text-tertiary)",
        border: "none",
        fontFamily: "var(--font-mono)",
        fontSize: "inherit",
        lineHeight: "inherit"
      },
      ".cm-gutterElement": {
        backgroundColor: "transparent",
        fontFamily: "var(--font-mono)"
      },
      ".cm-lineNumbers .cm-gutterElement": {
        minWidth: "40px",
        padding: "0 10px 0 8px",
        textAlign: "right",
        color: "var(--text-tertiary)",
        fontSize: "0.84em"
      },
      ".cm-foldGutter": {
        width: "20px",
        minWidth: "20px"
      },
      ".cm-foldGutter .cm-gutterElement": {
        padding: "0",
        textAlign: "center",
        backgroundColor: "transparent"
      },
      ".cm-activeLine": { backgroundColor: "var(--bg-subtle)" },
      ".cm-activeLineGutter": {
        backgroundColor: "transparent",
        color: "var(--text-primary)",
        fontWeight: "600",
        boxShadow: "none"
      },
      ".cm-selectionBackground": { backgroundColor: selectionBg + " !important" },
      ".cm-content ::selection": { backgroundColor: selectionBg + " !important" },
      ".cm-cursor": { borderLeft: "2px solid var(--accent)", marginLeft: "-1px" },
      ".cm-dropCursor": { borderLeftColor: "var(--accent)" },
      ".cm-placeholder": { color: "var(--text-tertiary)", opacity: "0.72" },
      ".cm-tooltip": {
        backgroundColor: "var(--bg-popover)",
        color: "var(--text-primary)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "8px"
      },
      ".cm-panels": {
        backgroundColor: "var(--bg-popover)",
        color: "var(--text-primary)"
      }
    },
    { dark }
  );
}

function lightTheme(fontSize: number) {
  return sourceEditorTheme(fontSize, false);
}

function nightTheme(fontSize: number) {
  return sourceEditorTheme(fontSize, true);
}

const SourceEditor = forwardRef<SourceEditorHandle, SourceEditorProps>(function SourceEditor(
  { initialMarkdown, theme, fontSize, onDocChanged, onReady },
  ref
) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const themeCompartment = useRef(new Compartment());
  const onDocChangedRef = useRef(onDocChanged);
  const docChangedRef = useRef(false);
  const onReadyRef = useRef(onReady);
  onDocChangedRef.current = onDocChanged;
  onReadyRef.current = onReady;

  useEffect(() => {
    sinceModeSwitch("mode_switch_chunk_ready");
  }, []);

  useImperativeHandle(ref, () => ({
    getMarkdown: () => {
      const view = viewRef.current;
      if (!view) return null;
      docChangedRef.current = false;
      return view.state.doc.toString();
    },
    hasPendingChanges: () => docChangedRef.current,
    replaceAll: (value: string) => {
      const view = viewRef.current;
      if (!view) return;
      view.dispatch({
        changes: { from: 0, to: view.state.doc.length, insert: value }
      });
    },
    undo: () => {
      const view = viewRef.current;
      if (!view) return false;
      const applied = historyUndo(view);
      view.focus();
      return applied;
    },
    redo: () => {
      const view = viewRef.current;
      if (!view) return false;
      const applied = historyRedo(view);
      view.focus();
      return applied;
    },

    findNext: (query: string, backwards = false) => {
      const view = viewRef.current;
      if (!view || !query) return false;
      const matches = findCaseInsensitiveRanges(view.state.doc.toString(), query);
      if (!matches.length) return false;
      const selection = view.state.selection.main;
      const match = backwards
        ? [...matches].reverse().find((item) => item.from < selection.from) ?? matches[matches.length - 1]
        : matches.find((item) => item.from >= selection.to) ?? matches[0];
      view.dispatch({
        selection: { anchor: match.from, head: match.to },
        scrollIntoView: true
      });
      return true;
    },
    replaceCurrent: (query: string, replacement: string) => {
      const view = viewRef.current;
      if (!view || !query) return false;
      let { from, to } = view.state.selection.main;
      const selected = view.state.sliceDoc(from, to);
      const selectedMatches = findCaseInsensitiveRanges(selected, query);
      const selectionIsMatch = selectedMatches.length === 1
        && selectedMatches[0].from === 0
        && selectedMatches[0].to === selected.length;
      if (!selectionIsMatch) {
        const first = findCaseInsensitiveRanges(view.state.doc.toString(), query)[0];
        if (!first) return false;
        from = first.from;
        to = first.to;
      }
      view.dispatch({ changes: { from, to, insert: replacement } });
      return true;
    },
    scrollToLine: (line: number) => {
      const view = viewRef.current;
      if (!view) return;
      const target = view.state.doc.line(Math.max(1, Math.min(line, view.state.doc.lines)));
      view.dispatch({
        selection: { anchor: target.from },
        scrollIntoView: true
      });
      view.focus();
    },
    focus: () => viewRef.current?.focus(),
    getSelection: () => {
      const view = viewRef.current;
      if (!view) return "";
      const selection = view.state.selection.main;
      return view.state.sliceDoc(selection.from, selection.to);
    }
  }));

  useEffect(() => {
    if (!hostRef.current) return;
    const view = new EditorView({
      state: EditorState.create({
        doc: initialMarkdown,
        extensions: [
          sourceSetup,
          sourceCodeTheme,
          markdown({ codeLanguages }),
          ...codeEditingExtensions,
          EditorView.lineWrapping,
          codePlaceholder("直接用 Markdown 书写。"),
          themeCompartment.current.of(theme === "night" ? nightTheme(fontSize) : lightTheme(fontSize)),
          keymap.of([...defaultKeymap, ...historyKeymap, ...searchKeymap, indentWithTab]),
          EditorView.updateListener.of((update) => {
            if (!update.docChanged) return;
            docChangedRef.current = true;
            onDocChangedRef.current(
              update.state.doc.length,
              update.state.doc.sliceString(0, Math.min(4000, update.state.doc.length))
            );
          })
        ]
      }),
      parent: hostRef.current
    });
    viewRef.current = view;
    const markInput = () => markInputStart();
    hostRef.current?.addEventListener("keydown", markInput, true);
    hostRef.current?.addEventListener("beforeinput", markInput, true);
    onReadyRef.current?.();
    return () => {
      hostRef.current?.removeEventListener("keydown", markInput, true);
      hostRef.current?.removeEventListener("beforeinput", markInput, true);
      view.destroy();
      viewRef.current = null;
    };
  }, []);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    view.dispatch({
      effects: themeCompartment.current.reconfigure(
        theme === "night" ? nightTheme(fontSize) : lightTheme(fontSize)
      )
    });
  }, [theme, fontSize]);

  return <div className="source-editor-shell" ref={hostRef} />;
});

export default SourceEditor;
