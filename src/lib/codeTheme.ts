import { defaultHighlightStyle, HighlightStyle, syntaxHighlighting } from "@codemirror/language";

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
export const sourceCodeTheme = themedHighlight("var(--syntax-fg)", sourceColors);
