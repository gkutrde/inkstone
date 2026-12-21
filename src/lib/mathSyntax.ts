export interface InlineMathPiece { kind: "text" | "math"; value: string; }

/**
 * Split inline LaTeX while leaving escaped dollars and ordinary currency
 * (for example "$5 and $10") as text. The DOCX and HTML exporters share it.
 */
export function splitInlineMath(text: string): InlineMathPiece[] {
  const pieces: InlineMathPiece[] = [];
  let plain = "";
  let index = 0;
  const flush = () => {
    if (plain) pieces.push({ kind: "text", value: plain });
    plain = "";
  };
  while (index < text.length) {
    if (text[index] !== "$" || text[index - 1] === "\\") {
      plain += text[index++];
      continue;
    }
    const double = text[index + 1] === "$";
    const delimiter = double ? "$$" : "$";
    const start = index + delimiter.length;
    if (!double && (start >= text.length || /\s/.test(text[start]))) {
      plain += text[index++];
      continue;
    }
    let end = start;
    let closing = -1;
    while (end < text.length) {
      if (text[end] === "$" && text[end - 1] !== "\\") {
        if (double) {
          if (text[end + 1] === "$") { closing = end; break; }
        } else if (!/\s/.test(text[end - 1]) && !/[0-9]/.test(text[end + 1] ?? "") && text[end - 1] !== "$") {
          closing = end;
          break;
        }
      }
      end += 1;
    }
    if (closing < 0) {
      plain += text[index++];
      continue;
    }
    const latex = text.slice(start, closing).trim();
    if (!latex) {
      plain += text[index++];
      continue;
    }
    flush();
    pieces.push({ kind: "math", value: latex });
    index = closing + delimiter.length;
  }
  flush();
  return pieces;
}
