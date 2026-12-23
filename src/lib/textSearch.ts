export interface TextRange {
  from: number;
  to: number;
}

export function escapeRegExpLiteral(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Case-insensitive literal matching whose offsets always index the original string. */
export function caseInsensitiveLiteralRegExp(query: string): RegExp {
  return new RegExp(escapeRegExpLiteral(query), "giu");
}

export function findCaseInsensitiveRanges(text: string, query: string): TextRange[] {
  if (!query) return [];
  const pattern = caseInsensitiveLiteralRegExp(query);
  const ranges: TextRange[] = [];
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(text)) !== null) {
    if (match[0].length === 0) {
      pattern.lastIndex += 1;
      continue;
    }
    ranges.push({ from: match.index, to: match.index + match[0].length });
  }
  return ranges;
}

export function countCaseInsensitiveMatches(text: string, query: string): number {
  return findCaseInsensitiveRanges(text, query).length;
}
