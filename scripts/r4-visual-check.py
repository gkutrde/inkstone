#!/usr/bin/env python3
"""R4 visual, contrast, geometry and keyboard QA on an isolated production snapshot.

The script serves the already-built `dist` directory over loopback HTTP, injects the
existing inert Tauri IPC mock, drives the real React UI with Playwright, saves PNGs,
and writes machine-readable evidence to `<out>/report.json`. It never builds or edits
the application. Exit code is 0 only when every required audit passes.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import re
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
INKSTONE = ROOT.parent
DEFAULT_OUT = INKSTONE / "analysis" / "r4-artifacts" / "w4-qa"
DEFAULT_DIST = DEFAULT_OUT / "dist"
WORKSPACE = "C:/workspace/夜航手记"
SCRIPT_VERSION = "1.1"

RICH_MD = r"""# 纸墨之间

清晨的光落在案头，像一层很薄的暖釉。我摊开昨夜写到一半的稿纸，听见楼下的早点铺推开卷帘门，金属的轻响从巷口一直滑到窗沿。新的一天并没有催促谁，只是把纸页照得更暖了一些。这一页用来检验编辑器里的**综合排版**：行内代码写作 `inkstone.render()`，参考资料放在[版式取样札记](https://example.com/typesetting)，其余仍交给行距与留白慢慢安排。为了让长段落有真实的重量，这里再写几句寻常的观察：杯沿的水汽向上散开，木桌的纹理从灯下伸向阴影，一支用到短短的铅笔安静地躺在书边。这些事情不值得郑重记录，却恰好组成一个上午。

## 结构与节奏

长文需要呼吸。标题落下时应当像在纸上轻轻顿笔，正文接续时又要回到稳定而温和的节奏。若层级之间只剩粗细的差别，阅读就会失去方向；若每个元素都抢着说话，纸面又会变得嘈杂。因此字重、字号、段距与墨色各有分寸，让目光知道先看哪里，也知道在哪里停一停。窗外的梧桐叶被风翻了一面，浅色的叶背忽明忽暗。我收回视线，继续在这一段里核对中文标点、行距与折行。行末不必强求齐整，段首缩进也不应打断视线，只要每一行都能自然地连接到下一行，阅读就有了不被察觉的顺畅。

### 字里行间

> 好的排版不替读者思考，只为每一次停顿留出恰当的空白。

> 引文之后的正文仍应回到同一种温度：清晰、安静，并且不急于证明自己。

### 清单与步骤

- 先确认纸色与墨色处在同一温度
- 再核对标题、正文与注释的层级
- 最后检查长行、代码与表格的边界

1. 打开文稿并等待编辑器就绪
2. 通读标题、引文和段落节奏
3. 核对清单、代码块与表格列宽

- [x] 核对三级标题层级与自动目录
- [x] 确认行内代码与链接融入正文
- [ ] 导出样张并复核纸面留白

## 一段可折叠的程序

```python
def weave_paper(rows: list[str], gap: int = 8) -> str:
    # 把零散的行编成一张有呼吸的纸
    folded = [row.strip() for row in rows if row.strip()]
    dividers = ["=" * min(len(row), 24) for row in folded]
    return ("\n" * gap).join(
        divider + "\n" + row for divider, row in zip(dividers, folded)
    )


if __name__ == "__main__":
    print(weave_paper(["纸色", "墨色", "留白"]))
```

## 版式对照表

| 层级 | 主要职责 | 校验重点 |
| --- | --- | --- |
| 一级标题 | 建立开篇语气 | 宋体标题与正文对齐 |
| 二级标题 | 划分长文节奏 | 段前留白与行高稳定 |

收束段回到纸面本身：**清楚、克制、耐读**。当所有标记都安静地各归其位，文字才真正站在读者面前。"
"""

MEDIA_MD = r"""# 排版校验手记

交稿之前，把版式、公式与校验脚本再核一遍。这份较短的手记特意放入行内代码 `render_digest("folio")`、一个可折叠的代码块与一张三列表格，用来观察不同内容混排时，纸面的节奏是否仍然统一。

## 渲染脚本

```jsx
export function Folio({ rows = [] }) {
  // annotate the folio index with warm ink
  const meta = { title: "folio", pages: 12, ready: true };
  const picks = rows.filter((row) => row.active && row.score >= 0.75);
  return <article className="folio" data-paper="warm">
    {picks.map((row, i) => <a key={i} href="/folio">{row.title}</a>)}
  </article>;
}
```

## 列宽观察

| 观测项 | 日间纸面 | 夜间墨玉 |
| --- | --- | --- |
| 正文墨色 | 温润而清晰 | 柔亮而不刺眼 |
| 表格边界 | 细线保持克制 | 不抢正文重心 |
| 行内代码 | 等宽且不跳行 | 与周围同坐一条基线 |

表格之后留出一小段空白，让视线从列与列之间回到连续的叙述：数据只是插曲，正文才是纸面的主旋律。"
"""

NOW = 1766400000000
FILES = {
    f"{WORKSPACE}/随笔/纸墨之间.md": RICH_MD,
    f"{WORKSPACE}/随笔/写给夜航的人.md": "# 写给夜航的人\n\n夜里醒来，听见远处的潮。城市把声音压得很低，只有浪一遍一遍，替沉默数着拍子。\n\n## 潮声与窗\n\n小时候住在离河很近的地方，夜里总能听见水拍岸的声音。\n\n> 我们并不是在黑暗里迷失，只是在等一束肯为自己停留的光。\n\n### 雨停之前\n\n雨停的时候，屋檐还在滴水。工整的句子里留着一点夜色的温度。",
    f"{WORKSPACE}/随笔/白瓷与月光.md": "# 白瓷与月光\n\n好的白瓷并不耀眼。它把光收进釉里，再慢慢还给你。\n\n## 釉色里的白\n\n甜白是暖的，影青是冷的。",
    f"{WORKSPACE}/笔记/排版校验手记.md": MEDIA_MD,
    f"{WORKSPACE}/器物志/景德镇的下午.md": "# 景德镇的下午\n\n巷子里的作坊都开着门。\n\n## 一束高白泥\n\n所谓手艺，不过是把急躁一点点磨掉。",
    f"{WORKSPACE}/十月书单.md": "# 十月书单\n\n- 《园冶》\n- 《陶庵梦忆》",
}
RECENT = [
    {"path": f"{WORKSPACE}/随笔/纸墨之间.md", "name": "纸墨之间.md", "at": NOW},
    {"path": f"{WORKSPACE}/笔记/排版校验手记.md", "name": "排版校验手记.md", "at": NOW - 3600000},
    {"path": f"{WORKSPACE}/随笔/写给夜航的人.md", "name": "写给夜航的人.md", "at": NOW - 86400000},
    {"path": f"{WORKSPACE}/随笔/白瓷与月光.md", "name": "白瓷与月光.md", "at": NOW - 172800000},
]
PREFS = {
    "theme": "paper", "fontSize": 17, "measure": 720,
    "showSidebar": True, "showOutline": True,
    "autoSave": True, "reduceTransparency": False,
    "fileBackups": True, "backupRetention": 10,
    "pdfPageSize": "a4", "pdfMarginMm": 16, "pdfWrapCode": False,
}

SHOT_NAMES = [
    "01-welcome-paper-1440.png",
    "02-rich-paper-1440.png",
    "03-command-paper-1440.png",
    "04-source-paper-1440.png",
    "05-settings-paper-1440.png",
    "06-stats-paper-1440.png",
    "07-focus-paper-1440.png",
    "08-media-paper-1440.png",
    "09-welcome-night-1440.png",
    "10-rich-night-1440.png",
    "11-command-night-1440.png",
    "12-source-night-1440.png",
    "13-settings-night-1440.png",
    "14-stats-night-1440.png",
    "15-focus-night-1440.png",
    "16-media-night-1440.png",
    "17-welcome-paper-980.png",
    "18-rich-paper-980.png",
    "19-settings-reduced-paper-1440.png",
    "20-command-reduced-paper-1440.png",
    "21-settings-reduced-night-1440.png",
    "22-command-reduced-night-1440.png",
    "23-command-reduced-motion-paper-1440.png",
    "24-settings-reduced-motion-paper-1440.png",
    "25-command-reduced-motion-night-1440.png",
    "26-settings-reduced-motion-night-1440.png",
]

AUDIT_JS = r"""() => {
  const round = (n, digits = 3) => Number.isFinite(Number(n)) ? Math.round(Number(n) * (10 ** digits)) / (10 ** digits) : null;
  const q = (selector, root = document) => root.querySelector(selector);
  const qa = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  let canvas = window.__r4qaCanvas;
  if (!canvas) {
    canvas = document.createElement('canvas');
    canvas.width = 1; canvas.height = 1;
    window.__r4qaCanvas = canvas;
  }
  const colorCtx = canvas.getContext('2d', { willReadFrequently: true });
  function rgba(value) {
    colorCtx.clearRect(0, 0, 1, 1);
    colorCtx.fillStyle = 'rgba(0, 0, 0, 0)';
    colorCtx.fillStyle = String(value || 'transparent');
    colorCtx.fillRect(0, 0, 1, 1);
    const p = colorCtx.getImageData(0, 0, 1, 1).data;
    return { r: p[0], g: p[1], b: p[2], a: p[3] / 255 };
  }
  function alphaOf(value) {
    const s = String(value || '').trim();
    if (!s || s === 'transparent') return 0;
    let m = s.match(/^rgba?\(([^)]+)\)$/i);
    if (m) {
      const parts = m[1].split(/[\s,\/]+/).filter(Boolean);
      if (parts.length >= 4) return Number(parts[3]);
      return 1;
    }
    m = s.match(/^color\(.*\/\s*([0-9.]+)(%?)\s*\)$/i);
    if (m) return Number(m[1]) / (m[2] ? 100 : 1);
    return rgba(s).a;
  }
  function over(fg, bg) {
    const a = fg.a + bg.a * (1 - fg.a);
    if (a <= 0.000001) return { r: 0, g: 0, b: 0, a: 0 };
    return {
      r: (fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a,
      g: (fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a,
      b: (fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a,
      a,
    };
  }
  function rgbText(c) { return 'rgb(' + Math.round(c.r) + ', ' + Math.round(c.g) + ', ' + Math.round(c.b) + ')'; }
  function luminance(c) {
    const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function contrast(a, b) {
    const l1 = luminance(a), l2 = luminance(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function visible(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 0.5 || r.height < 0.5) return false;
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.05) return false;
    }
    return true;
  }
  function cumulativeOpacity(el) {
    let o = 1;
    for (let e = el; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity || '1');
    return o;
  }
  function effectiveBg(el) {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const raw = getComputedStyle(e).backgroundColor;
      const c = rgba(raw);
      c.a = alphaOf(raw);
      if (c.a > 0.00001) layers.push(c);
      if (c.a >= 0.9999) break;
    }
    let out = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) out = over(layers[i], out);
    return out;
  }
  function rect(el) {
    const r = el.getBoundingClientRect();
    return { left: round(r.left, 2), top: round(r.top, 2), right: round(r.right, 2), bottom: round(r.bottom, 2), width: round(r.width, 2), height: round(r.height, 2) };
  }
  function textOf(el) { return String(el && el.textContent || '').replace(/\s+/g, ' ').trim(); }
  function durations(value) {
    return String(value || '').split(',').map((part) => {
      const s = part.trim();
      if (s.endsWith('ms')) return parseFloat(s) || 0;
      if (s.endsWith('s')) return (parseFloat(s) || 0) * 1000;
      return 0;
    });
  }
  function maxMotionMs(root) {
    let max = 0;
    for (const el of [root, ...qa('*', root)]) {
      const cs = getComputedStyle(el);
      for (const d of [...durations(cs.animationDuration), ...durations(cs.transitionDuration)]) if (d > max) max = d;
    }
    return round(max, 3);
  }

  // Root/app contract: these 19 semantic colours must resolve identically on both
  // theme mount points. raw computed custom properties are canonicalised by Chromium
  // (hex8 for alpha colours), so exact string equality is meaningful here.
  const THEME_COLOR_TOKENS = [
    '--bg-paper', '--bg-shell', '--bg-surface', '--bg-popover', '--bg-inset',
    '--text-primary', '--text-secondary', '--text-tertiary', '--accent', '--accent-ink',
    '--accent-soft', '--border-subtle', '--border-strong', '--paper', '--paper-back',
    '--ink', '--rule', '--chrome-bg', '--code-bg'
  ];
  const app = q('.app');
  const theme = app ? app.dataset.theme : null;
  const appInfo = {
    theme,
    classes: app ? app.className : null,
    reduceTransparency: !!(app && app.classList.contains('reduce-transparency')),
    hasFocusClass: !!(app && app.classList.contains('is-focus')),
    prefersReducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
    prefersReducedTransparency: matchMedia('(prefers-reduced-transparency: reduce)').matches,
    viewport: { width: innerWidth, height: innerHeight },
  };

  const de = document.documentElement;
  const overflow = {
    scrollWidth: de.scrollWidth, innerWidth, bodyScrollWidth: document.body.scrollWidth,
    overflow: de.scrollWidth - innerWidth, passed: de.scrollWidth <= innerWidth,
  };

  // .main-column may intentionally extend under the outline as a painted substrate at 980px.
  // Audit the actually visible content surface so that decorative underlay is not mistaken for occlusion.
  const panelDefs = [['sidebar', '.sidebar'], ['content surface', '.editor-viewport, .welcome'], ['outline', '.outline-panel']];
  const panels = [];
  for (const [name, selector] of panelDefs) {
    const el = q(selector);
    if (el && visible(el)) panels.push({ name, selector, rect: rect(el) });
  }
  const panelOverlaps = [];
  for (let i = 0; i < panels.length; i++) for (let j = i + 1; j < panels.length; j++) {
    const a = q(panels[i].selector).getBoundingClientRect();
    const b = q(panels[j].selector).getBoundingClientRect();
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (w > 1 && h > 1) panelOverlaps.push({ a: panels[i].name, b: panels[j].name, overlapWidth: round(w, 2), overlapHeight: round(h, 2) });
  }
  const overlays = [];
  for (const [name, selector] of [['settings', '.settings-popover[data-state="open"]'], ['command center', '.command-dialog[data-state="open"]']]) {
    const el = q(selector);
    if (el && visible(el)) {
      const r = el.getBoundingClientRect();
      const margin = 0.5;
      overlays.push({
        name, rect: rect(el),
        withinViewport: r.left >= -margin && r.top >= -margin && r.right <= innerWidth + margin && r.bottom <= innerHeight + margin,
      });
    }
  }
  const layout = {
    overflow, panels, panelOverlaps,
    panelOcclusionOk: panelOverlaps.length === 0,
    overlays, overlaysOk: overlays.every((o) => o.withinViewport),
  };

  const targets = [
    ['body paragraph', '.ProseMirror p'],
    ['sidebar filename', '.tree-row .tree-name'],
    ['outline item', '.outline-item .outline-item-text'],
    ['status bar text', '.statusbar > span:not(.statusbar-spacer)'],
    ['settings label', '.settings-popover .settings-label, .settings-popover .settings-toggle strong, .settings-popover .range-row > span, .settings-popover .pdf-settings-title, .settings-popover .pdf-settings-grid label > span'],
    ['command title', '.command-dialog .command-option strong'],
    ['command subtitle', '.command-dialog .command-option small'],
    ['command kbd', '.command-dialog kbd'],
  ];
  const contrastGroups = [];
  const contrastFailures = [];
  let contrastFailureCount = 0;
  for (const [group, selector] of targets) {
    const nodes = qa(selector).filter((el) => visible(el) && textOf(el).length > 0);
    if (!nodes.length) continue;
    const samples = nodes.map((el) => {
      const cs = getComputedStyle(el);
      const bg = effectiveBg(el);
      const fg0 = rgba(cs.color);
      fg0.a = Math.min(1, alphaOf(cs.color) * cumulativeOpacity(el));
      const fg = over(fg0, bg);
      const ratio = contrast(fg, bg);
      return { text: textOf(el).slice(0, 72), ratio: round(ratio, 3), rawRatio: ratio, foreground: rgbText(fg), background: rgbText(bg), rawForeground: cs.color, rawBackground: cs.backgroundColor };
    });
    let worst = samples[0];
    for (const s of samples) if (s.rawRatio < worst.rawRatio) worst = s;
    contrastGroups.push({ group, selector, count: nodes.length, worst: { text: worst.text, ratio: worst.ratio, foreground: worst.foreground, background: worst.background, rawForeground: worst.rawForeground } });
    for (const s of samples) if (s.rawRatio + 0.000001 < 4.5) {
      contrastFailureCount++;
      if (contrastFailures.length < 200) contrastFailures.push({ group, text: s.text, ratio: s.ratio, foreground: s.foreground, background: s.background, rawForeground: s.rawForeground, rawBackground: s.rawBackground });
    }
  }
  const contrastAudit = { groups: contrastGroups, failure_count: contrastFailureCount, failures: contrastFailures };

  let nightTokens = null;
  if (theme === 'night') {
    const cs = getComputedStyle(app || de);
    const read = (name) => {
      const raw = cs.getPropertyValue(name).trim();
      const c = rgba(raw);
      c.a = alphaOf(raw);
      return { name, raw, r: Math.round(c.r), g: Math.round(c.g), b: Math.round(c.b), alpha: round(c.a, 5), spread: Math.round(Math.max(c.r, c.g, c.b) - Math.min(c.r, c.g, c.b)), gMinusR: Math.round(c.g - c.r), valid: raw.length > 0 && c.a > 0.5 };
    };
    nightTokens = { bgPaper: read('--bg-paper'), bgShell: read('--bg-shell') };
  }

  const readThemeToken = (el, name) => {
    const raw = getComputedStyle(el).getPropertyValue(name).trim();
    const c = rgba(raw);
    c.a = alphaOf(raw);
    return { name, raw, rgb: rgbText(c), r: Math.round(c.r), g: Math.round(c.g), b: Math.round(c.b), alpha: round(c.a, 5), luminance: round(luminance(c), 6) };
  };
  const rootTokenValues = {};
  const appTokenValues = {};
  const rootTokenMismatches = [];
  for (const name of THEME_COLOR_TOKENS) {
    const htmlValue = readThemeToken(de, name);
    const appValue = readThemeToken(app || de, name);
    rootTokenValues[name] = htmlValue;
    appTokenValues[name] = appValue;
    if (htmlValue.raw !== appValue.raw) rootTokenMismatches.push({ name, documentElement: htmlValue.raw, app: appValue.raw });
  }
  const rootThemeTokens = {
    theme,
    html: rootTokenValues,
    app: appTokenValues,
    mismatches: rootTokenMismatches,
    nightRoot: theme === 'night' ? { bgPaper: rootTokenValues['--bg-paper'], bgShell: rootTokenValues['--bg-shell'] } : null,
  };

  // Every non-empty syntax span in every rich-text code block, measured on its
  // actual composited surface (including the active-line wash). No token is
  // filtered by class or by whether its colour came from a custom HighlightStyle.
  const codeTokenNodes = qa('.milkdown-code-block .cm-content span').filter((el) => visible(el) && textOf(el).length > 0);
  const codeTokenSamples = codeTokenNodes.map((el) => {
    const cs = getComputedStyle(el);
    const block = el.closest('.milkdown-code-block');
    const codeEditor = el.closest('.cm-editor');
    const bg = effectiveBg(el);
    const fg0 = rgba(cs.color);
    fg0.a = Math.min(1, alphaOf(cs.color) * cumulativeOpacity(el));
    const fg = over(fg0, bg);
    const ratio = contrast(fg, bg);
    return {
      text: textOf(el).slice(0, 80),
      className: String(el.className || ''),
      color: rgbText(fg),
      rawColor: cs.color,
      background: rgbText(bg),
      blockBackground: block ? getComputedStyle(block).backgroundColor : null,
      editorColor: codeEditor ? getComputedStyle(codeEditor).color : null,
      ratio: round(ratio, 3), rawRatio: ratio,
      activeLine: !!el.closest('.cm-line')?.classList.contains('cm-activeLine'),
    };
  });
  const codeTokens = {
    selector: '.milkdown-code-block .cm-content span',
    count: codeTokenSamples.length,
    distinctColors: [...new Set(codeTokenSamples.map((s) => s.rawColor))],
    samples: codeTokenSamples,
  };

  let command = null;
  const dialog = q('.command-dialog[data-state="open"]');
  if (dialog && visible(dialog)) {
    const pcs = getComputedStyle(dialog);
    const stackAlpha = (el) => {
      let transparent = 1;
      for (let e = el; e; e = e.parentElement) transparent *= Math.max(0, 1 - alphaOf(getComputedStyle(e).backgroundColor));
      return round(1 - transparent, 6);
    };
    const items = qa('.command-option', dialog).filter(visible).map((el) => {
      const cs = getComputedStyle(el);
      return { text: textOf(el).slice(0, 60), ownAlpha: round(alphaOf(cs.backgroundColor), 6), effectiveAlpha: stackAlpha(el), background: cs.backgroundColor };
    });
    const row = q('.command-search-row', dialog);
    const relatedButtons = qa('button').filter((b) => b.closest('.command-backdrop') || /command/i.test(String(b.className || '')));
    const offendingButtons = relatedButtons.filter((b) => textOf(b).includes('⌘')).map((b) => textOf(b).slice(0, 80));
    const minItemEffective = items.length ? Math.min(...items.map((i) => i.effectiveAlpha)) : null;
    const minItemOwn = items.length ? Math.min(...items.map((i) => i.ownAlpha)) : null;
    command = {
      panel: { background: pcs.backgroundColor, ownAlpha: round(alphaOf(pcs.backgroundColor), 6), effectiveAlpha: stackAlpha(dialog), backdropFilter: pcs.backdropFilter },
      items, minItemEffectiveAlpha: minItemEffective, minItemOwnAlpha: minItemOwn,
      glyph: {
        searchRowText: textOf(row), searchRowHasCommandMark: textOf(row).includes('⌘'),
        relatedButtonCount: relatedButtons.length, offendingButtons,
        kbdTexts: qa('kbd', dialog).map(textOf),
      },
      maxMotionMs: maxMotionMs(dialog),
    };
  }

  let settings = null;
  const popover = q('.settings-popover[data-state="open"]');
  if (popover && visible(popover)) {
    const pcs = getComputedStyle(popover);
    const toggles = qa('.settings-toggle', popover).map((label) => {
      const input = q('input[role="switch"]', label);
      if (!input) return { label: textOf(label), missingInput: true };
      const cs = getComputedStyle(input);
      const before = getComputedStyle(input, '::before');
      const after = getComputedStyle(input, '::after');
      return {
        label: textOf(q('strong', label)), checked: !!input.checked,
        backgroundColor: cs.backgroundColor, backgroundColorParsed: rgba(cs.backgroundColor), ownAlpha: round(alphaOf(cs.backgroundColor), 6),
        beforeBackground: before.backgroundColor, afterBackground: after.backgroundColor,
        beforeColor: before.color, afterColor: after.color, boxShadow: cs.boxShadow,
      };
    });
    settings = {
      toggles, background: pcs.backgroundColor, ownAlpha: round(alphaOf(pcs.backgroundColor), 6),
      backdropFilter: pcs.backdropFilter, maxMotionMs: maxMotionMs(popover),
    };
  }

  let source = null;
  const cm = q('.source-editor-shell .cm-editor');
  if (cm && visible(cm)) {
    const content = q('.cm-content', cm);
    const fontFamily = content ? getComputedStyle(content).fontFamily : '';
    const lower = fontFamily.toLowerCase();
    const monoTerms = ['cascadia', 'consolas', 'jetbrains mono', 'monospace'];
    const serifTerms = ['simsun', '宋体', 'nsimsun', 'songti', 'source han serif', 'noto serif cjk'];
    let monoIndex = Infinity, monoTerm = null;
    for (const term of monoTerms) { const idx = lower.indexOf(term); if (idx >= 0 && idx < monoIndex) { monoIndex = idx; monoTerm = term; } }
    let serifIndex = Infinity, serifTerm = null;
    for (const term of serifTerms) { const idx = lower.indexOf(term); if (idx >= 0 && idx < serifIndex) { serifIndex = idx; serifTerm = term; } }
    const lines = qa('.cm-line', cm).filter(visible);
    const sizes = [...new Set(lines.map((el) => round(parseFloat(getComputedStyle(el).fontSize), 3)).filter((n) => Number.isFinite(n)))].sort((a, b) => a - b);
    const spread = sizes.length ? round(Math.max(...sizes) - Math.min(...sizes), 3) : null;
    const numbers = qa('.cm-lineNumbers .cm-gutterElement', cm).filter((el) => visible(el) && /\d/.test(textOf(el)));
    const folds = qa('.cm-foldGutter .cm-gutterElement', cm).filter(visible);
    const markers = qa('.cm-fold-chevron', cm).filter(visible);
    const maxLineRight = numbers.length ? Math.max(...numbers.map((el) => el.getBoundingClientRect().right)) : null;
    const minFoldLeft = folds.length ? Math.min(...folds.map((el) => el.getBoundingClientRect().left)) : null;
    const lineNumberRects = numbers.slice(0, 2).concat(numbers.length > 2 ? numbers.slice(-1) : []).map(rect);
    const foldRects = folds.slice(0, 2).map(rect);
    const markerRects = markers.slice(0, 3).map(rect);
    source = {
      fontFamily, matchedMonoTerm: monoTerm, monoIndex: Number.isFinite(monoIndex) ? monoIndex : null,
      matchedSerifTerm: serifTerm, serifIndex: Number.isFinite(serifIndex) ? serifIndex : null,
      monoPresent: Number.isFinite(monoIndex), serifBeforeMono: Number.isFinite(serifIndex) && serifIndex < monoIndex,
      fontOk: Number.isFinite(monoIndex) && !(Number.isFinite(serifIndex) && serifIndex < monoIndex),
      lineCount: lines.length, fontSizes: sizes, fontSizeSpread: spread, fontSizeOk: sizes.length > 0 && spread < 0.5,
      sampleLines: lines.slice(0, 3).map((el) => ({ text: textOf(el).slice(0, 58), fontSize: getComputedStyle(el).fontSize, lineHeight: getComputedStyle(el).lineHeight, fontFamily: getComputedStyle(el).fontFamily })),
      lineNumberCount: numbers.length, lineNumberRects,
      foldGutterCount: folds.length, foldGutterRects: foldRects, foldMarkerCount: markers.length, foldMarkerRects: markerRects,
      maxLineNumberRight: round(maxLineRight, 3), minFoldGutterLeft: round(minFoldLeft, 3),
      gutterGap: Number.isFinite(maxLineRight) && Number.isFinite(minFoldLeft) ? round(minFoldLeft - maxLineRight, 3) : null,
      gutterNonOverlap: Number.isFinite(maxLineRight) && Number.isFinite(minFoldLeft) && minFoldLeft >= maxLineRight - 1,
    };
  }

  let inventory = null;
  const pm = q('.milkdown .ProseMirror');
  if (pm) {
    const preCount = qa('pre', pm).length;
    const wrapperCount = qa('.milkdown-code-block', pm).length;
    // Milkdown/Crepe wraps each list item in a div, so direct-child selectors miss them.
    // Tables also include an empty hidden drag-preview; count only tables that own rows.
    const listItems = qa('li.list-item', pm);
    const labelClass = (li) => String(q('.label-wrapper .milkdown-icon.label', li)?.className || '');
    const taskItems = listItems.filter((li) => /\b(checked|unchecked)\b/.test(labelClass(li)));
    const orderedItems = listItems.filter((li) => li.closest('ol'));
    const bulletItems = listItems.filter((li) => li.closest('ul') && !/\b(checked|unchecked)\b/.test(labelClass(li)));
    const contentTables = qa('table', pm).filter((table) => qa('tr', table).length > 0);
    const rows = contentTables.flatMap((table) => qa('tr', table));
    const firstRow = rows.length ? rows[0] : null;
    inventory = {
      h1: qa('h1', pm).length, h2: qa('h2', pm).length, h3: qa('h3', pm).length,
      paragraphs: qa('p', pm).length, blockquotes: qa('blockquote', pm).length,
      strong: qa('strong', pm).length, links: qa('a[href]', pm).length,
      inlineCode: qa('code', pm).filter((el) => !el.closest('pre') && !el.closest('.milkdown-code-block')).length,
      codeBlocks: wrapperCount > 0 ? wrapperCount : preCount, preCount, codeBlockWrapperCount: wrapperCount,
      tables: contentTables.length, tableRows: rows.length,
      tableColumns: firstRow ? qa(':scope > th, :scope > td', firstRow).length : 0,
      unorderedLists: qa('ul', pm).length, unorderedItems: bulletItems.length,
      orderedLists: qa('ol', pm).length, orderedItems: orderedItems.length,
      taskItems: taskItems.length, taskChecked: taskItems.filter((li) => /\bchecked\b/.test(labelClass(li))).length,
      taskUnchecked: taskItems.filter((li) => /\bunchecked\b/.test(labelClass(li))).length,
      taskCheckboxes: taskItems.length, nativeTaskInputs: qa('input[type="checkbox"]', pm).length,
      headings: qa('h1, h2, h3', pm).map(textOf),
    };
  }

  return { app: appInfo, layout, contrast: contrastAudit, nightTokens, rootThemeTokens, codeTokens, command, settings, source, inventory };
}"""


def wait_until(page, expression, timeout=8000, interval=120, arg=None):
    deadline = time.monotonic() + timeout / 1000
    last = None
    while time.monotonic() < deadline:
        try:
            last = page.evaluate(expression, arg)
            if last:
                return last
        except Exception as exc:  # page may briefly navigate during a mode switch
            last = str(exc)
        page.wait_for_timeout(interval)
    raise TimeoutError(f"condition not reached: {expression} (last={last!r})")


def normalized_text(value):
    return re.sub(r"\s+", "", value.replace("\u200b", "").replace("\ufeff", ""))


def build_seed(mock):
    seed = "\n".join([
        "window.__PERF_FS = " + json.dumps(FILES, ensure_ascii=False) + ";",
        "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE, ensure_ascii=False) + ";",
        "localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE, ensure_ascii=False) + ");",
        "localStorage.setItem('inkstone.workspaces.v1', JSON.stringify([" + json.dumps(WORKSPACE, ensure_ascii=False) + "]));",
        "localStorage.setItem('inkstone.settings.v1', JSON.stringify(" + json.dumps(PREFS, ensure_ascii=False) + "));",
        "localStorage.setItem('inkstone.recent.v1', JSON.stringify(" + json.dumps(RECENT, ensure_ascii=False) + "));",
        "localStorage.removeItem('inkstone.drafts.v1');",
        "localStorage.removeItem('inkstone.command.recent.v1');",
    ])
    return seed + "\n" + mock


class QuietStaticHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def active_descriptor(page):
    return page.evaluate("""() => {
      const el = document.activeElement;
      if (!el) return null;
      return { tag: el.tagName, id: el.id || null, classes: String(el.className || '').slice(0, 180), role: el.getAttribute('role'), title: el.getAttribute('title'), ariaLabel: el.getAttribute('aria-label'), placeholder: el.getAttribute('placeholder'), text: String(el.textContent || '').trim().slice(0, 70), insideCommand: !!el.closest('.command-backdrop'), insideSettings: !!el.closest('.settings-popover'), insideClosingOverlay: !!el.closest('[data-state="closing"], [aria-hidden="true"]') };
    }""")


def chrome_visibility(page):
    return page.evaluate("""() => {
      const out = {};
      for (const [key, selector] of Object.entries({header: '.app-header', sidebar: '.sidebar', toolbar: '.document-toolbar', outline: '.outline-panel', statusbar: '.statusbar'})) {
        const el = document.querySelector(selector);
        if (!el) { out[key] = {visible: false, missing: true}; continue; }
        const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
        out[key] = {visible: r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && Number(cs.opacity) > 0.05, width: Math.round(r.width), height: Math.round(r.height), display: cs.display, visibility: cs.visibility, opacity: cs.opacity};
      }
      return out;
    }""")


def main():
    parser = argparse.ArgumentParser(description="R4 visual QA on a static Inkstone snapshot")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="artifact output directory (default: ../analysis/r4-artifacts/w4-qa)")
    parser.add_argument("--dist", type=Path, default=DEFAULT_DIST, help="already-built static dist directory (default: <out>/dist)")
    args = parser.parse_args()
    out = args.out.resolve()
    dist = args.dist.resolve()
    shots_dir = out / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    if not (dist / "index.html").is_file():
        print(f"FATAL: static snapshot is missing: {dist / 'index.html'}", file=sys.stderr)
        return 2
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    seed = build_seed(mock)

    report = {
        "meta": {"script": str(Path(__file__).resolve()), "version": SCRIPT_VERSION, "started_utc": datetime.now(timezone.utc).isoformat(), "dist": str(dist), "out": str(out), "screenshot_size": [1440, 900], "small_size": [980, 640], "browser": "Playwright Chromium headless (Python)", "fixture": {"workspace": WORKSPACE, "files": list(FILES), "prefs": PREFS}},
        "shots": [], "scenes": {}, "supplemental_code_audits": [], "pageerrors": [], "console_errors": [], "console_warnings": [], "keyboard": {}, "assertions": {}, "fatal": None,
    }
    state = {"label": "init", "page": None}
    report_errors = report

    def on_pageerror(error):
        report_errors["pageerrors"].append({"context": state["label"], "message": str(error), "stack": getattr(error, "stack", None)})

    def on_console(message):
        if message.type == "error":
            report_errors["console_errors"].append({"context": state["label"], "text": message.text, "location": message.location})
        elif message.type == "warning":
            report_errors["console_warnings"].append({"context": state["label"], "text": message.text})

    def audit(page):
        return page.evaluate(AUDIT_JS)

    def set_theme(page, wanted):
        for _ in range(4):
            current = page.evaluate("document.querySelector('.app')?.dataset.theme")
            if current == wanted:
                page.wait_for_timeout(220)
                return
            page.locator("button[title^='切换主题']").click()
            page.wait_for_timeout(260)
        current = page.evaluate("document.querySelector('.app')?.dataset.theme")
        raise RuntimeError(f"theme did not switch to {wanted!r}; actual={current!r}")

    def capture(page, name, scenario):
        page.wait_for_timeout(360)
        path = shots_dir / name
        page.screenshot(path=str(path), full_page=False)
        data = audit(page)
        actual_theme = data["app"]["theme"]
        report["shots"].append({"name": name, "path": str(path), "width": data["app"]["viewport"]["width"], "height": data["app"]["viewport"]["height"], "theme": actual_theme, "scenario": scenario, "bytes": path.stat().st_size})
        report["scenes"][name] = {"path": str(path), "scenario": scenario, "theme": actual_theme, **data}
        print(f"SHOT {name} theme={actual_theme} size={path.stat().st_size}", flush=True)
        return data

    def wait_rich(page, title):
        page.wait_for_selector(".milkdown .ProseMirror", timeout=30000)
        wait_until(page, "(title) => (document.querySelector('.milkdown .ProseMirror h1')?.textContent || '').includes(title)", arg=title, timeout=20000)
        page.wait_for_timeout(900)

    def close_with_escape(page, selector):
        page.keyboard.press("Escape")
        page.wait_for_selector(selector, state="detached", timeout=6000)
        page.wait_for_timeout(220)

    def open_context(browser, width, height, label):
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, locale="zh-CN")
        context.set_default_timeout(18000)
        context.add_init_script(seed)
        page = context.new_page()
        state["label"] = label
        page.on("pageerror", on_pageerror)
        page.on("console", on_console)
        page.goto(url, wait_until="networkidle", timeout=40000)
        page.wait_for_selector(".app", timeout=20000)
        page.wait_for_timeout(420)
        return context, page

    def open_settings(page):
        page.locator("button[title='偏好设置']").click()
        page.wait_for_selector(".settings-popover[data-state='open']", timeout=8000)
        page.wait_for_timeout(460)

    def open_command_ctrl_k(page):
        page.keyboard.press("Control+k")
        page.wait_for_selector(".command-dialog[data-state='open']", timeout=8000)
        page.wait_for_timeout(320)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietStaticHandler, directory=str(dist)))
    server_thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    server_thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    report["meta"]["url"] = url
    report["meta"]["server"] = "in-process ThreadingHTTPServer serving static dist; no external dev server"
    browser = None
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--force-color-profile=srgb"])
            # ---------- primary 1440x900, both themes ----------
            ctx, page = open_context(browser, 1440, 900, "main-1440")
            state["page"] = page
            page.wait_for_selector(".welcome", timeout=20000)
            page.wait_for_timeout(400)
            capture(page, "01-welcome-paper-1440.png", "welcome")
            set_theme(page, "night")
            capture(page, "09-welcome-night-1440.png", "welcome")
            set_theme(page, "paper")
            page.locator(".tree-row", has_text="纸墨之间.md").first.click()
            wait_rich(page, "纸墨之间")
            for theme in ("paper", "night"):
                state["label"] = f"main-1440-{theme}"
                set_theme(page, theme)
                capture(page, "02-rich-paper-1440.png" if theme == "paper" else "10-rich-night-1440.png", "rich editor")
                # Command center via the keyboard path.
                page.evaluate("() => document.querySelector('.ProseMirror')?.focus({preventScroll: true})")
                focus_before = active_descriptor(page)
                if theme == "paper":
                    report["keyboard"]["command"] = {"focus_before": focus_before}
                open_command_ctrl_k(page)
                if theme == "paper":
                    report["keyboard"]["command"]["opened"] = True
                    report["keyboard"]["command"]["active_before"] = page.locator(".command-option.is-active").get_attribute("id")
                capture(page, "03-command-paper-1440.png" if theme == "paper" else "11-command-night-1440.png", "command center")
                if theme == "paper":
                    page.keyboard.press("ArrowDown")
                    page.wait_for_timeout(180)
                    active_after = page.locator(".command-option.is-active").get_attribute("id")
                    report["keyboard"]["command"]["active_after_arrow_down"] = active_after
                    report["keyboard"]["command"]["moved"] = bool(active_after and active_after != report["keyboard"]["command"]["active_before"])
                close_with_escape(page, ".command-backdrop")
                if theme == "paper":
                    after_close = active_descriptor(page)
                    report["keyboard"]["command"].update({"closed_with_escape": page.locator(".command-dialog").count() == 0, "focus_after": after_close, "focus_not_in_hidden_overlay": not bool(after_close and after_close.get("insideClosingOverlay")), "reasonable_focus": bool(after_close and (after_close.get("classes", "").find("ProseMirror") >= 0 or after_close.get("classes", "").find("command-trigger") >= 0 or after_close.get("tag") in ("BODY", "MAIN"))) })
                # Ctrl+E to source and back.
                before_text = None
                if theme == "paper":
                    before_text = page.locator(".ProseMirror").inner_text()
                page.keyboard.press("Control+e")
                page.wait_for_selector(".source-editor-shell .cm-editor", timeout=20000)
                page.wait_for_timeout(620)
                if theme == "paper":
                    report["keyboard"]["source"] = {"entered_source": True}
                    report["keyboard"]["source"]["source_markdown_chars"] = page.locator(".cm-content").inner_text()
                    report["keyboard"]["source"]["source_markdown_length"] = len(report["keyboard"]["source"]["source_markdown_chars"])
                capture(page, "04-source-paper-1440.png" if theme == "paper" else "12-source-night-1440.png", "source editor")
                page.keyboard.press("Control+e")
                page.wait_for_selector(".milkdown .ProseMirror", timeout=25000)
                page.wait_for_selector(".source-editor-shell .cm-editor", state="detached", timeout=10000)
                page.wait_for_timeout(750)
                if theme == "paper":
                    after_text = page.locator(".ProseMirror").inner_text()
                    before_core = normalized_text(before_text)
                    after_core = normalized_text(after_text)
                    missing = [marker for marker in ("纸墨之间", "结构与节奏", "字里行间", "inkstone.render()", "weave_paper", "版式对照表", "宋体标题与正文对齐") if normalized_text(marker) not in after_core]
                    report["keyboard"]["source"].update({"returned_to_rich": True, "before_core_chars": len(before_core), "after_core_chars": len(after_core), "roundtrip_text_equal": before_core == after_core, "missing_markers": missing})
                # Settings popover.
                open_settings(page)
                capture(page, "05-settings-paper-1440.png" if theme == "paper" else "13-settings-night-1440.png", "settings popover")
                close_with_escape(page, ".settings-popover")
                # Statistics tab already shows the outline in the rich shot.
                page.locator("#outline-tab-info").click()
                page.wait_for_selector(".outline-info", state="visible", timeout=6000)
                page.wait_for_timeout(260)
                capture(page, "06-stats-paper-1440.png" if theme == "paper" else "14-stats-night-1440.png", "outline statistics")
                page.locator("#outline-tab-toc").click()
                page.wait_for_timeout(220)
                # Focus mode via Ctrl+Shift+D.
                page.keyboard.press("Control+Shift+d")
                wait_until(page, "() => document.querySelector('.app')?.classList.contains('is-focus')")
                page.wait_for_timeout(420)
                capture(page, "07-focus-paper-1440.png" if theme == "paper" else "15-focus-night-1440.png", "focus mode")
                if theme == "paper":
                    report["keyboard"]["focus"] = {"entered_with_shortcut": True, "chrome_in_focus_mode": chrome_visibility(page)}
                escaped = False
                if theme == "paper":
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(380)
                    escaped = not page.evaluate("document.querySelector('.app')?.classList.contains('is-focus')")
                    report["keyboard"]["focus"]["escape_exited_focus"] = escaped
                    if escaped:
                        page.keyboard.press("Control+Shift+d")
                        wait_until(page, "() => document.querySelector('.app')?.classList.contains('is-focus')")
                page.keyboard.press("Control+Shift+d")
                wait_until(page, "() => !document.querySelector('.app')?.classList.contains('is-focus')")
                page.wait_for_timeout(460)
                if theme == "paper":
                    report["keyboard"]["focus"]["exited_with_shortcut"] = True
                    report["keyboard"]["focus"]["chrome_after_exit"] = chrome_visibility(page)
            # Media-rich document containing code, table and inline code.
            set_theme(page, "paper")
            page.locator(".tree-row", has_text="排版校验手记.md").first.click()
            wait_rich(page, "排版校验手记")
            set_theme(page, "paper")
            capture(page, "08-media-paper-1440.png", "media document")
            set_theme(page, "night")
            capture(page, "16-media-night-1440.png", "media document")
            ctx.close()

            # ---------- minimum supported 980x640 (paper welcome and editor) ----------
            ctx, page = open_context(browser, 980, 640, "small-980")
            state["page"] = page
            page.wait_for_selector(".welcome", timeout=20000)
            capture(page, "17-welcome-paper-980.png", "welcome at minimum window")
            page.locator(".tree-row", has_text="纸墨之间.md").first.click()
            wait_rich(page, "纸墨之间")
            capture(page, "18-rich-paper-980.png", "rich editor at minimum window")
            ctx.close()

            # ---------- reduced transparency toggle ----------
            ctx, page = open_context(browser, 1440, 900, "reduced-transparency")
            state["page"] = page
            page.wait_for_selector(".welcome", timeout=20000)
            page.locator(".tree-row", has_text="纸墨之间.md").first.click()
            wait_rich(page, "纸墨之间")
            open_settings(page)
            reduce_switch = page.locator(".settings-toggle", has_text="减少透明效果").locator("input[role='switch']")
            if not reduce_switch.is_checked():
                reduce_switch.check()
            wait_until(page, "() => document.querySelector('.app')?.classList.contains('reduce-transparency')")
            page.wait_for_timeout(420)
            capture(page, "19-settings-reduced-paper-1440.png", "reduced transparency settings")
            close_with_escape(page, ".settings-popover")
            open_command_ctrl_k(page)
            capture(page, "20-command-reduced-paper-1440.png", "reduced transparency command")
            close_with_escape(page, ".command-backdrop")
            set_theme(page, "night")
            open_settings(page)
            capture(page, "21-settings-reduced-night-1440.png", "reduced transparency settings")
            close_with_escape(page, ".settings-popover")
            open_command_ctrl_k(page)
            capture(page, "22-command-reduced-night-1440.png", "reduced transparency command")
            close_with_escape(page, ".command-backdrop")
            ctx.close()

            # ---------- system prefers-reduced-motion: reduce ----------
            ctx, page = open_context(browser, 1440, 900, "reduced-motion")
            state["page"] = page
            page.wait_for_selector(".welcome", timeout=20000)
            page.locator(".tree-row", has_text="纸墨之间.md").first.click()
            wait_rich(page, "纸墨之间")
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_timeout(220)
            for theme in ("paper", "night"):
                set_theme(page, theme)
                open_command_ctrl_k(page)
                capture(page, "23-command-reduced-motion-paper-1440.png" if theme == "paper" else "25-command-reduced-motion-night-1440.png", "reduced motion command")
                close_with_escape(page, ".command-backdrop")
                open_settings(page)
                capture(page, "24-settings-reduced-motion-paper-1440.png" if theme == "paper" else "26-settings-reduced-motion-night-1440.png", "reduced motion settings")
                close_with_escape(page, ".settings-popover")
            ctx.close()

            # ---------- lazily mounted rich-editor code: Python fixture ----------
            # The rich Python code block sits below the 900px fold at capture time.
            # Scroll it into view, let Crepe mount its nested CodeMirror, then measure
            # every rendered span in both themes without changing the archived shots.
            ctx, page = open_context(browser, 1440, 900, 'rich-python-code-tokens')
            state['page'] = page
            page.locator('.tree-row', has_text='纸墨之间.md').first.click()
            wait_rich(page, '纸墨之间')
            for theme in ('paper', 'night'):
                set_theme(page, theme)
                block = page.locator('.milkdown-code-block').first
                block.scroll_into_view_if_needed()
                wait_until(page, "() => !!document.querySelector('.milkdown-code-block .cm-content span')", timeout=12000)
                page.wait_for_timeout(650)
                data = audit(page)
                closeup = shots_dir / f'code-rich-python-{theme}-closeup.png'
                block.screenshot(path=str(closeup))
                report['supplemental_code_audits'].append({'scene': 'rich-python-' + theme, 'theme': theme, 'codeTokens': data['codeTokens'], 'screenshot': str(closeup)})
                print(f"CODE-AUDIT rich-python-{theme} spans={data['codeTokens']['count']} screenshot={closeup.name}", flush=True)
            ctx.close()
            browser.close()
            browser = None
    except Exception:
        report["fatal"] = traceback.format_exc()
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
        state["page"] = None

    # ------------------------------------------------ aggregate assertions ------------------------------------------------
    scenes = report["scenes"]
    assertions = report["assertions"]

    def record(check_id, title, passed, details):
        assertions[check_id] = {"title": title, "passed": bool(passed), "details": details}

    errors_ok = not report["pageerrors"] and not report["console_errors"]
    record("1-runtime-errors", "pageerror=0 and console error=0", errors_ok, {"pageerror_count": len(report["pageerrors"]), "console_error_count": len(report["console_errors"]), "pageerrors": report["pageerrors"], "console_errors": report["console_errors"], "ignored_console_warning_count": len(report["console_warnings"])})

    overflow_fail = [{"scene": n, **s["layout"]["overflow"]} for n, s in scenes.items() if not s["layout"]["overflow"]["passed"]]
    overlay_rows = []
    overlay_fail = []
    for n, s in scenes.items():
        for o in s["layout"]["overlays"]:
            row = {"scene": n, "overlay": o["name"], "rect": o["rect"], "withinViewport": o["withinViewport"]}
            overlay_rows.append(row)
            if not o["withinViewport"]:
                overlay_fail.append(row)
    panel_overlaps = [{"scene": n, "overlaps": s["layout"]["panelOverlaps"]} for n, s in scenes.items() if s["layout"]["panelOverlaps"]]
    geometry_ok = not overflow_fail and not overlay_fail and not panel_overlaps
    record("2-overflow-geometry", "No page-level horizontal overflow; key panels do not overlap; overlays stay inside viewport", geometry_ok, {"audited_scenes": len(scenes), "max_overflow_px": max([s["layout"]["overflow"]["overflow"] for s in scenes.values()] or [0]), "overflow_failures": overflow_fail, "panel_overlap_failures": panel_overlaps, "overlay_failures": overlay_fail, "overlays": overlay_rows})

    required_groups = ["body paragraph", "sidebar filename", "outline item", "status bar text", "settings label", "command title", "command subtitle", "command kbd"]
    worst_index = {}
    contrast_failures = []
    for n, s in scenes.items():
        theme = s["theme"]
        c = s["contrast"]
        for f in c["failures"]:
            contrast_failures.append({"scene": n, "theme": theme, **f})
        for group in c["groups"]:
            key = theme + " | " + group["group"]
            w = group["worst"]
            if key not in worst_index or w["ratio"] < worst_index[key]["ratio"]:
                worst_index[key] = {"theme": theme, "group": group["group"], "scene": n, "count": group["count"], **w}
    expected_keys = [theme + " | " + group for theme in ("paper", "night") for group in required_groups]
    missing_groups = [key for key in expected_keys if key not in worst_index]
    contrast_ok = not contrast_failures and not missing_groups
    record("3-contrast", "All required readable text groups are >= 4.5:1 using computed foreground and effective composited background", contrast_ok, {"threshold": 4.5, "formula": "WCAG relative luminance, alpha-composited foreground/background; see AUDIT_JS", "audited_scenes": len(scenes), "worst_by_theme_group": list(worst_index.values()), "missing_theme_groups": missing_groups, "failure_count": len(contrast_failures), "failures": contrast_failures[:80]})

    command_rows = []
    command_fail = []
    for n, s in scenes.items():
        cmd = s.get("command")
        if not cmd:
            continue
        panel = cmd["panel"]
        row = {"scene": n, "theme": s["theme"], "panel_background": panel["background"], "panel_own_alpha": panel["ownAlpha"], "panel_effective_alpha": panel["effectiveAlpha"], "min_list_item_own_alpha": cmd["minItemOwnAlpha"], "min_list_item_effective_alpha": cmd["minItemEffectiveAlpha"], "list_item_count": len(cmd["items"]), "backdrop_filter": panel["backdropFilter"], "search_row_text": cmd["glyph"]["searchRowText"], "search_row_has_command_glyph": cmd["glyph"]["searchRowHasCommandMark"], "command_button_count_checked": cmd["glyph"]["relatedButtonCount"], "offending_button_texts": cmd["glyph"]["offendingButtons"], "kbd_texts": cmd["glyph"]["kbdTexts"]}
        command_rows.append(row)
        alpha_ok = panel["ownAlpha"] >= 0.95 - (1 / 255) and panel["effectiveAlpha"] >= 0.95 - (1 / 255) and cmd["minItemEffectiveAlpha"] is not None and cmd["minItemEffectiveAlpha"] >= 0.95 - (1 / 255)
        glyph_ok = not cmd["glyph"]["searchRowHasCommandMark"] and not cmd["glyph"]["offendingButtons"]
        if not (alpha_ok and glyph_ok):
            command_fail.append({"scene": n, "alpha_ok": alpha_ok, "glyph_ok": glyph_ok})
    if not command_rows:
        command_fail.append("no command-center scenes audited")
    record("4-command-opaque-no-command-glyph", "Command center effective background alpha >= 0.95; no misleading ⌘ text in search row or command buttons", not command_fail, {"alpha_threshold": 0.95, "alpha_tolerance_for_8bit_css_computation": round(1 / 255, 6), "failures": command_fail, "scenes": command_rows})

    switch_rows = []
    switch_fail = []
    required_switch_labels = ("自动保存", "保存前文件备份")
    for n, s in scenes.items():
        settings = s.get("settings")
        if not settings:
            continue
        present = {t.get("label"): t for t in settings["toggles"]}
        missing = [label for label in required_switch_labels if label not in present or not present[label].get("checked")]
        paints = []
        for t in settings["toggles"]:
            if not t.get("checked"):
                continue
            for source in ("backgroundColor", "beforeBackground", "afterBackground"):
                raw = t.get(source)
                if not raw or raw == "rgba(0, 0, 0, 0)":
                    continue
                p = t["backgroundColorParsed"] if source == "backgroundColor" else None
                if p is None:
                    # Pseudo backgrounds are RGB(A); use the page's computed numeric channels.
                    m = re.match(r"rgba?\(([^)]+)\)", raw)
                    vals = [float(v) for v in re.split(r"[\s,/]+", m.group(1).strip()) if v] if m else [0, 0, 0, 0]
                    p = {"r": vals[0] if len(vals) > 0 else 0, "g": vals[1] if len(vals) > 1 else 0, "b": vals[2] if len(vals) > 2 else 0, "a": vals[3] if len(vals) > 3 else 1}
                if p.get("a", 1) <= 0.001:
                    continue
                r, g, b = int(round(p["r"])), int(round(p["g"])), int(round(p["b"]))
                score = g - max(r, b)
                paint = {"label": t["label"], "property": source, "raw": raw, "rgb": [r, g, b], "g_minus_max_rb": score, "is_lit_ios_green": (r, g, b) == (52, 199, 89), "passes": (r, g, b) != (52, 199, 89) and score <= 20}
                paints.append(paint)
                if not paint["passes"]:
                    switch_fail.append({"scene": n, **paint})
        if missing:
            switch_fail.append({"scene": n, "missing_or_off": missing})
        switch_rows.append({"scene": n, "theme": s["theme"], "toggles": [{k: t.get(k) for k in ("label", "checked", "backgroundColor", "beforeBackground", "afterBackground", "ownAlpha", "boxShadow")} for t in settings["toggles"]], "checked_painted_backgrounds": paints, "missing_or_off": missing, "backdrop_filter": settings["backdropFilter"], "max_motion_ms": settings["maxMotionMs"]})
    if not switch_rows:
        switch_fail.append("no settings scenes audited")
    record("5-settings-switches-not-neon-green", "Enabled auto-save and backup switches are not #34c759 and G-max(R,B) <= 20", not switch_fail, {"failures": switch_fail, "scenes": switch_rows})

    night_rows = []
    night_fail = []
    for n, s in scenes.items():
        tokens = s.get("nightTokens")
        if not tokens:
            continue
        for key, t in tokens.items():
            checks = {"valid": bool(t["valid"]), "spread_le_18": t["spread"] <= 18, "g_minus_r_le_4": t["g"] - t["r"] <= 4, "r_ge_g_minus_2": t["r"] >= t["g"] - 2}
            if not all(checks.values()):
                night_fail.append({"scene": n, "token": t["name"], **t, "checks": checks})
            if not any(row["scene"] == n and row["token"] == t["name"] for row in night_rows):
                night_rows.append({"scene": n, "token": t["name"], "raw": t["raw"], "rgb": [t["r"], t["g"], t["b"]], "spread": t["spread"], "g_minus_r": t["g"] - t["r"], "checks": checks})
    if not night_rows:
        night_fail.append("no night scenes audited")
    unique_tokens = {}
    for row in night_rows:
        unique_tokens.setdefault(row["token"], row["raw"])
    record("6-night-degreened-tokens", "Night --bg-paper and --bg-shell are warm ink-black (spread <= 18, G-R <= 4, R >= G-2)", not night_fail, {"unique_resolved_values": unique_tokens, "reference_measurements": [r for r in night_rows if r["scene"] in ("10-rich-night-1440.png", "11-command-night-1440.png", "16-media-night-1440.png")], "failures": night_fail})

    source_rows = []
    source_fail = []
    for n, s in scenes.items():
        src = s.get("source")
        if not src:
            continue
        source_rows.append({"scene": n, "theme": s["theme"], **src})
        if not src["fontOk"]:
            source_fail.append({"scene": n, "check": "font stack", "fontFamily": src["fontFamily"], "matchedMonoTerm": src["matchedMonoTerm"], "serifTerm": src["matchedSerifTerm"]})
        if not src["fontSizeOk"]:
            source_fail.append({"scene": n, "check": "uniform .cm-line font-size", "fontSizes": src["fontSizes"], "spread": src["fontSizeSpread"]})
        if not src["gutterNonOverlap"]:
            source_fail.append({"scene": n, "check": "line number vs fold gutter", "maxLineNumberRight": src["maxLineNumberRight"], "minFoldGutterLeft": src["minFoldGutterLeft"], "gap": src["gutterGap"], "lineNumberCount": src["lineNumberCount"], "foldGutterCount": src["foldGutterCount"]})
    if not source_rows:
        source_fail.append("no source scenes audited")
    record("7-source-typography-gutters", "Source mode uses monospace-first stack; .cm-line font sizes uniform (<0.5px spread); fold gutter does not overlap line numbers", not source_fail, {"failures": source_fail, "scenes": source_rows})

    kb = report["keyboard"]
    command_kb = kb.get("command", {})
    source_kb = kb.get("source", {})
    focus_kb = kb.get("focus", {})
    chrome_after = focus_kb.get("chrome_after_exit") or {}
    focus_chrome_ok = bool(chrome_after) and all(v.get("visible") for v in chrome_after.values())
    keyboard_checks = {
        "command_opened_by_ctrl_k": bool(command_kb.get("opened")),
        "arrow_down_moved_selection": bool(command_kb.get("moved")),
        "escape_closed_command": bool(command_kb.get("closed_with_escape")),
        "focus_not_in_hidden_overlay": bool(command_kb.get("focus_not_in_hidden_overlay")),
        "ctrl_e_roundtrip_text_equal": bool(source_kb.get("roundtrip_text_equal")),
        "ctrl_e_roundtrip_markers_present": bool(source_kb.get("returned_to_rich")) and "missing_markers" in source_kb and len(source_kb.get("missing_markers", [])) == 0,
        "focus_entered_by_shortcut": bool(focus_kb.get("entered_with_shortcut")),
        "focus_exited_by_shortcut": bool(focus_kb.get("exited_with_shortcut")),
        "chrome_restored_visible": focus_chrome_ok,
    }
    record("8-keyboard-focus-smoke", "Ctrl+K/ArrowDown/Escape, Ctrl+E rich↔source content roundtrip, Ctrl+Shift+D focus enter/exit and chrome restoration", all(keyboard_checks.values()), {"checks": keyboard_checks, "evidence": kb, "advisory_escape_exits_focus": focus_kb.get("escape_exited_focus")})

    # 10. Every rendered syntax-token span, including punctuation, declarations,
    # properties and HTML tags, must clear AA on its actual composited surface.
    token_scene_rows = []
    token_failures = []
    token_worst = None
    token_theme_min = {}
    token_color_worst = {}
    token_sample_count = 0
    token_sources = [(n, s.get("theme"), s.get("codeTokens") or {}) for n, s in scenes.items()]
    token_sources += [(r["scene"], r["theme"], r.get("codeTokens") or {}) for r in report.get("supplemental_code_audits", [])]
    for n, theme, c in token_sources:
        samples = c.get("samples") or []
        if not samples:
            continue
        token_sample_count += len(samples)
        worst = min(samples, key=lambda x: x["rawRatio"])
        worst_public = {k: worst[k] for k in ("text", "className", "color", "rawColor", "background", "blockBackground", "editorColor", "ratio", "activeLine")}
        token_scene_rows.append({"scene": n, "theme": theme, "token_count": len(samples), "distinct_colors": c.get("distinctColors", []), "minimum_ratio": worst["ratio"], "worst": worst_public})
        candidate = {"scene": n, "theme": theme, **worst_public}
        if token_worst is None or worst["rawRatio"] < token_worst["_rawRatio"]:
            token_worst = {**candidate, "_rawRatio": worst["rawRatio"]}
        token_theme_min[theme] = min(token_theme_min.get(theme, 100.0), worst["rawRatio"])
        for sample in samples:
            key = sample["rawColor"]
            previous = token_color_worst.get(key)
            if previous is None or sample["rawRatio"] < previous["_rawRatio"]:
                token_color_worst[key] = {**{k: sample[k] for k in ("text", "className", "color", "rawColor", "background", "blockBackground", "editorColor", "ratio", "activeLine")}, "scene": n, "theme": theme, "_rawRatio": sample["rawRatio"]}
            if sample["rawRatio"] + 0.000001 < 4.5:
                token_failures.append({"scene": n, "theme": theme, **{k: sample[k] for k in ("text", "className", "color", "rawColor", "background", "blockBackground", "editorColor", "ratio", "activeLine")}})
    missing_token_themes = [t for t in ("paper", "night") if t not in token_theme_min]
    if not token_scene_rows:
        token_failures.append("no rendered code-token spans audited")
    for t in missing_token_themes:
        token_failures.append(f"no rendered code-token spans audited for {t}")
    token_worst_public = None if token_worst is None else {k: v for k, v in token_worst.items() if k != "_rawRatio"}
    token_color_rows = []
    for key, row in token_color_worst.items():
        token_color_rows.append({**row, "ratio": row["_rawRatio"]})
    token_color_rows = [{k: v for k, v in row.items() if k != "_rawRatio"} for row in token_color_rows]
    token_color_rows.sort(key=lambda row: row["ratio"])
    record("code_token_contrast", "10 · Every non-empty syntax span in paper/night fenced code blocks has computed WCAG contrast >= 4.5:1 against its actual composited background", not token_failures, {"threshold": 4.5, "formula": "WCAG relative luminance after alpha-compositing span foreground over cumulative ancestor backgrounds; active-line wash included", "samples_measured": token_sample_count, "scenes_audited": len(token_scene_rows), "minimum_ratio": round(min(token_theme_min.values()), 3) if token_theme_min else None, "minimum_ratio_by_theme": {k: round(v, 3) for k, v in sorted(token_theme_min.items())}, "worst": token_worst_public, "distinct_computed_colors": token_color_rows, "failure_count": len(token_failures), "failures": token_failures[:80], "scenes": token_scene_rows})

    # 11. The theme contract is a root contract: html and .app must resolve all
    # semantic colours identically, and night must never inherit day paper tokens.
    root_scene_rows = []
    root_failures = []
    root_themes = set()
    night_root_rows = []
    for n, s in scenes.items():
        r = s.get("rootThemeTokens")
        if not r or s["theme"] not in ("paper", "night"):
            continue
        root_themes.add(s["theme"])
        html_raw = {k: v["raw"] for k, v in r["html"].items()}
        app_raw = {k: v["raw"] for k, v in r["app"].items()}
        mismatches = r.get("mismatches", [])
        root_scene_rows.append({"scene": n, "theme": s["theme"], "documentElement": html_raw, "app": app_raw, "mismatches": mismatches})
        for mismatch in mismatches:
            root_failures.append({"scene": n, "theme": s["theme"], "kind": "documentElement vs .app", **mismatch})
        if s["theme"] == "night":
            paper_token = r["nightRoot"]["bgPaper"]
            shell_token = r["nightRoot"]["bgShell"]
            paper_ok = paper_token["rgb"] == "rgb(30, 30, 27)" and paper_token["raw"].lower() in ("#1e1e1b", "rgb(30, 30, 27)", "rgb(30,30,27)")
            shell_ok = shell_token["luminance"] <= 0.1
            night_row = {"scene": n, "bgPaper": paper_token, "bgShell": shell_token, "bgPaperExpected": "#1e1e1b = rgb(30, 30, 27)", "bgPaperOk": paper_ok, "bgShellDarkOk": shell_ok}
            night_root_rows.append(night_row)
            if not paper_ok:
                root_failures.append({"scene": n, "theme": "night", "kind": "documentElement --bg-paper is not night ink", "actual": paper_token})
            if not shell_ok:
                root_failures.append({"scene": n, "theme": "night", "kind": "documentElement --bg-shell is not dark", "actual": shell_token})
    missing_root_themes = [t for t in ("paper", "night") if t not in root_themes]
    for t in missing_root_themes:
        root_failures.append(f"no root-theme token readings for {t}")
    if not root_scene_rows:
        root_failures.append("no root-theme token readings audited")
    record("root_theme_token_consistency", "11 · html[data-theme] and .app[data-theme] resolve all 19 semantic colour tokens identically in paper/night; night root --bg-paper is ink #1e1e1b and --bg-shell is dark", not root_failures, {"token_count": 19, "tokens": ["--bg-paper", "--bg-shell", "--bg-surface", "--bg-popover", "--bg-inset", "--text-primary", "--text-secondary", "--text-tertiary", "--accent", "--accent-ink", "--accent-soft", "--border-subtle", "--border-strong", "--paper", "--paper-back", "--ink", "--rule", "--chrome-bg", "--code-bg"], "scenes_audited": len(root_scene_rows), "themes": sorted(root_themes), "documentElement_night": night_root_rows, "failure_count": len(root_failures), "failures": root_failures[:80], "scenes": root_scene_rows})

    # Coverage of the requested fixtures, simulations and every expected screenshot.
    shot_names = [s["name"] for s in report["shots"]]
    missing_shots = [n for n in SHOT_NAMES if n not in shot_names]
    expected_rich = {"h1": 1, "h2": 2, "h3": 1, "blockquotes": 1, "strong": 1, "links": 1, "inlineCode": 1, "codeBlocks": 1, "tables": 1, "tableRows": 3, "tableColumns": 3, "orderedItems": 3, "taskItems": 3, "taskChecked": 2, "taskUnchecked": 1}
    rich_inv = {}
    for n in ("02-rich-paper-1440.png", "10-rich-night-1440.png"):
        inv = scenes.get(n, {}).get("inventory") or {}
        bad = {k: {"expected_at_least": v, "actual": inv.get(k)} for k, v in expected_rich.items() if (inv.get(k) or 0) < v}
        if not inv.get("unorderedItems", 0) >= 1:
            bad["unorderedItems"] = {"expected_at_least": 1, "actual": inv.get("unorderedItems")}
        rich_inv[n] = {"inventory": inv, "missing": bad}
    media_inv = {}
    for n in ("08-media-paper-1440.png", "16-media-night-1440.png"):
        inv = scenes.get(n, {}).get("inventory") or {}
        bad = {k: {"expected_at_least": v, "actual": inv.get(k)} for k, v in {"h1": 1, "inlineCode": 1, "codeBlocks": 1, "tables": 1, "tableRows": 3, "tableColumns": 3}.items() if (inv.get(k) or 0) < v}
        media_inv[n] = {"inventory": inv, "missing": bad}
    counts_ok = len(report["shots"]) == len(SHOT_NAMES)
    inventories_ok = all(not x["missing"] for x in list(rich_inv.values()) + list(media_inv.values())) and bool(rich_inv) and bool(media_inv)
    reduced_names = ["19-settings-reduced-paper-1440.png", "20-command-reduced-paper-1440.png", "21-settings-reduced-night-1440.png", "22-command-reduced-night-1440.png"]
    reduced_ok = all(scenes.get(n, {}).get("app", {}).get("reduceTransparency") for n in reduced_names)
    motion_names = ["23-command-reduced-motion-paper-1440.png", "24-settings-reduced-motion-paper-1440.png", "25-command-reduced-motion-night-1440.png", "26-settings-reduced-motion-night-1440.png"]
    motion_ok = all(scenes.get(n, {}).get("app", {}).get("prefersReducedMotion") for n in motion_names)
    small_names = ["17-welcome-paper-980.png", "18-rich-paper-980.png"]
    small_ok = all(scenes.get(n, {}).get("app", {}).get("viewport") == {"width": 980, "height": 640} for n in small_names)
    coverage_ok = not missing_shots and counts_ok and inventories_ok and reduced_ok and motion_ok and small_ok and report["fatal"] is None
    record("0-coverage-simulations-fixtures", "All requested scenes captured; rich/media fixtures and reduced transparency/motion simulations verified", coverage_ok, {"expected_shot_count": len(SHOT_NAMES), "actual_shot_count": len(shot_names), "missing_shots": missing_shots, "rich_fixture": rich_inv, "media_fixture": media_inv, "reduced_transparency_class_on": reduced_ok, "reduced_motion_media_matches_on": motion_ok, "small_viewport_exact_980x640": small_ok, "reduced_transparency_overlay_metrics": [{"scene": n, "command": scenes.get(n, {}).get("command", {}).get("panel", {}).get("backdropFilter") if scenes.get(n, {}).get("command") else None, "settings": scenes.get(n, {}).get("settings", {}).get("backdropFilter") if scenes.get(n, {}).get("settings") else None} for n in reduced_names], "reduced_motion_max_ms": [{"scene": n, "max_motion_ms": (scenes.get(n, {}).get("command") or scenes.get(n, {}).get("settings") or {}).get("maxMotionMs")} for n in motion_names]})

    report["summary"] = {"passed": report["fatal"] is None and all(a["passed"] for a in report["assertions"].values()), "assertions_passed": sum(1 for a in report["assertions"].values() if a["passed"]), "assertions_total": len(report["assertions"]), "failed_assertions": [k for k, a in report["assertions"].items() if not a["passed"]], "shots": len(report["shots"]), "pageerrors": len(report["pageerrors"]), "console_errors": len(report["console_errors"])}
    report["meta"]["finished_utc"] = datetime.now(timezone.utc).isoformat()
    report_path = out / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n==== R4 VISUAL QA SUMMARY ====")
    for check_id in sorted(report["assertions"]):
        item = report["assertions"][check_id]
        print(f"[{'PASS' if item['passed'] else 'FAIL'}] {check_id}: {item['title']}")
    if report["fatal"]:
        print("FATAL:\n" + report["fatal"])
    for check_id, item in sorted(report["assertions"].items()):
        if item["passed"]:
            continue
        d = item["details"]
        if check_id == "1-runtime-errors":
            print("  1:", json.dumps(d, ensure_ascii=False)[:2500])
        elif check_id == "2-overflow-geometry":
            print("  2 overflows:", json.dumps(d["overflow_failures"], ensure_ascii=False)); print("  2 overlap:", json.dumps(d["panel_overlap_failures"], ensure_ascii=False)); print("  2 overlay:", json.dumps(d["overlay_failures"], ensure_ascii=False))
        elif check_id == "3-contrast":
            print("  3 missing:", d["missing_theme_groups"]); print("  3 failures:", json.dumps(d["failures"][:12], ensure_ascii=False))
        elif check_id == "7-source-typography-gutters":
            print("  7 failures:", json.dumps(d["failures"], ensure_ascii=False)[:3000])
        elif check_id == "0-coverage-simulations-fixtures":
            print("  0 coverage:", json.dumps({k: d[k] for k in ("missing_shots", "rich_fixture", "media_fixture", "reduced_transparency_class_on", "reduced_motion_media_matches_on", "small_viewport_exact_980x640")}, ensure_ascii=False)[:3800])
        else:
            print("  details:", json.dumps(d, ensure_ascii=False)[:3800])
    if "code_token_contrast" in report["assertions"]:
        d = report["assertions"]["code_token_contrast"]["details"]
        w = d.get("worst") or {}
        print(f"  code_token_contrast measured: min={d.get('minimum_ratio')} by_theme={d.get('minimum_ratio_by_theme')} samples={d.get('samples_measured')} worst_scene={w.get('scene')} text={w.get('text')!r} color={w.get('color')} bg={w.get('background')} ratio={w.get('ratio')}")
    if "root_theme_token_consistency" in report["assertions"]:
        d = report["assertions"]["root_theme_token_consistency"]["details"]
        roots = d.get("documentElement_night") or []
        summary = [{"scene": r["scene"], "bgPaper": r["bgPaper"]["raw"], "bgPaperRgb": r["bgPaper"]["rgb"], "bgShell": r["bgShell"]["raw"], "bgShellLuminance": r["bgShell"]["luminance"]} for r in roots[:2]]
        print(f"  root_theme_token_consistency measured: scenes={d.get('scenes_audited')} failures={d.get('failure_count')} nightRootExamples={json.dumps(summary, ensure_ascii=False)}")
    print(f"Report: {report_path}")
    print(f"Exit: {0 if report['summary']['passed'] else 1}")
    return 0 if report["summary"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
