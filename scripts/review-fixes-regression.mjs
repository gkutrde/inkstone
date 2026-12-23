import assert from "node:assert/strict";
import { caseInsensitiveLiteralRegExp, countCaseInsensitiveMatches, findCaseInsensitiveRanges } from "../src/lib/textSearch.ts";
import { hasMarkdownExtension, withMarkdownExtension } from "../src/lib/path.ts";

// U+0130 lowercases to two UTF-16 code units. Match offsets must still point
// into the original document so replace edits x, not the trailing newline.
const document = "# Title\n\n\u0130stanbul: x\n";
const ranges = findCaseInsensitiveRanges(document, "x");
assert.deepEqual(ranges, [{ from: 19, to: 20 }]);
assert.equal(document.slice(ranges[0].from, ranges[0].to), "x");
assert.equal(countCaseInsensitiveMatches(document, "x"), 1);
assert.equal(document.replace(caseInsensitiveLiteralRegExp("x"), "Y"), "# Title\n\n\u0130stanbul: Y\n");

// Query text is literal even when it contains regexp metacharacters.
assert.deepEqual(findCaseInsensitiveRanges("a.b A.B axb", "a.b"), [{ from: 0, to: 3 }, { from: 4, to: 7 }]);
assert.deepEqual(findCaseInsensitiveRanges("$x$ + $X$", "$x$"), [{ from: 0, to: 3 }, { from: 6, to: 9 }]);
assert.deepEqual(findCaseInsensitiveRanges("abc", ""), []);

// Version numbers are not Markdown extensions; supported suffixes are.
assert.equal(withMarkdownExtension("C:/notes/\u8bbe\u8ba1\u7a3f v1.2"), "C:/notes/\u8bbe\u8ba1\u7a3f v1.2.md");
assert.equal(withMarkdownExtension("C:/notes/outline.2026"), "C:/notes/outline.2026.md");
assert.equal(withMarkdownExtension("C:/notes/draft.MD"), "C:/notes/draft.MD");
assert.equal(withMarkdownExtension("C:/notes/draft.markdown"), "C:/notes/draft.markdown");
assert.equal(withMarkdownExtension("C:/notes/draft.txt"), "C:/notes/draft.txt");
assert.equal(hasMarkdownExtension("draft.html"), false);
assert.equal(hasMarkdownExtension("draft."), false);
console.log("review regression helpers: ok");
