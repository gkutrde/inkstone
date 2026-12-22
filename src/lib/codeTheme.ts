import { defaultHighlightStyle, HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";

// Reuse CodeMirror's semantic tag assignments, but let CSS own their colors.
// Unlike a fixed dark theme, this updates immediately for all three surfaces.
const colors: Record<string, string> = {
  "#708": "var(--code-keyword)",
  "#219": "var(--code-number)",
  "#164": "var(--code-number)",
  "#a11": "var(--code-string)",
  "#a50": "var(--code-comment)",
  "#00f": "var(--code-link)",
  "#085": "var(--code-string)",
  "#30a": "var(--code-keyword)",
  "#555": "var(--code-muted)"
};

function themedHighlight(fallback: string, palette: Record<string, string>) {
  return syntaxHighlighting(HighlightStyle.define(
    defaultHighlightStyle.specs.map((style) => ({
      ...style,
      ...(style.color ? { color: palette[style.color] ?? fallback } : {})
    }))
  ));
}

/** Colored source inside dark code blocks on the writing page. */
export const codeTheme = themedHighlight("var(--code-fg)", colors);

/** Markdown source view sits directly on the theme paper, so its default ink must follow the paper. */
const sourceColors: Record<string, string> = {
  "#708": "var(--syntax-keyword)",
  "#219": "var(--syntax-number)",
  "#164": "var(--syntax-number)",
  "#a11": "var(--syntax-string)",
  "#a50": "var(--syntax-comment)",
  "#00f": "var(--syntax-link)",
  "#085": "var(--syntax-string)",
  "#30a": "var(--syntax-keyword)",
  "#555": "var(--syntax-comment)"
};

/**
 * One-sheet Markdown source palette. Markdown-specific tags are listed explicitly
 * because defaultHighlightStyle leaves headings, emphasis and quotes colorless.
 */
const sourceStyle = HighlightStyle.define([
  ...defaultHighlightStyle.specs.map((style) => ({
    ...style,
    ...(style.color ? { color: sourceColors[style.color] ?? "var(--syntax-fg)" } : {})
  })),
  {
    tag: [tags.heading, tags.heading1, tags.heading2, tags.heading3, tags.heading4, tags.heading5, tags.heading6],
    color: "var(--syntax-h)",
    fontWeight: "600"
  },
  { tag: [tags.quote], color: "var(--syntax-quote)" },
  { tag: [tags.monospace], color: "var(--syntax-code)" },
  { tag: [tags.strong], color: "var(--syntax-strong)", fontWeight: "600" },
  { tag: [tags.emphasis], color: "var(--syntax-em)", fontStyle: "italic" },
  { tag: [tags.link, tags.url], color: "var(--syntax-link)" },
  { tag: [tags.processingInstruction, tags.punctuation, tags.meta], color: "var(--syntax-mark)" }
]);

export const sourceCodeTheme = syntaxHighlighting(sourceStyle);
