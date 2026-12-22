import assert from 'node:assert/strict';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { createServer } from 'vite';
import React from 'react';
import { renderToString, renderToStaticMarkup } from 'react-dom/server';

// In-process checks: no browser binary, process pipes or extra dependencies.
// These are component/contract checks, NOT browser layout or native IPC tests.
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const store = new Map();
globalThis.localStorage = {
  getItem: key => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, String(value)),
  removeItem: key => store.delete(key),
  clear: () => store.clear()
};
globalThis.window = { innerWidth: 1440 };
const checks = [];
function check(name, fn) { fn(); checks.push({ name, passed: true }); }
const server = await createServer({
  root,
  configFile: path.join(root, 'vite.config.ts'),
  server: { middlewareMode: true, hmr: false, watch: null },
  logLevel: 'error'
});
try {
  const { default: App } = await server.ssrLoadModule('/src/App.tsx');
  const icons = await server.ssrLoadModule('/src/components/IosIcons.tsx');
  const { default: SourceEditor } = await server.ssrLoadModule('/src/components/SourceEditor.tsx');
  const { default: Sidebar } = await server.ssrLoadModule('/src/components/Sidebar.tsx');
  const { default: Outline } = await server.ssrLoadModule('/src/components/Outline.tsx');
  const { default: CommandCenter } = await server.ssrLoadModule('/src/components/CommandCenter.tsx');
  const { default: PromptDialog } = await server.ssrLoadModule('/src/components/PromptDialog.tsx');
  const { default: ToastNotification } = await server.ssrLoadModule('/src/components/ToastNotification.tsx');
  const { extractOutline, countText } = await server.ssrLoadModule('/src/lib/metrics.ts');
  const { splitFrontmatter, restoreFrontmatter } = await server.ssrLoadModule('/src/lib/frontmatter.ts');
  const { loadDrafts, persistDraftsBestEffortSync } = await server.ssrLoadModule('/src/lib/drafts.ts');
  const mainSource = await readFile(path.join(root, 'src/main.tsx'), 'utf8');
  const cssImportPaths = [...mainSource.matchAll(/import\s+["']([^"']+\.css)["']/g)].map((m) => path.resolve(path.join(root, 'src'), m[1]));
  const css = (await Promise.all(cssImportPaths.map((p) => readFile(p, 'utf8')))).join('\n');
  const tokensCss = await readFile(path.join(root, 'src/theme/tokens.css'), 'utf8');
  const editorCss = await readFile(path.join(root, 'src/styles.css'), 'utf8');
  const appSource = await readFile(path.join(root, 'src/App.tsx'), 'utf8');
  const brand = await readFile(path.join(root, 'src/assets/brand-mark.svg'), 'utf8');

  const welcome = renderToString(React.createElement(App));
  check('welcome heading and actionable starter', () => {
    assert.ok(welcome.includes('class="welcome"'));
    assert.ok(welcome.includes('welcome-actions'));
    assert.ok(welcome.includes('primary-button'));
    assert.ok(welcome.includes('sidebar-compose'));
  });
  check('empty document disables save and export', () => {
    assert.match(welcome, /title="保存 \(Ctrl\+S\)"[^>]*disabled=""/);
    assert.match(welcome, /title="导出"[^>]*disabled=""/);
  });
  check('real callbacks connect new sidebar actions and starter', () => {
    // Binding-chain contract on the rendered Sidebar JSX: accepts direct bindings
    // (onNewDocument={newDocument} / onPickFile={() => void openFileDialog()}) and stable
    // useLatestCallback facades for memo(Sidebar), and proves the chain closes on real
    // newDocument (createDraft) and openFileDialog (pickMarkdownFile -> openDocument).
    const compact = (s) => s.replace(/\s+/g, ' ').trim();
    const readConstInit = (name) => {
      const m = new RegExp('\\bconst\\s+' + name + '\\s*=\\s*').exec(appSource);
      if (!m) return null;
      const start = m.index + m[0].length;
      let depth = 0, quote = null;
      for (let i = start; i < appSource.length; i++) {
        const ch = appSource[i];
        if (quote) {
          if (ch === '\\') { i++; continue; }
          if (ch === quote) quote = null;
          continue;
        }
        if (ch === '"' || ch === "'" || ch === '`') { quote = ch; continue; }
        if (ch === '(' || ch === '{' || ch === '[') depth++;
        else if (ch === ')' || ch === '}' || ch === ']') depth--;
        else if ((ch === ';' || ch === '\n') && depth <= 0) return appSource.slice(start, i).trim();
      }
      return appSource.slice(start).trim();
    };
    const hookBody = appSource.match(/function\s+useLatestCallback\b[^{]*\{([^}]*)\}/)?.[1] ?? '';
    const latestCallbackContractOk = /latest\.current\s*=\s*callback/.test(hookBody)
      && /useCallback\(/.test(hookBody)
      && /latest\.current\(\.\.\.args\)/.test(hookBody)
      && /\[\]\s*\)/.test(hookBody);
    const isIdentifier = (s) => /^[A-Za-z_$][\w$]*$/.test(s);
    const callsTarget = (expr, target) => {
      const e = compact(expr);
      if (e === target) return true;
      const callRe = new RegExp('^(?:async\\s+)?\\(\\s*\\)\\s*=>\\s*(?:\\{\\s*)?(?:void\\s+)?' + target + '\\(\\)\\s*;?\\s*\\}?$');
      return callRe.test(e);
    };
    const bindingResolves = (propExpr, target, depth = 0, seen = new Set()) => {
      if (depth > 4) return false;
      const e = compact(propExpr);
      if (isIdentifier(e) && e !== target) {
        if (seen.has(e)) return false;
        seen.add(e);
        const init = readConstInit(e);
        if (!init) return false;
        const facade = /^useLatestCallback\(([\s\S]*)\)$/.exec(compact(init));
        if (facade) return latestCallbackContractOk && bindingResolves(facade[1], target, depth + 1, seen);
        return bindingResolves(init, target, depth + 1, seen);
      }
      return callsTarget(e, target);
    };
    const sidebarJsx = appSource.match(/<(MemoSidebar|Sidebar)\b([\s\S]*?)\/>/);
    assert.ok(sidebarJsx, 'App must render Sidebar (or memoized MemoSidebar)');
    if (sidebarJsx[1] === 'MemoSidebar') {
      assert.match(appSource, /\bconst\s+MemoSidebar\s*=\s*memo\(\s*Sidebar\s*\)/, 'MemoSidebar must wrap Sidebar');
    }
    const readPropExpr = (name) => {
      const m = new RegExp('\\b' + name + '\\s*=\\s*\\{((?:[^{}]|\\{[^{}]*\\})*)\\}').exec(sidebarJsx[2]);
      return m ? m[1].trim() : null;
    };
    const newDocProp = readPropExpr('onNewDocument');
    const pickFileProp = readPropExpr('onPickFile');
    assert.ok(newDocProp && bindingResolves(newDocProp, 'newDocument'), 'onNewDocument must resolve to newDocument');
    assert.ok(pickFileProp && bindingResolves(pickFileProp, 'openFileDialog'), 'onPickFile must resolve to openFileDialog');
    const newDocumentInit = compact(readConstInit('newDocument') ?? '');
    assert.ok(/\bcreateDraft\(/.test(newDocumentInit), 'newDocument must create a draft via createDraft');
    const openFileDialogInit = compact(readConstInit('openFileDialog') ?? '');
    assert.ok(/^async\s*\(\s*\)\s*=>/.test(openFileDialogInit) && /pickMarkdownFile\(/.test(openFileDialogInit) && /openDocument\(/.test(openFileDialogInit), 'openFileDialog must pick a markdown file and open it');
    assert.ok(appSource.includes('onClick={openStarterDocument}'));
  });
  check('theme and editor controls expose selected states', () => {
    assert.ok(appSource.includes('aria-pressed={settings.theme === theme}'));
    assert.ok(appSource.includes('aria-pressed={activeTab.mode === "source"}'));
    assert.equal((appSource.match(/role="switch"/g) ?? []).length, 3);
  });

  for (const [name, Icon] of Object.entries(icons).filter(([, value]) => typeof value === 'function')) {
    check('symbol ' + name, () => {
      const html = renderToStaticMarkup(React.createElement(Icon, { size: 18, strokeWidth: 1.7, color: '#123456', className: 'review-symbol' }));
      assert.ok(html.includes('viewBox="0 0 24 24"'));
      assert.ok(html.includes('width="18"') && html.includes('height="18"'));
      assert.ok(html.includes('stroke="#123456"'));
      assert.ok(html.includes('stroke-width="1.7"'));
      assert.ok(html.includes('aria-hidden="true"'));
      assert.ok(html.includes('focusable="false"'));
      assert.ok(html.includes('class="review-symbol"'));
      assert.ok(html.includes('<path'));
    });
  }
  check('icon string sizes and accessibility overrides', () => {
    const html = renderToStaticMarkup(React.createElement(icons.Share, { size: '1em', 'aria-hidden': false, 'aria-label': '分享' }));
    assert.ok(html.includes('width="1em"'));
    assert.ok(html.includes('aria-hidden="false"'));
    assert.ok(html.includes('aria-label="分享"'));
  });

  for (const theme of ['paper', 'night']) {
    store.clear();
    localStorage.setItem('inkstone.settings.v1', JSON.stringify({ theme, showSidebar: true }));
    const html = renderToString(React.createElement(App));
    check('render theme ' + theme, () => assert.ok(html.includes('data-theme="' + theme + '"')));
  }
  store.clear();
  localStorage.setItem('inkstone.settings.v1', JSON.stringify({ theme: 'sepia', showSidebar: true }));
  check('legacy sepia settings migrate to 青花 day theme', () => assert.ok(renderToString(React.createElement(App)).includes('data-theme="paper"')));
  store.clear();
  window.innerWidth = 390;
  localStorage.setItem('inkstone.settings.v1', JSON.stringify({ showSidebar: false, showOutline: false }));
  check('narrow initial state retains welcome without sidebar', () => {
    const html = renderToString(React.createElement(App));
    assert.ok(html.includes('class="welcome"'));
    assert.ok(!html.includes('class="sidebar"'));
    assert.ok(html.includes('显示文件树'));
  });
  window.innerWidth = 1440;
  store.clear();
  const draft = { id: 'review-draft', path: null, name: '写给今天的自己', content: '# 测试标题\n\n正文内容。', mode: 'source' };
  localStorage.setItem('inkstone.drafts.v1', JSON.stringify([draft]));
  check('persisted source draft restores tab and lazy editor shell', () => {
    const html = renderToString(React.createElement(App));
    assert.ok(html.includes('写给今天的自己'));
    // SourceEditor is now a lazy chunk. On the server its Suspense fallback is the
    // observable projection; the resolved component itself must render the shell
    // that the browser boots (and that ios-motion-e2e verifies with CodeMirror).
    assert.ok(html.includes('source-editor-loading'));
    assert.match(html, /aria-pressed="true"[^>]*title="Markdown 源码/);
    const shell = renderToString(React.createElement(SourceEditor, {
      initialMarkdown: draft.content, theme: 'paper', fontSize: 17, onDocChanged: () => {}
    }));
    assert.ok(shell.includes('source-editor-shell'));
  });

  const noop = () => {};
  const node = { name: '灵感收集.md', path: 'C:/writing/灵感收集.md', isDir: false, children: [] };
  check('workspace file tree and quick actions render', () => {
    const html = renderToString(React.createElement(Sidebar, {
      workspace: 'C:/writing', tree: [node], activePath: node.path,
      onOpenFolder: noop, onNewDocument: noop, onPickFile: noop, onOpenFile: noop,
      onRefresh: noop, onCreateFile: noop, onCreateFolder: noop, onRename: noop,
      onTrash: noop, onReveal: noop, onClose: noop
    }));
    assert.ok(html.includes('tree-row is-active'));
    assert.ok(html.includes('aria-selected="true"'));
    assert.ok(html.includes('搜索标题或正文'));
    assert.ok(html.includes('sidebar-compose'));
    assert.ok(html.includes('sidebar-storage'));
  });
  check('empty workspace offers one direct folder action', () => {
    const html = renderToString(React.createElement(Sidebar, {
      workspace: null, tree: [], activePath: null,
      onOpenFolder: noop, onNewDocument: noop, onPickFile: noop, onOpenFile: noop,
      onRefresh: noop, onCreateFile: noop, onCreateFolder: noop, onRename: noop,
      onTrash: noop, onReveal: noop, onClose: noop
    }));
    assert.ok(html.includes('连接一个文件夹'));
    assert.ok(html.includes('选择文件夹'));
    assert.ok(!html.includes('本地工作区'));
    assert.ok(!html.includes('打开工作区'));
  });
  check('outline preserves structure and stats', () => {
    const html = renderToString(React.createElement(Outline, { items: [{ text: '章节', level: 2, line: 3 }], onJump: noop, onClose: noop, wordCount: 128, minutes: 1 }));
    assert.ok(html.includes('outline-item level-2'));
    assert.ok(html.includes('章节') && html.includes('128'));
  });
  check('command palette renders with accessible dialog', () => {
    const html = renderToString(React.createElement(CommandCenter, { actions: [{ id: 'new', label: '新建文稿', section: '文稿', icon: React.createElement(icons.PenLine), run: noop }], onClose: noop }));
    assert.ok(html.includes('role="dialog"'));
    assert.ok(html.includes('data-state="open"'));
    assert.ok(html.includes('新建文稿'));
    assert.ok(html.includes('command-option-icon'));
  });
  check('prompt renders form controls', () => {
    const html = renderToString(React.createElement(PromptDialog, { request: { title: '新建工作区', onSubmit: noop }, onClose: noop }));
    assert.ok(html.includes('role="dialog"'));
    assert.ok(html.includes('data-state="open"'));
    assert.ok(html.includes('prompt-input'));
  });
  check('toast exposes stable live-region motion state', () => {
    const html = renderToString(React.createElement(ToastNotification, { toast: { message: '已保存', kind: 'success' }, onClose: noop }));
    assert.ok(html.includes('role="status"'));
    assert.ok(html.includes('data-state="open"'));
    assert.ok(html.includes('已保存'));
    assert.equal(renderToString(React.createElement(ToastNotification, { toast: null, onClose: noop })), '');
  });
  check('all themes, responsive and accessibility CSS contracts', () => {
    for (const themeSelector of ['[data-theme="paper"]', '[data-theme="sepia"]', '[data-theme="night"]']) assert.ok(tokensCss.includes(themeSelector), themeSelector);
    for (const selector of ['@media (max-width: 760px)', '@media (max-width: 400px)', '@media (pointer: coarse)', '@media (prefers-contrast: more)', '@media (forced-colors: active)', '@media (prefers-reduced-motion: reduce)', '@media (prefers-reduced-transparency: reduce)', '@media print']) assert.ok(css.includes(selector), selector);
    assert.ok(css.includes('.app.reduce-transparency'));
    assert.ok(css.includes('.is-focus .document-toolbar'));
    assert.ok(!css.includes('@import'));
    for (const token of ['--dn-paper-bg:', '--dn-primary:', '--font-reading:']) assert.ok(tokensCss.includes(token), token);
    assert.match(tokensCss, /--font-reading:\s*var\(--font-serif\)/);
    assert.match(css, /font-family:\s*var\(--(?:font-reading|font-serif|r4e-serif)\)/);
  });
  check('R4 overlay token aliases and motion lifecycle contracts', () => {
    for (const token of ['--glass-chrome:', '--glass-panel:', '--spring:', '--bg-popover:', 'data-state="closing"']) assert.ok(css.includes(token), token);
    const closingBodies = [...css.matchAll(/[^{}]*\[data-state="closing"\][^{]*\{([^}]+)\}/g)].map((m) => m[1]);
    assert.ok(closingBodies.length > 0, 'missing [data-state="closing"] rules');
    const closingAnimations = closingBodies
      .map((body) => body.match(/animation(?:-name)?\s*:\s*([a-zA-Z0-9_-]+)\b/))
      .filter((m) => m && m[1] !== 'none')
      .map((m) => m[1]);
    assert.ok(closingAnimations.length > 0, 'closing state has no exit animation rule');
    for (const name of closingAnimations) assert.ok(new RegExp('@keyframes\\s+' + name + '\\b').test(css), 'missing @keyframes ' + name);
    assert.ok(mainSource.includes('./theme/tokens.css'), 'main.tsx must import ./theme/tokens.css');
    assert.ok(appSource.includes('data-mode={activeTab.mode}'));
    assert.ok(appSource.includes('useAnimatedPresence(exportOpen)'));
    assert.ok(appSource.includes('useAnimatedPresence(settingsOpen)'));
    assert.ok(appSource.includes('useMenuA11y(exportMenuRef'));
    assert.ok(appSource.includes('useModalA11y(settingsPopoverRef'));
  });
  check('R4 theme token relations, surface opacity and text contrast (tokens.css)', () => {
    const hexToRgb = (hex) => {
      const h = hex.replace('#', '');
      const f = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
      return [parseInt(f.slice(0, 2), 16), parseInt(f.slice(2, 4), 16), parseInt(f.slice(4, 6), 16)];
    };
    const themeVars = (theme) => {
      const bodies = [];
      for (const m of tokensCss.matchAll(/([^{}]+)\{([^}]*)\}/g)) if (m[1].includes('[data-theme="' + theme + '"]')) bodies.push(m[2]);
      assert.ok(bodies.length > 0, 'missing token blocks for ' + theme);
      return bodies.join('\n');
    };
    const tokenHex = (body, name) => {
      const m = body.match(new RegExp(name + ':\\s*(#[0-9a-fA-F]{3,8})\\b'));
      assert.ok(m, 'missing hex token ' + name);
      return hexToRgb(m[1]);
    };
    const popoverAlpha = (body) => {
      const m = body.match(/--bg-popover:\s*rgba?\(([^)]+)\)/i);
      assert.ok(m, 'missing --bg-popover rgba token');
      const parts = m[1].split(/[\s,/]+/).map((v) => parseFloat(v)).filter((n) => Number.isFinite(n));
      return parts.length >= 4 ? parts[3] : 1;
    };
    const relLum = ([r, g, b]) => {
      const lin = (v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4); };
      return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
    };
    const contrast = (a, b) => { const l1 = relLum(a), l2 = relLum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); };

    for (const theme of ['paper', 'night']) {
      const body = themeVars(theme);
      const bgPaper = tokenHex(body, '--bg-paper');
      const textPrimary = tokenHex(body, '--text-primary');
      const textSecondary = tokenHex(body, '--text-secondary');
      assert.ok(contrast(textPrimary, bgPaper) >= 4.5, theme + ' --text-primary on --bg-paper < 4.5');
      assert.ok(contrast(textSecondary, bgPaper) >= 4.5, theme + ' --text-secondary on --bg-paper < 4.5');
      assert.ok(popoverAlpha(body) >= 0.95, theme + ' --bg-popover alpha < 0.95');
    }
    const paperBody = themeVars('paper');
    const paperBg = tokenHex(paperBody, '--bg-paper');
    const shellBg = tokenHex(paperBody, '--bg-shell');
    const accent = tokenHex(paperBody, '--accent');
    assert.ok(paperBg[0] >= 246 && paperBg[1] >= 244 && paperBg[2] >= 236 && paperBg[0] >= paperBg[2], 'paper --bg-paper must be warm paper');
    assert.ok(shellBg[0] >= 230 && Math.max(...shellBg) - Math.min(...shellBg) <= 16 && shellBg[0] >= shellBg[2], 'paper --bg-shell must be neutral warm gray');
    assert.ok(paperBg[0] + paperBg[1] + paperBg[2] > shellBg[0] + shellBg[1] + shellBg[2], '--bg-paper must be lighter than --bg-shell');
    assert.ok(accent[2] > accent[0] + 30 && accent[1] > accent[0] && accent[2] > accent[1] + 15 && accent[1] - Math.max(accent[0], accent[2]) < -20, 'paper --accent must be indigo blue, not green');

    const nightBody = themeVars('night');
    for (const name of ['--bg-paper', '--bg-shell']) {
      const rgb = tokenHex(nightBody, name);
      const spread = Math.max(...rgb) - Math.min(...rgb);
      assert.ok(spread <= 18 && rgb[1] - rgb[0] <= 4 && rgb[0] >= rgb[1] - 2 && Math.max(...rgb) < 64, 'night ' + name + ' must be warm ink-black without green cast');
    }
    const nightAccent = tokenHex(nightBody, '--accent');
    assert.ok(nightAccent[1] - Math.max(nightAccent[0], nightAccent[2]) <= 20 && !(nightAccent[0] === 52 && nightAccent[1] === 199 && nightAccent[2] === 89), 'night --accent must not be neon green');

    assert.match(tokensCss, /--dn-tab-bg:\s*var\(--bg-paper\)/);
    assert.match(tokensCss, /--chrome-bg:\s*var\(--bg-shell\)/);
    assert.match(css, /\.command-dialog[^{]*\{[^}]*background(?:-color)?:\s*var\(--bg-popover\)/);
    assert.match(css, /\.settings-toggle[^{]*:checked[^{]*\{[^}]*background(?:-color)?:\s*var\(--accent\)/);
    assert.ok(!/\.settings-toggle[^{]*:checked[^{]*\{[^}]*#34c759/i.test(css), 'switch checked rule must not hardcode #34c759');
  });
  check('app artwork is local SVG without executable or remote assets', () => {
    assert.ok(brand.includes('viewBox="0 0 128 128"'));
    assert.ok(brand.includes('id="cobaltRim"') && brand.includes('id="brush"') && brand.includes('aria-label="Inkstone 青花瓷盘标识"'));
    assert.ok(!/<(?:script|image|foreignObject)\b/i.test(brand));
    assert.ok(!/href=["']https?:/i.test(brand));
  });
  check('list markers share the first text baseline without fixed offsets', () => {
    const row = editorCss.match(/\.ProseMirror \.list-item \{([^}]+)\}/)?.[1] ?? '';
    const wrapper = editorCss.match(/\.list-item > \.label-wrapper \{([^}]+)\}/)?.[1] ?? '';
    const label = editorCss.match(/\.list-item > \.label-wrapper > \.label \{([^}]+)\}/)?.[1] ?? '';
    assert.match(row, /align-items:\s*baseline/);
    for (const block of [wrapper, label]) {
      assert.match(block, /height:\s*auto/);
      assert.match(block, /padding:\s*0/);
      assert.match(block, /font:\s*inherit/);
      assert.ok(!block.includes('padding-top'));
    }
    assert.match(label, /width:\s*max-content/);
    assert.match(label, /white-space:\s*nowrap/);
  });
  check('list icons and heading content use the first line box', () => {
    const icon = editorCss.match(/\.list-item > \.label-wrapper > \.label svg \{([^}]+)\}/)?.[1] ?? '';
    const firstBlock = editorCss.match(/\.list-item > \.children > \.content-dom > :first-child \{([^}]+)\}/)?.[1] ?? '';
    assert.match(icon, /display:\s*inline-block/);
    assert.match(icon, /width:\s*0\.9em/);
    assert.match(icon, /vertical-align:\s*-0\.125em/);
    assert.match(firstBlock, /margin-top:\s*0/);
  });
  check('markdown outline excludes code fences', () => {
    const headings = extractOutline('```md\n# not a heading\n```\n\n# 第一章\n\n## 第二节');
    assert.deepEqual(headings.map(item => item.text), ['第一章', '第二节']);
  });
  check('frontmatter and draft storage remain lossless', () => {
    const markdown = '---\r\ntitle: 日常\r\n---\r\n\r\n# 正文\r\n';
    const split = splitFrontmatter(markdown);
    assert.equal(restoreFrontmatter(split.prefix, split.body), markdown);
    assert.equal(persistDraftsBestEffortSync([{ ...draft, savedContent: '\u0000' }]), true);
    assert.equal(loadDrafts()[0].content, draft.content);
    assert.ok(countText('今天是美好的一天。').words > 0);
  });
  await mkdir(path.join(root, 'docs'), { recursive: true });
  const report = { passed: checks.length, failed: 0, checks, limitations: ['This in-process file does not assert browser layout or native IPC.', 'Run ios-motion-e2e.py for browser motion and accessibility, then verify release WebView2 separately.'] };
  await writeFile(path.join(root, 'docs/ios-ui-check.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify({ passed: checks.length, failed: 0, report: 'docs/ios-ui-check.json' }));
} finally {
  await server.close();
}
