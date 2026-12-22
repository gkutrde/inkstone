#!/usr/bin/env node
/**
 * W4 legacy CSS dead-selector & usage analyzer.
 * Parses the 4 legacy stylesheets with postcss and cross-checks every class
 * selector against all src TypeScript files (raw text + template static prefixes),
 * index.html, test scripts under scripts/, and dynamic editor/library classes
 * (@milkdown/crepe CSS+JS, ProseMirror, CodeMirror, KaTeX, etc.).
 *
 * Usage:
 *   node scripts/check-css-usage.mjs [--json <out.json>] [--repo <path>]
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const postcss = require("postcss");

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DEFAULT_REPO = path.resolve(__dirname, "..");

const args = process.argv.slice(2);
let repoRoot = DEFAULT_REPO;
let jsonOut = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--repo" && args[i + 1]) repoRoot = path.resolve(args[++i]);
  else if (args[i] === "--json" && args[i + 1]) jsonOut = path.resolve(args[++i]);
}

const LEGACY_FILES = ["styles.css", "ios.css", "daynight.css", "studio.css"];

function walkFiles(dir, filter, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === "dist" || entry.name.startsWith(".")) continue;
      walkFiles(full, filter, out);
    } else if (entry.isFile() && filter(full)) {
      out.push(full);
    }
  }
  return out;
}

// ---------- Source corpora ----------
const tsFiles = walkFiles(path.join(repoRoot, "src"), (f) => /\.(tsx?|d\.ts)$/.test(f));
let srcCorpus = "";
const templatePrefixes = new Set();
for (const f of tsFiles) {
  const text = fs.readFileSync(f, "utf8");
  srcCorpus += "\n" + text;
  // Capture static prefixes of template interpolations (`level-${n}`) and
  // string concatenation ("level-" + item.level) as well as any class-ish
  // literal fragment immediately before ${ inside template strings.
  for (const m of text.matchAll(/["'`]([^"'`\n]*?)["'`]\s*\+/g)) {
    const tail = m[1].match(/([A-Za-z][A-Za-z0-9_-]{1,}[-_])$/);
    if (tail) templatePrefixes.add(tail[1]);
  }
  const tplRe = /`([^`]*)`/g;
  let tm;
  while ((tm = tplRe.exec(text)) !== null) {
    for (const chunk of tm[1].split(/\$\{[^}]*\}/)) {
      const tail = chunk.match(/([A-Za-z][A-Za-z0-9_-]{1,}[-_])$/);
      if (tail) templatePrefixes.add(tail[1]);
    }
  }
}

const htmlPath = path.join(repoRoot, "index.html");
const htmlCorpus = fs.existsSync(htmlPath) ? fs.readFileSync(htmlPath, "utf8") : "";

// Test / tooling scripts: never remove classes relied upon by E2E or smoke tests.
let scriptCorpus = "";
for (const f of walkFiles(path.join(repoRoot, "scripts"), (f) => /\.(py|mjs|cjs|js)$/.test(f))) {
  scriptCorpus += "\n" + fs.readFileSync(f, "utf8");
}

// ---------- Library corpora ----------
const LIB_PREFIXES = [
  "milkdown", "crepe", "ProseMirror", "prosemirror-",
  "cm-", "codemirror", "katex", "k-", "hljs", "language-",
];

let crepeJsCorpus = "";
const crepeCssClasses = new Set();
const milkdownDir = path.join(repoRoot, "node_modules", "@milkdown");
for (const f of walkFiles(milkdownDir, (f) => /\.css$/.test(f))) {
  const css = fs.readFileSync(f, "utf8");
  for (const m of css.matchAll(/\.(-?[A-Za-z_][A-Za-z0-9_-]*)/g)) crepeCssClasses.add(m[1]);
}
// Load all @milkdown package JS (crepe features delegate DOM classes to
// @milkdown/components, preset-gfm, plugin-* etc.) and prosemirror-view.
for (const f of walkFiles(milkdownDir, (f) => /\.js$/.test(f))) {
  crepeJsCorpus += "\n" + fs.readFileSync(f, "utf8");
}
for (const f of walkFiles(path.join(repoRoot, "node_modules", "prosemirror-view", "dist"), (f) => /\.js$/.test(f))) {
  crepeJsCorpus += "\n" + fs.readFileSync(f, "utf8");
}

function matchesTemplatePrefix(cls) {
  for (const p of templatePrefixes) {
    if (p.length >= 3 && cls.startsWith(p)) return p;
  }
  return null;
}

function referenceInfo(cls) {
  if (LIB_PREFIXES.some((p) => cls.startsWith(p))) {
    return { used: true, kind: "library-prefix" };
  }
  if (crepeCssClasses.has(cls)) return { used: true, kind: "library-css" };
  if (srcCorpus.includes(cls)) return { used: true, kind: "src" };
  const tp = matchesTemplatePrefix(cls);
  if (tp) return { used: true, kind: "template-prefix", prefix: tp };
  if (htmlCorpus.includes(cls)) return { used: true, kind: "index.html" };
  if (scriptCorpus.includes(cls)) return { used: true, kind: "script" };
  if (crepeJsCorpus && cls.length >= 4 && crepeJsCorpus.includes(cls)) {
    return { used: true, kind: "library-js" };
  }
  return { used: false, kind: "unreferenced" };
}

// ---------- Conservative selector parsing ----------
function stripComments(s) {
  return s.replace(/\/\*[\s\S]*?\*\//g, "");
}

function splitTopLevel(s, sep) {
  const parts = [];
  let depthB = 0, depthP = 0, quote = null, start = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (quote) {
      if (ch === "\\") { i++; continue; }
      if (ch === quote) quote = null;
      continue;
    }
    if (ch === "\\") { i++; continue; }
    if (ch === "\"" || ch === "\'") { quote = ch; continue; }
    if (ch === "[") depthB++;
    else if (ch === "]") depthB = Math.max(0, depthB - 1);
    else if (ch === "(") depthP++;
    else if (ch === ")") depthP = Math.max(0, depthP - 1);
    else if (ch === sep && depthB === 0 && depthP === 0) {
      parts.push(s.slice(start, i).trim());
      start = i + 1;
    }
  }
  parts.push(s.slice(start).trim());
  return parts.filter(Boolean);
}

function analyzeBranch(branch) {
  const directClasses = [];
  const allClasses = [];
  let hasComplexPseudo = false;
  let hasEscape = false;
  let hasId = false;
  let i = 0;
  while (i < branch.length) {
    const ch = branch[i];
    if (ch === "\\") { hasEscape = true; i += 2; continue; }
    if (ch === "#" ) {
      i++;
      while (i < branch.length && /[A-Za-z0-9_-]/.test(branch[i])) i++;
      hasId = true;
      continue;
    }
    if (ch === "[") {
      let depth = 1, quote = null;
      i++;
      while (i < branch.length && depth > 0) {
        const c = branch[i];
        if (quote) {
          if (c === "\\") { i += 2; continue; }
          if (c === quote) quote = null;
        } else if (c === "\\") { i += 2; continue; }
        else if (c === "\"" || c === "\'") quote = c;
        else if (c === "[") depth++;
        else if (c === "]") depth--;
        i++;
      }
      continue;
    }
    if (ch === ":") {
      let j = i;
      while (j < branch.length && branch[j] === ":") j++;
      let name = "";
      while (j < branch.length && /[A-Za-z0-9_-]/.test(branch[j])) name += branch[j++];
      const lower = name.toLowerCase();
      if (branch[j] === "(") {
        // find matching paren
        let depth = 1, quote = null;
        const argStart = j + 1;
        let k = j + 1;
        while (k < branch.length && depth > 0) {
          const c = branch[k];
          if (quote) {
            if (c === "\\") { k += 2; continue; }
            if (c === quote) quote = null;
          } else if (c === "\\") { k += 2; continue; }
          else if (c === "\"" || c === "\'") quote = c;
          else if (c === "(") depth++;
          else if (c === ")") depth--;
          k++;
        }
        const inner = branch.slice(argStart, Math.max(argStart, k - 1));
        // Collect classes inside :is/:where/:not/:has only into allClasses
        const innerAnalysis = analyzeBranch(inner);
        for (const c of innerAnalysis.allClasses) allClasses.push(c);
        if (["not", "is", "where", "has", "matches", "nth-child", "nth-last-child", "slotted"].includes(lower)) {
          hasComplexPseudo = true;
        }
        i = k;
        continue;
      }
      i = j;
      continue;
    }
    if (ch === ".") {
      let name = "";
      let j = i + 1;
      while (j < branch.length) {
        const c = branch[j];
        if (c === "\\") { hasEscape = true; break; }
        if (/[A-Za-z0-9_-]/.test(c) || c.charCodeAt(0) > 127) { name += c; j++; }
        else break;
      }
      if (name) {
        directClasses.push(name);
        allClasses.push(name);
      }
      i = j;
      continue;
    }
    i++;
  }
  return { directClasses, allClasses, hasComplexPseudo, hasEscape, hasId };
}

function isProtectedContext(node) {
  let cur = node.parent;
  while (cur) {
    if (cur.type === "atrule") {
      const name = cur.name.toLowerCase();
      const params = (cur.params || "").toLowerCase();
      if (name.includes("keyframes")) return "keyframes";
      if (["font-face", "page", "property", "counter-style", "font-palette-values"].includes(name)) return "@" + name;
      if (name === "media" && (/\bprint\b/.test(params) || params.includes("forced-colors") || params.includes("prefers-") || params.includes("inverted-colors"))) {
        return "media-protected";
      }
    }
    cur = cur.parent;
  }
  return null;
}

function atRuleContext(node) {
  const chain = [];
  let cur = node.parent;
  while (cur && cur.type !== "root") {
    if (cur.type === "atrule") chain.unshift(`@${cur.name} ${cur.params || ""}`.trim());
    cur = cur.parent;
  }
  return chain;
}

// ---------- Parse the 4 legacy sheets ----------
const classRefs = new Map(); // cls -> Set of {file, line, selector}
const ruleRecords = [];
const sheetStats = {};

for (const file of LEGACY_FILES) {
  const full = path.join(repoRoot, "src", file);
  const raw = fs.readFileSync(full, "utf8");
  const root = postcss.parse(raw, { from: full });
  let rules = 0, deadRules = 0, deadBytes = 0;
  root.walkRules((rule) => {
    if (rule.parent && rule.parent.type === "atrule" && /keyframes/i.test(rule.parent.name)) return;
    rules++;
    const selector = stripComments(rule.selector || "").trim();
    const branches = splitTopLevel(selector, ",");
    const branchInfo = branches.map((b) => ({ text: b, ...analyzeBranch(b) }));
    const allRuleClasses = new Set();
    for (const bi of branchInfo) for (const c of bi.allClasses) allRuleClasses.add(c);
    for (const c of allRuleClasses) {
      if (!classRefs.has(c)) classRefs.set(c, []);
      classRefs.get(c).push({ file, line: rule.source?.start?.line || 0, selector });
    }
    const protectReason = isProtectedContext(rule);
    const branchesEval = branchInfo.map((bi) => {
      // A branch can never match if a required (non-pseudo-arg) class never exists.
      // Require at least 1 direct class; skip complex pseudos / escapes to be conservative.
      const reqClasses = bi.directClasses;
      let dead = false;
      if (!bi.hasComplexPseudo && !bi.hasEscape && reqClasses.length > 0) {
        dead = reqClasses.some((c) => !referenceInfo(c).used);
      }
      return { text: bi.text, dead, reqClasses };
    });
    const allBranchesDead = branchesEval.length > 0 && branchesEval.every((b) => b.dead);
    const isDead = allBranchesDead && !protectReason;
    const bytes = rule.toString().length;
    if (isDead) { deadRules++; deadBytes += bytes; }
    ruleRecords.push({
      file,
      line: rule.source?.start?.line || 0,
      selector,
      bytes,
      classes: [...allRuleClasses],
      reqClasses: [...new Set(branchInfo.flatMap((b) => b.directClasses))],
      branches: branchesEval,
      dead: isDead,
      partiallyDeadBranches: !allBranchesDead && branchesEval.some((b) => b.dead) && !protectReason && !branchInfo.some((b) => b.hasComplexPseudo || b.hasEscape),
      protectReason,
      context: atRuleContext(rule),
      declCount: (rule.nodes || []).filter((n) => n.type === "decl").length,
    });
  });
  sheetStats[file] = { rawBytes: Buffer.byteLength(raw), rules, deadRules, deadRuleRawBytes: deadBytes };
}

const allClasses = [...classRefs.keys()].sort();
const unusedClasses = [];
const usedClasses = [];
for (const cls of allClasses) {
  const refs = classRefs.get(cls);
  const info = referenceInfo(cls);
  const entry = { className: cls, refCount: refs.length, ...info, examples: refs.slice(0, 4) };
  if (info.used) usedClasses.push(entry);
  else unusedClasses.push(entry);
}

const deadRules = ruleRecords.filter((r) => r.dead);
const deadRuleBytesByFile = {};
for (const f of LEGACY_FILES) deadRuleBytesByFile[f] = deadRules.filter((r) => r.file === f).reduce((a, r) => a + r.bytes, 0);

const summary = {
  repoRoot,
  sheetStats,
  totalUniqueClasses: allClasses.length,
  unusedClassCount: unusedClasses.length,
  deadRuleCount: deadRules.length,
  deadRuleSourceBytesUnminified: deadRuleBytesByFile,
  templatePrefixes: [...templatePrefixes].sort(),
};

const report = { summary, unusedClasses, deadRules };
if (jsonOut) {
  fs.mkdirSync(path.dirname(jsonOut), { recursive: true });
  fs.writeFileSync(jsonOut, JSON.stringify(report, null, 2), "utf8");
}
console.log(JSON.stringify(summary, null, 2));
console.log("\nSample unreferenced classes:");
for (const u of unusedClasses.slice(0, 80)) {
  console.log(`  .${u.className} (${u.refCount}x, e.g. ${u.examples[0].file}:${u.examples[0].line} ${u.examples[0].selector.slice(0, 90)})`);
}