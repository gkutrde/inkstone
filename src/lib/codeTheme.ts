import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";

/**
 * Rich-text fenced code blocks consume --code-* role tokens only. Crepe basicSetup
 * registers defaultHighlightStyle as a fallback; a non-fallback highlighter turns
 * that fallback off. Re-colouring only its old colour keys therefore dropped whole
 * token families (punctuation, declarations, types) to the inherited prose ink.
 *
 * This is an explicit semantic palette instead: every syntax role resolves its own
 * --code-* variable inside the .milkdown-code-block scope (warm paper palette by
 * day, ink-black palette at night). No hard-coded colours, no runtime style churn,
 * no DOM or IME changes; CodeMirror caches the generated classes like any other
 * HighlightStyle extension.
 */
const codeStyle = HighlightStyle.define([
  { tag: [tags.meta], color: "var(--code-muted)" },
  {
    tag: [tags.keyword, tags.controlKeyword, tags.operatorKeyword, tags.moduleKeyword, tags.definitionKeyword],
    color: "var(--code-keyword)",
    fontWeight: "500"
  },
  {
    tag: [tags.string, tags.character, tags.inserted, tags.escape, tags.regexp, tags.special(tags.string)],
    color: "var(--code-string)"
  },
  {
    tag: [tags.number, tags.integer, tags.float, tags.atom, tags.bool, tags.literal, tags.unit],
    color: "var(--code-number)"
  },
  {
    tag: [tags.comment, tags.lineComment, tags.blockComment, tags.docComment],
    color: "var(--code-comment)",
    fontStyle: "normal"
  },
  { tag: [tags.variableName], color: "var(--code-fg)" },
  {
    tag: [
      tags.definition(tags.variableName),
      tags.function(tags.variableName),
      tags.constant(tags.variableName),
      tags.standard(tags.variableName),
      tags.macroName
    ],
    color: "var(--code-fn)",
    fontWeight: "500"
  },
  { tag: [tags.typeName, tags.className, tags.namespace], color: "var(--code-fn)" },
  { tag: [tags.tagName], color: "var(--code-tag)", fontWeight: "500" },
  {
    tag: [tags.propertyName, tags.definition(tags.propertyName), tags.attributeName],
    color: "var(--code-attr)"
  },
  { tag: [tags.link, tags.url], color: "var(--code-link)" },
  {
    tag: [tags.operator, tags.punctuation, tags.contentSeparator, tags.labelName],
    color: "var(--code-muted)"
  },
  { tag: [tags.invalid, tags.deleted], color: "var(--code-tag)" }
]);

/** Semantic role colours for rich-text fenced code on the writing page. */
export const codeTheme = syntaxHighlighting(codeStyle);

/**
 * Markdown source view sits directly on the theme paper (--bg-paper).
 * Every color is a --syntax-* token, and every line shares the exact same font-size
 * and line-height: hierarchy comes from restrained indigo/ink color, quiet markers
 * and moderate weights (heading 600, strong 600, keyword 500), never larger type.
 *
 * Rule order matters: HighlightStyle emits classes in list order, and spans carrying
 * several tags (e.g. "#" => [heading1, processingInstruction]) resolve conflicting
 * properties by stylesheet order. Marker rules therefore come after container rules.
 */
const sourceStyle = HighlightStyle.define([
  // Code & fenced-block tokens (moderate weights, no screen-wide bold).
  {
    tag: [tags.keyword, tags.controlKeyword, tags.operatorKeyword, tags.moduleKeyword],
    color: "var(--syntax-keyword)",
    fontWeight: "500"
  },
  { tag: [tags.string, tags.character, tags.inserted], color: "var(--syntax-string)" },
  { tag: [tags.escape, tags.regexp], color: "var(--syntax-string)" },
  {
    tag: [tags.number, tags.integer, tags.float, tags.atom, tags.bool, tags.literal],
    color: "var(--syntax-number)"
  },
  {
    tag: [tags.comment, tags.lineComment, tags.blockComment],
    color: "var(--syntax-comment)",
    fontStyle: "normal"
  },
  { tag: [tags.typeName, tags.className, tags.namespace], color: "var(--syntax-link)", fontWeight: "400" },
  { tag: [tags.tagName], color: "var(--syntax-keyword)", fontWeight: "400" },
  { tag: [tags.propertyName, tags.attributeName], color: "var(--syntax-fg)" },
  { tag: [tags.operator, tags.punctuation], color: "var(--syntax-mark)" },
  { tag: [tags.meta], color: "var(--syntax-mark)" },
  { tag: [tags.invalid], color: "var(--syntax-mark)" },

  // Markdown container / inline semantics.
  { tag: [tags.contentSeparator], color: "var(--syntax-mark)" },
  { tag: [tags.list], color: "var(--syntax-fg)" },
  { tag: [tags.quote], color: "var(--syntax-quote)", textDecoration: "none" },
  { tag: [tags.link, tags.url], color: "var(--syntax-link)", textDecoration: "none" },
  { tag: [tags.labelName], color: "var(--syntax-comment)", textDecoration: "none" },
  { tag: [tags.monospace], color: "var(--syntax-code)", fontWeight: "400", textDecoration: "none" },
  { tag: [tags.emphasis], color: "var(--syntax-em, var(--syntax-fg))", fontStyle: "italic" },
  { tag: [tags.strikethrough], color: "var(--syntax-comment)", textDecoration: "line-through" },
  { tag: [tags.strong], color: "var(--syntax-strong, var(--syntax-fg))", fontWeight: "600", textDecoration: "none" },
  {
    tag: [tags.heading, tags.heading1, tags.heading2, tags.heading3, tags.heading4, tags.heading5, tags.heading6],
    color: "var(--syntax-heading, var(--syntax-h))",
    fontWeight: "600",
    fontSize: "inherit",
    textDecoration: "none"
  },

  // Delimiter & markup markers (#, >, **, *, `, [], --- list bullets) stay quiet and
  // normal-weight so they frame content instead of competing with it.
  {
    tag: [tags.processingInstruction],
    color: "var(--syntax-mark)",
    fontWeight: "400",
    fontSize: "inherit",
    textDecoration: "none"
  }
]);

export const sourceCodeTheme = syntaxHighlighting(sourceStyle);
