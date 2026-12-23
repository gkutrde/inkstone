import { marked } from "marked";
import type { Token } from "marked";
import DOMPurify from "dompurify";
import type { ThemeName } from "../types";
import { dirName } from "./path";
import { renderMermaidSvg } from "./mermaid";
import { splitInlineMath } from "./mathSyntax";
import katex from "katex";

interface Palette {
  background: string;
  ink: string;
  muted: string;
  rule: string;
  accent: string;
}

const palettes: Record<ThemeName, Palette> = {
  paper: { background: "#ffffff", ink: "#293e57", muted: "#536b86", rule: "#d7e3f0", accent: "#255ca9" },
  sepia: { background: "#f2e7cf", ink: "#3e3424", muted: "#88745b", rule: "#d8c5a3", accent: "#9b452f" },
  night: { background: "#11231e", ink: "#cbd8d0", muted: "#8ca399", rule: "#29483e", accent: "#8ce8c7" }
};

const SANITIZE_TAGS = ["script", "iframe", "object", "embed", "form"];

function sanitizeRendered(rendered: string, allowSvg: boolean): string {
  return DOMPurify.sanitize(rendered, {
    USE_PROFILES: allowSvg ? { html: true, svg: true, svgFilters: true, mathMl: true } : { html: true, mathMl: true },
    FORBID_TAGS: allowSvg ? [...SANITIZE_TAGS, "foreignObject"] : SANITIZE_TAGS
  });
}

export function markdownToHtml(markdown: string): string {
  const rendered = marked.parse(markdown, { gfm: true, breaks: false }) as string;
  return sanitizeRendered(rendered, false);
}

interface LooseCell {
  text?: string;
  tokens?: Token[];
}

interface LooseToken {
  type: string;
  lang?: string;
  text?: string;
  tokens?: Token[];
  items?: { tokens?: Token[] }[];
  header?: LooseCell[];
  rows?: LooseCell[][];
}

function isMermaidCode(token: LooseToken): boolean {
  return token.type === "code" && /^mermaid(?:\s|$)/i.test(String(token.lang ?? "").trim());
}

/** Inspect the lexer tree, including Mermaid fences nested in quotes/lists/tables. */
function containsMermaid(tokens: Token[]): boolean {
  return tokens.some((token) => {
    const loose = token as unknown as LooseToken;
    if (isMermaidCode(loose)) return true;
    if (Array.isArray(loose.tokens) && containsMermaid(loose.tokens)) return true;
    if (Array.isArray(loose.items) && loose.items.some((item) => Array.isArray(item.tokens) && containsMermaid(item.tokens))) return true;
    if (Array.isArray(loose.header) && loose.header.some((cell) => Array.isArray(cell.tokens) && containsMermaid(cell.tokens))) return true;
    return Array.isArray(loose.rows) && loose.rows.some((row) => row.some((cell) => Array.isArray(cell.tokens) && containsMermaid(cell.tokens)));
  });
}

function mathHtml(latex: string, display: boolean): string {
  try {
    return katex.renderToString(latex, {
      displayMode: display,
      output: "mathml",
      throwOnError: false,
      trust: false,
      strict: "ignore"
    });
  } catch {
    return '<code class="math-error">' + escapeHtml(latex) + "</code>";
  }
}

async function replaceRichTokens(tokens: Token[], theme: ThemeName, warnings: string[]): Promise<void> {
  for (let index = 0; index < tokens.length; index += 1) {
    const loose = tokens[index] as unknown as LooseToken;
    if (isMermaidCode(loose)) {
      const source = String(loose.text ?? "");
      try {
        const svg = await renderMermaidSvg(source, theme);
        loose.type = "html";
        loose.text = '<div class="mermaid-diagram" role="img" aria-label="Mermaid diagram">' + svg + "</div>";
        delete loose.lang;
      } catch (error) {
        const message = String(error instanceof Error ? error.message : error).split("\n")[0].slice(0, 180);
        warnings.push("Mermaid 图表渲染失败：" + message);
        loose.type = "html";
        loose.text = '<div class="mermaid-diagram mermaid-error"><pre><code>' + escapeHtml(source) + "</code></pre><p>Mermaid 渲染失败：" + escapeHtml(message) + "</p></div>";
      }
      continue;
    }
    if ((loose.type === "paragraph" || loose.type === "text") && typeof loose.text === "string") {
      const displayMath = loose.text.trim().match(/^\$\$([\s\S]+?)\$\$$/);
      if (displayMath && (!loose.tokens?.length || loose.tokens.every((child) => child.type === "text"))) {
        loose.type = "html";
        loose.text = '<div class="math-block">' + mathHtml(displayMath[1].trim(), true) + "</div>";
        delete loose.tokens;
        continue;
      }
    }
    if (loose.type === "text" && !loose.tokens?.length && typeof loose.text === "string" && loose.text.includes("$")) {
      const pieces = splitInlineMath(loose.text);
      if (pieces.some((piece) => piece.kind === "math")) {
        const replacements = pieces.map((piece) => piece.kind === "text"
          ? { ...loose, type: "text", text: piece.value }
          : { type: "html", text: mathHtml(piece.value, false) });
        tokens.splice(index, 1, ...replacements as unknown as Token[]);
        index += replacements.length - 1;
        continue;
      }
    }
    if (Array.isArray(loose.tokens)) await replaceRichTokens(loose.tokens, theme, warnings);
    if (Array.isArray(loose.items)) {
      for (const item of loose.items) {
        if (Array.isArray(item.tokens)) await replaceRichTokens(item.tokens, theme, warnings);
      }
    }
    // marked keeps table cells in header/rows rather than a generic tokens or
    // items array. Walk them explicitly so inline math also becomes MathML.
    for (const cell of loose.header ?? []) {
      if (Array.isArray(cell.tokens)) await replaceRichTokens(cell.tokens, theme, warnings);
    }
    for (const row of loose.rows ?? []) {
      for (const cell of row) {
        if (Array.isArray(cell.tokens)) await replaceRichTokens(cell.tokens, theme, warnings);
      }
    }
  }
}

/** Async HTML conversion with lazy Mermaid + self-contained MathML formulas. */
export async function markdownToHtmlWithMermaid(markdown: string, theme: ThemeName, warnings: string[] = []): Promise<string> {
  const tokens = marked.lexer(markdown, { gfm: true });
  if (!markdown.includes("$") && !containsMermaid(tokens)) return markdownToHtml(markdown);
  await replaceRichTokens(tokens, theme, warnings);
  const rendered = marked.parser(tokens, { gfm: true, breaks: false }) as string;
  return sanitizeRendered(rendered, true);
}

function wrapStandaloneHtml(title: string, body: string, sourcePath: string | null, theme: ThemeName): string {
  const palette = palettes[theme];
  const base = sourcePath
    ? '<base href="file:///' + encodeURI(dirName(sourcePath) + "/") + '">'
    : "";
  const css = [
    ":root { color-scheme: " + (theme === "night" ? "dark" : "light") + "; }",
    "body { margin: 0 auto; max-width: 780px; padding: 72px 32px 120px; background: " + palette.background + "; color: " + palette.ink + "; font-family: 'Iowan Old Style', 'Songti SC', 'Source Han Serif SC', Georgia, serif; font-size: 17px; line-height: 1.85; }",
    "h1, h2, h3, h4, h5, h6 { font-family: 'Segoe UI Variable', 'Microsoft YaHei UI', sans-serif; line-height: 1.3; margin: 2em 0 .65em; }",
    "h1 { font-size: 2.25em; letter-spacing: -.03em; border-bottom: 1px solid " + palette.rule + "; padding-bottom: .35em; }",
    "h2 { font-size: 1.55em; } h3 { font-size: 1.25em; }",
    "a { color: " + palette.accent + "; text-underline-offset: .18em; }",
    "blockquote { margin: 1.6em 0; padding: .1em 0 .1em 1.2em; border-left: 2px solid " + palette.accent + "; color: " + palette.muted + "; }",
    "code { font-family: 'Cascadia Code', Consolas, monospace; font-size: .88em; background: rgba(127,127,127,.12); padding: .15em .35em; border-radius: 3px; }",
    "pre { background: " + (theme === "night" ? "#0a1814" : theme === "sepia" ? "#262117" : "#132c4c") + "; color: " + (theme === "night" ? "#dcece4" : theme === "sepia" ? "#efe4cc" : "#eef5ff") + "; padding: 1.1em 1.25em; overflow: auto; line-height: 1.55; }",
    "pre code { background: none; padding: 0; color: inherit; }",
    "img { max-width: 100%; height: auto; display: block; margin: 1.8em auto; }",
    ".mermaid-diagram { margin: 1.8em 0; padding: 18px; border: 1px solid " + palette.rule + "; border-radius: 10px; background: " + (theme === "night" ? "#142a23" : "#ffffff") + "; overflow-x: auto; text-align: center; }",
    ".mermaid-diagram svg { display: block; max-width: 100%; height: auto; margin: 0 auto; }",
    ".mermaid-diagram.mermaid-error { text-align: left; }",
    ".mermaid-diagram.mermaid-error p { color: " + palette.accent + "; font-size: .86em; margin: .7em 0 0; }",
    "table { border-collapse: collapse; width: 100%; margin: 1.6em 0; font-family: 'Microsoft YaHei UI', sans-serif; font-size: .92em; }",
    "th, td { border: 1px solid " + palette.rule + "; padding: .55em .75em; text-align: left; }",
    "th { background: rgba(127,127,127,.08); }",
    "hr { border: 0; border-top: 1px solid " + palette.rule + "; margin: 3em 0; }",
    ".math-block, .katex-display { overflow-x: auto; }",
    "@media print { body { max-width: none; padding: 0; } .mermaid-diagram { break-inside: avoid; } }"
  ].join("\n");
  return "<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<meta http-equiv=\"Content-Security-Policy\" content=\"default-src &apos;none&apos;; script-src &apos;none&apos;; img-src file: data: blob: http: https:; style-src &apos;unsafe-inline&apos;; font-src file: data:\">\n" + base + "\n<title>" + escapeHtml(title) + "</title>\n<style>\n" + css + "\n</style>\n</head>\n<body>\n" + body + "\n</body>\n</html>\n";
}

export function standaloneHtml(title: string, markdown: string, sourcePath: string | null, theme: ThemeName): string {
  return wrapStandaloneHtml(title, markdownToHtml(markdown), sourcePath, theme);
}

export async function standaloneHtmlWithMermaid(title: string, markdown: string, sourcePath: string | null, theme: ThemeName, warnings: string[] = []): Promise<string> {
  return wrapStandaloneHtml(title, await markdownToHtmlWithMermaid(markdown, theme, warnings), sourcePath, theme);
}

export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
