# Inkstone 商业级前端设计规范

版本：`0.3.0` ｜ 设计代号：R4「纸墨骨架 + 现代精密外壳」（含 R4.1 finishing 收口） ｜ 更新日期：2026-12-23

> 本文与 `0.3.0` 当前代码实现逐项核对，取代旧 R3「一纸工坊」叠加 iOS 26 Liquid Glass 的过时叙述。语义令牌以 [`src/theme/tokens.css`](src/theme/tokens.css) 为唯一事实源；组件尺寸与材质以 `main.tsx` 导入链末端的 R4 组件表和 [`src/styles/finish.css`](src/styles/finish.css) 生效值为准。文中 hex 仅作核对锚点，组件代码一律写 `var(--token)`。

## 设计目标与原则声明

Inkstone 是本地优先的 Markdown 写作工作台。前端目标是达到商业桌面写作工具应有的效率、可读性、可恢复性和可验证性，而不是复制某一款商业软件的皮肤。

### 参考模式与转化

- [Obsidian Command palette](https://publish-01.obsidian.md/access/f786db9fac45774fa4f0d8112e232d67/Plugins/Command%20palette.md)：模糊搜索、最近命令与键盘执行。转化为 Inkstone 的 `Ctrl+K` 命令中心，保留本应用自己的命令、图标与分组，并适配 Windows 键位（显示 `Ctrl K` 而非 `⌘`）。
- [iA Writer Focus Mode](https://ia.net/writer/support/editor/focus-mode/focus-mode-windows)：减少非正文干扰。转化为可逆的专注写作视图（`Ctrl+Shift+D`），隐藏工作台 chrome 只留纸面、退出浮条与窗口控制键，不照搬逐句高亮。
- [Craft Keyboard Shortcuts](https://support.craft.do/en/introduction/shortcuts.md)：统一快速导航与键盘优先。转化为快捷键帮助（`F1`）、`Ctrl+Tab`、文件树/标签全键盘模型与 `Shift+F10` 上下文菜单。
- 外壳仪器感参考 Linear / Things 的克制中性暖灰、1px 细发丝边界与高信息密度，但色彩全部落回纸、墨、靛青，不引入其产品色板或视觉资产。

**不复制商业软件的专有图标、插画、字体文件、页面截图或品牌样式。** `IosIcons.tsx` 为独立原创线稿；品牌标与图标母版均为本仓库自绘 SVG。

## 1. 设计主张与色彩哲学

一句话主张：**纸墨骨架，精密外壳**。「骨架」（正文、富文本与源码纸面、排印）是温润纸色/墨黑与墨色阶宋体书排；「外壳」（顶栏、标签、侧栏、大纲、状态栏、菜单、命令中心、设置）是安静的中性暖灰仪器面，靠留白、细线和层级说话，不靠色块喧哗。

- **纸 / 墨 / 靛青一点缀**：`--accent` 青花靛青（paper `#2c5b84`、night `#9db9d5`）只承担导航识别、焦点、激活指示与重点链接，不承担大面积背景。`--studio-primary` 直接映射 `var(--accent)`，`--studio-paper-glow: none`，彻底取消旧蓝色渐变 slab 与纸面光晕。
- **朱砂仅限三种语义**：`--seal`（paper `#a63d28`、sepia `#a13f29`、night `#e58b71`）与 `--studio-dirty`、`--danger` 同源，只用于**印章/印记（`.settings-monogram`）、未保存（`.dirty-dot`、`.save-state.is-dirty`）、冲突/危险（`.conflict-banner`、删除/冲突按钮）**。行内代码已由 `tokens.css` 第 7 节强制 `--crepe-color-inline-code: var(--text-primary)` 纠偏为墨色。唯一独立例外是 Windows 窗口关闭键 hover `#c42b1c`（active `#a82417`），属 OS 标题栏惯例，封装在 `WindowControls.tsx` 内部，不进 `--seal` 体系。
- **墨玉夜间去绿幕**：night 是微暖墨黑（`--bg-canvas: #121210`、`--bg-shell: #171715`、`--bg-paper: #1e1e1b`），不再使用旧墨玉绿幕底色。自动门禁要求 `--bg-paper`/`--bg-shell` 通道离散 `spread ≤ 18`、`G - R ≤ 4`、`R ≥ G - 2`；night `--accent` 为雾蓝而非荧光色（`G - max(R,B) ≤ 20`）。严禁 iOS 系统蓝大色块与荧光绿开关。
- **纸面是外壳里最亮的一阶（日间）/ 略抬升的墨阶（夜间）**：paper `--bg-paper` 亮于 `--bg-shell`，`.main-column`、`.document-toolbar`、`.editor-paper` 统一铺 `--bg-paper`，顶栏、标签栏、侧栏、状态栏铺 `--bg-shell`。不叠卡片、不搞多重圆角套娃、不在正文纸面加投影（`box-shadow: none`、`border-radius: 0` 全幅铺底）。
- **强调靠墨色阶与字重，不靠彩色堆砌**：外壳选中态多为浅墨洗底（`--bg-subtle` / `--bg-active`）或 10% 靛青淡染 + 左侧 2–2.5px 短指示条，绝不用整行高饱和蓝底白字。

## 2. 令牌系统与主题表（tokens.css 单一事实源）

- **唯一来源与旧变量兼容**：颜色、字体、圆角阶梯、时长、模糊、阴影与高度令牌只定义在 `src/theme/tokens.css`。文件内维护旧令牌别名映射（`--paper → var(--bg-paper)`、`--paper-back → var(--bg-shell)`、`--ink → var(--text-primary)`、`--ink-2 → var(--text-secondary)`、`--rule → var(--border-subtle)`、`--tint → var(--accent)`、`--ring → var(--border-focus)`，以及 `--studio-*`、`--dn-*`、`--glass-*` 全套映射），使四层旧表未改写的规则自动呈现 R4 配色。
- **别名重声明铁律**：CSS 自定义属性在「声明处」求值。凡在降级媒体查询或 `.reduce-transparency` 类中覆写 `--bg-popover`、`--bg-shell` 等基础变量，必须在同一规则块内同步重声明引用它们的别名（`--glass-popover`、`--glass-strong`、`--studio-glass`、`--chrome-glass` 等），否则旧别名仍指向未降级值。`tokens.css` 第 5 节已逐块示范。
- **主题挂载与双主题纪律**：`main.tsx` 在首屏同步写 `document.documentElement.dataset.theme`（非 `night` 即 `paper` 防闪色），`App.tsx` effect 持久化 `inkstone.settings.v1` 并同步 `document.documentElement.dataset.theme = settings.theme`，同时在 `<div class="app studio-r3 …" data-theme={settings.theme}>` 挂同名属性。设置面板只提供两张主题卡（`paper` 青花、`night` 墨玉），顶栏按钮在二者间切换。`loadSettings()` 将历史 `sepia` 等非 `night` 值归一为 `paper`；`sepia` 在 `tokens.css` 仍保留旧纸的文字、强调与朱砂声明作兜底与旧契约兼容（`ios-ui-check.mjs` 要求 `[data-theme="sepia"]` 存在且迁移到 `paper`）。注意末尾 R4.1 日间规则同时匹配 `[data-theme="paper"], [data-theme="sepia"]`，因此 `sepia` 的最终表面、边界与 CTA 令牌采用下表标注的 R4.1 覆写值，而不是前面旧纸基础块里的初值。

代表色核对表（hex 均取自 `tokens.css` 主题块与末尾 R4.1 块；写组件时只引用最右语义令牌名）：

| 语义角色 | 令牌（组件只用这个） | paper 青花（日间） | sepia 旧纸（兜底） | night 墨玉（夜间） |
| --- | --- | --- | --- | --- |
| 环境画布 | `--bg-canvas` | `#ebe8e1` | `#e8dec9` | `#121210` |
| 外壳暖灰 | `--bg-shell` | `#f1eee8`（基础 `#f3f1ec`） | `#f1eee8`（R4.1；基础 `#efe7d6`） | `#171715` |
| 纸面 | `--bg-paper` | `#fbf8f1`（R4.1 暖象牙；基础 `#fcfbf7`） | `#fbf8f1`（R4.1；基础 `#f5efe2`） | `#1e1e1b` |
| 抬升实色面 | `--bg-surface` | `#fefcf7` | `#fefcf7`（R4.1；基础 `#fbf7ec`） | `#262623` |
| 内嵌底纹 | `--bg-inset` | `#ebe7dd` | `#ebe7dd`（R4.1；基础 `#e8dfcb`） | `#141413` |
| 浮层面（alpha≥0.95） | `--bg-popover` | `rgba(253, 251, 246, 0.975)` | `rgba(253, 251, 246, 0.975)`（R4.1；基础 `rgba(251, 247, 236, 0.97)`） | `rgba(40, 40, 37, 0.97)` |
| 遮罩 scrim | `--bg-scrim` | `rgba(28, 26, 23, 0.28)` | `rgba(40, 32, 20, 0.3)` | `rgba(8, 8, 7, 0.58)` |
| 主文字 | `--text-primary` | `#1f1e1b` | `#2a251c` | `#ece8df` |
| 次要文字 | `--text-secondary` | `#57544d` | `#57503f` | `#c4beb2`（基础 `#b7b2a7`） |
| 三级安静字 | `--text-tertiary` | `#625f56` | `#5f5846` | `#b5afa3`（基础 `#a6a195`） |
| 细发丝边界 | `--border-subtle` | `#e6e0d5` | `#e6e0d5`（R4.1；基础 `#e1d6be`） | `#2e2d29` |
| 强边界 | `--border-strong` | `#d0c9bb` | `#d0c9bb`（R4.1；基础 `#c7b999`） | `#45433d` |
| 焦点环 | `--border-focus` | `#2c5b84` | `#2c567a` | `#9db9d5` |
| 强调靛青 / 墨字 | `--accent` / `--accent-ink` | `#2c5b84` / `#244d70` | `#2c567a` / `#254b6b` | `#9db9d5` / `#b4cde8` |
| 朱砂 / 危险 | `--seal`（`--danger` 同值） | `#a63d28` | `#a13f29` | `#e58b71` |
| CTA 底 / CTA 字 | `--cta-bg` / `--cta-fg` | `#25241f` / `#fbf9f2` | `#25241f` / `#fbf9f2` | `#2c4458` / `#f3efe5` |

- **R4.1 finishing 令牌纪律与特异性铁律**：`tokens.css` 末尾 R4.1 块引入 `--cta-*`、`--switch-knob-on/off`、`--paper-ink-wash`、`--paper-edge` 并微调 paper 暖象牙色温、提亮 night 安静字。这些覆写必须严格限定在 `[data-theme="paper"]`/`[data-theme="sepia"]` 或 `[data-theme="night"]` 作用域内，**禁止用裸 `:root` 或 `:root[data-theme]`（特异性 0,2,0）写日间色值**——`<html data-theme="night">` 同时匹配 `:root[data-theme]`，会压过 `html[data-theme="night"]`（0,1,1）把 `#fbf8f1` 米白泄漏到夜间根节点。
- **根节点与 `.app` 令牌一致性契约**：`data-theme="night"` 时，`getComputedStyle(document.documentElement)` 与 `getComputedStyle(document.querySelector(".app"))` 解析出的 `--bg-paper`（`#1e1e1b` 系）、`--bg-shell`（`#171715` 系）、`--bg-popover` 必须完全一致；直接挂到 `body` 下的 portal 继承 `<html>` 变量，也不会拿到日间米白。同理 `paper` 下 `<html>` 与 `.app` 保持一致。
- **实测对比度锚点（WCAG 相对亮度公式核算）**：`--text-primary` 对 `--bg-paper`：paper **15.72:1**、night **13.67:1**；`--text-secondary` 对 `--bg-paper`：paper **7.12:1**、night **9.04:1**（对 `--bg-shell` 6.52:1 / 9.71:1）；`--text-tertiary` 对 `--bg-paper`：paper **6.02:1**、night **7.66:1**；`--accent` 对 `--bg-paper`：paper **6.74:1**、night **8.22:1**；CTA `--cta-fg` 对 `--cta-bg`：paper **14.76:1**、night **8.81:1**。三级灰字同样过 AA，不给可读文字设「低对比装饰豁免」。

## 3. 材质与浮层规则

- **材质总纲：内容实色，浮层高不透明度，模糊只给真正悬浮的少量表面。** 旧 R2/R3「侧栏、顶栏、标签全上玻璃模糊」已废止。外壳与纸面都是实色或准实色平面，靠 `--shadow-xs/sm/md/lg`（暖炭灰多层柔影，night 加深黑影）和 1px 边界表达高度，阴影只用于浮层不用于正文卡片。
- **正文滚动区禁用 `backdrop-filter`**：`finish.css` 对 `.command-results`、`.settings-scroll`、`.sidebar-scroll`、`.source-editor-shell .cm-scroller`、`.editor-viewport` 和代码块 `.codemirror-host` 强制 `backdrop-filter: none !important`。原因：① 滚动区 backdrop root 会触发昂贵重绘并嵌套隔离子菜单模糊；② 底层文字滚过毛玻璃形成视觉噪声；③ Crepe/CodeMirror 内部已是大面积 DOM，透底百害无一利。
- **`--bg-popover` alpha ≥ 0.95**：由 `ios-ui-check.mjs` 静态正则检查三主题 `--bg-popover` alpha ≥ 0.95，`r4-visual-check.py` 再以 `getComputedStyle` 计算面板与列表项的合成 `ownAlpha` / `effectiveAlpha`（阈值 `0.95 - 1/255` 容差）验证运行时真实不透明感。

| 表面 | 生效材质与几何（最终层优先） | 是否模糊 |
| --- | --- | --- |
| 命令面板 `.command-dialog[data-state]` | 宽 `min(640px, calc(100vw - 36px))`、`max-height: min(636px, calc(100dvh - 40px))`、圆角 14px、1px `--border-strong` 边、`background-color: var(--bg-popover)`（night 实写 `rgba(39, 39, 36, 0.975)`）、专属双层柔影（`--shadow-lg` 级） | **面板本体不模糊**（`finish.css` 显式 `backdrop-filter: none`），靠 0.975 底杜绝透字 |
| 命令遮罩 `.command-backdrop` | `color-mix(in srgb, var(--bg-scrim) 88%, transparent)`、`padding-top: 12vh` 置顶、z-index 200 | 遮罩层 `blur(2.5px) saturate(1.05)` |
| 设置弹层 `.settings-popover` | 宽 **420px**（`finish.css` 后段覆盖前段 388px）、`max-width: calc(100vw - 20px)`、`max-height: calc(100dvh - 48px)`、圆角 14px、`--bg-popover` + `--shadow-lg`、z-index 130 | **不模糊**（`backdrop-filter: none`） |
| 下拉小菜单 `.popover` / `.export-menu` | `min(…)` 自适应；导出菜单宽 264px、padding 6px、圆角 10px、1px `--border-strong`、`--bg-popover` + `--shadow-lg` | `blur(var(--blur-popover)) saturate(1.15)`（`--blur-popover: 24px`） |
| 命名/快捷键弹窗 `.prompt-dialog` / `.shortcut-dialog` | 宽分别 `min(400px, calc(100vw - 32px))` / `min(520px, calc(100vw - 32px))`、padding 22px、圆角 `var(--r-lg)`（12px）、`--bg-popover` + `--shadow-lg` | `blur(var(--blur-popover)) saturate(140%)`（`overlays.css`） |
| 模态遮罩 `.modal-backdrop` | `var(--bg-scrim)`、padding 20px | `blur(4px)` |
| Toast `.toast[data-state]` | `max-width: min(420px, calc(100vw - 36px))`、圆角 10px、`--bg-popover` + `--shadow-md` | `blur(var(--blur-popover)) saturate(140%)` |
| 专注浮条 `.focus-window-bar` / 专注态 `.document-toolbar` | 纸面右上角紧凑胶囊（`.focus-window-bar` 在 `finish.css` 圆角 9px、1px `--border-strong`、`--bg-popover`、`--shadow-sm`） | `blur(24px)` 级（仅这一个悬浮小胶囊允许模糊） |

- **原生 Mica/Acrylic 与 CSS 背景配合（`src/lib/windowGlass.ts`）**：Tauri 桌面下 `syncDesktopGlass(reduceTransparency, theme)` 在非降级时按 `[Effect.Mica, Effect.Acrylic, Effect.Blur]` → `[Acrylic, Blur]` → `[Blur]` 三组顺序尝试 `appWindow.setEffects({ effects, color })`，染色 `EFFECT_TINTS`（paper/sepia `#eff4fa80`、night `#0b191480`）。**只有 `setEffects` resolve 成功**才在 `<html>` 写 `data-native-glass="true"`；三组全失败则删除该属性并保留 CSS 环境底色，绝不出现空透明窗。非 Tauri 环境（浏览器、`ios-ui-check`、Playwright mock）直接移除属性返回 `false`。
- **R4 实底与原生玻璃的真实关系**：R4 要求纸墨外壳不受壁纸干扰，`finish.css` 在 `html, body, #root`（夜间 `html` 实写 `#121210`）、`.app.studio-r3` 和 `.app-header` 上铺设 `var(--bg-shell)`，`.main-column`/`.editor-paper` 铺 100% 不透明 `--bg-paper`。原生 Mica/Acrylic 保留为窗口底层效果，但**正文与外壳视觉不依赖壁纸透出**，文字对比度由 CSS 实底独立保证。
- **`reduceTransparency` 降级链路（两条机制同时触发）**：设置项持久化于 `inkstone.settings.v1`（默认 `false`），变更时 `App.tsx` 一方面给 `.app` 拼 `.reduce-transparency` 类（非 data 属性），另一方面调用 `syncDesktopGlass` 执行 `appWindow.clearEffects()` 并删除 `html[data-native-glass]`。CSS 侧 `tokens.css` 通过 `.app.reduce-transparency`、`:root:has(.reduce-transparency)` 将 `--bg-popover` 改为 `var(--bg-surface)`、`--blur-popover` / `--blur-chrome` / `--blur-float`归零、环境光 `--ambient-*` 转 `transparent` 并同步重声明别名；`finish.css` 将 `.command-dialog`、`.settings-popover` 固化为 `var(--bg-surface)`（night 命令面板 `#292925`），`.command-backdrop` 固化为 `rgba(28, 26, 23, .46)`（night `rgba(4, 4, 3, .72)`）并去模糊；`.popover`、`.export-menu`、`.focus-window-bar` 也回退 `var(--bg-surface)`。`@media (prefers-reduced-transparency: reduce)` 提供等效系统级降级。

## 4. 外壳几何与层级

**高度令牌双层真相**：`tokens.css` 在 `:root` 定义 `--h-header: 44px`、`--h-tabs: 36px`、`--h-toolbar: 38px`、`--h-status: 28px`、`--h-chrome: 82px` 作为全局兜底；`shell.css` 在 `.app.studio-r3` 重设 `--h-header: 46px`、`--h-shell-tabs: 38px`、`--h-toolbar: 36px`、`--h-status: 25px`（实际生效值），而 `--h-chrome` 未被覆写仍为字面量 `82px`（恰等于 46px 顶行 + 36px 页眉工具条；在 ≤760px 宽度 `ios.css` 另有 `:root` 媒体兜底 170px）。`RichEditor.tsx` 用 `Number.parseFloat(getComputedStyle(root).getPropertyValue("--h-chrome")) + 10` 计算表格浮动工具条最小顶边，**`--h-chrome` 必须保持可 `parseFloat` 的字面量 px，不能改成 `calc()` 或 `var()` 引用**。

| 区域 | 选择器 / 关键类 | 生效几何与视觉（R4 最终层） | 依据 |
| --- | --- | --- | --- |
| 窗口顶行 | `.app-header` | 高 **46px**，`flex: 0 0 var(--h-header)`，`--bg-shell` 底、底边 `1px solid var(--border-subtle)`、圆角 0、无投影无 blur、z-index 60，padding `0 8px 0 0` | `shell.css` + `finish.css` |
| 品牌区 | `.brand-block` / `.brand-mark` / `.brand-copy strong` | 侧栏展开且非抽屉（`.has-side-rail`）时宽 **240px**（`var(--studio-side-w)`）+ 右侧 1px `--rule` 线对齐侧栏；侧栏隐藏时回退 `var(--w-sidebar, 248px)`（`ios.css` 定义 268px，≤1080px 242px，≤920px 226px）。图标 **22×22px**、圆角 **6px**；名称 `--font-ui` **14px** / 600 / 字距 .045em（标语 `.brand-copy span` 隐藏） | `studio.css` / `shell.css` / `finish.css` |
| 标签条与标签 | `.tab-strip` / `.tab-item` | 标签条高 `--h-shell-tabs` = **38px**（`align-self: flex-end` 停靠在 46px 顶行底部，上方留 8px 肩高），`max-width: min(46vw, 680px)`，滚动条隐藏。标签宽自适应、min **126px** / max **250px**（覆盖 shell 的 112/204px）、高 38px、圆角 **`8px 8px 0 0`**、padding `0 6px 0 12px`、gap 7px、12.5px | `shell.css` + `finish.css` |
| 激活标签与纸面衔接 | `.tab-item.is-active` | 背景 `var(--bg-paper)`（与下方 36px 工具条、全幅纸面同色）、字 `--text-primary` 字重 500、圆角 `8px 8px 0 0`、顶部内侧 `box-shadow: inset 0 1px 0 color-mix(in srgb, var(--accent) 30%, transparent)`，旧 `::before` 顶条关闭（`content: none`）；非激活透明底 + `--text-secondary`，hover `--bg-subtle` | `shell.css` + `finish.css` |
| 标签内元素 | `.dirty-dot` / `.tab-close` / `.tab-new` | 未保存脏点 **5×5px** `--seal`；关闭钮 **18×18px**（svg 13px）圆角 4px，常态 opacity .55，标签 hover / 激活 / `:focus-visible` 时 opacity 1；新建标签钮 28×31px 圆角 6px | `shell.css` + `finish.css` |
| 命令触发器 | `.command-trigger` | 桌面高 **30px**（覆盖 shell 28px）、圆角 **8px**、`flex: 0 1 204px; min-width: 148px`、12.5px，日间底 `color-mix(in srgb, var(--bg-surface) 72%, var(--bg-shell))`（夜间 `rgba(236,232,223,.045)`）+ 1px `--border-subtle`；右侧 `kbd` 显示 `Ctrl K`（高 19px、10px、`--bg-subtle` 底），不用 `⌘` | `shell.css` + `finish.css` |
| 顶栏操作按钮 | `.header-actions .icon-button` / `.share-button` | 图标按钮 **30×30px**、圆角 **7px**（覆盖 shell 28×28px/6px），svg 15px，透明底，hover `--bg-active`；导出 `.share-button` 高 30px、圆角 7px、1px `--border-subtle`、11.5px/500 | `shell.css` + `finish.css` |
| 纸面页眉工具条 | `.document-toolbar` | 高 `--h-toolbar` = **36px**（覆盖 tokens 38px），纸面 `--bg-paper` 底、底边 1px `--border-subtle`，padding `0 12px 0 18px`、gap 12px、z-index 20 | `shell.css` + `finish.css` |
| 编辑/源码分段开关 | `.mode-switch` | 外框高 **28px**、padding 2px、透明底；滑块 `::before` 宽 `calc(50% - 2px)`、上下各 2px、`--bg-inset` 底 + 1px `--border-subtle` 边、圆角 5px，`[data-mode="source"]` 时 `translateX(100%)`；按钮高 **22px**、min-width **61px**、12px，激活字重 600 | `shell.css` + `finish.css` |
| 保存状态与工具条动作 | `.document-state` / `.document-actions .icon-button` | 状态文字 11.5px `--text-tertiary`，圆点 5px（正常 `--success`、脏 `--seal`、保存中 `r4-breathe` 1.1s 呼吸）；路径 11.5px（≤1120px 隐藏）；右侧图标按钮 **26×26px** 圆角 6px，开启 `.is-on` 用 `--accent-soft` + `--accent-ink`；只读徽章 `--warning` 1px 边透明底 10px | `shell.css` + `finish.css` |
| 冲突横幅 | `.conflict-banner` | `min-height: 36px`、padding `5px 14px`、`--seal-wash` 底、35% `--seal` 调和底边线、11.5px 字，按钮高 24px（hover 才铺 `--seal` 底） | `shell.css` |
| 状态栏 | `.statusbar` | 高 `--h-status` = **25px**（覆盖 tokens 28px），`--bg-shell` 底、顶 1px `--border-subtle`、`--font-ui` **11px**（覆盖 10.5px）`tabular-nums`、字距 .018em、`--text-tertiary`、项间 `·` 分隔 | `shell.css` + `finish.css` |
| 左侧栏 | `.sidebar.sidebar-r4` | 桌面宽 **240px**（`studio.css` `--studio-side-w: 240px`，`flex: 0 0 var(--studio-side-w)`），`--bg-shell` 实底、右 1px `--border-subtle`、圆角 0、无 blur | `studio.css` + `sidebar.css` |
| 侧栏头部与动作 | `.sidebar-heading` / `.sidebar-ws-trigger` / `.sidebar-compose` / `.sidebar-open` | `.sidebar-heading` 高 **50px**（finish 覆盖 46px）；工作区触发器高 **32px** 圆角 7px、名称 13.5px/600；主按钮 `.sidebar-compose` 高 **34px** 圆角 7px（`--cta-*`），次按钮 `.sidebar-open` 高 **34px** 圆角 7px；搜索框 `.search-box` 高 **34px** 圆角 7px | `sidebar.css` + `finish.css` |
| 右侧大纲与统计 | `.outline-panel` | 宽 **224px**（`studio.css` `--studio-ol-w: 224px`）。`>1220px` 为右侧 flex 固定栏（`flex: 0 0 var(--studio-ol-w)`）；`761–1220px` 转为右侧绝对定位浮层（`top/right/bottom: 0`、`z-index: 35`）且 `.main-column` `padding-right: var(--studio-ol-w)` 让出 224px 不遮正文；`≤760px` 为宽 `min(278px, 85vw)` 的抽屉且正文 `padding-right: 0`。底 `--bg-shell`、左 1px `--border-subtle` | `studio.css` + `outline.css` + `finish.css` |
| 大纲页签头 | `.outline-heading` / `.outline-tab` | 头高 **42px**、padding `0 11px 0 18px`、底 1px `--border-subtle`；「大纲 / 统计」两个 `role="tab"` 页签（未激活面板 `hidden` 留 DOM）12px、字距 .06em，激活字重 600 + 底部 2px `--text-primary` 指示条；关闭钮 26×26px | `outline.css` + `finish.css` |

- **响应式与默认展开策略**：`defaultSettings` 设 `showSidebar = window.innerWidth > 760`、`showOutline = window.innerWidth > 1220`。因此 **1440×900** 默认三栏齐开（240 + 主列 976 + 224），**980×640** 默认只开侧栏、收起大纲（主列 740px 宽足够舒展），保证两个验收视口均无横向溢出与遮挡。
- **窄屏真抽屉与专注模式**：`sidebarDrawer = settings.showSidebar && viewportWidth <= 760`（`App.tsx`）开启真正的左侧绝对定位抽屉（宽 `min(272px, 86vw)`、z-index 50、`--shadow-lg` 级投影），配 `.sidebar-scrim` 遮罩、Escape 关闭与焦点归还，绝不用 CSS 永久隐藏后留「假开关」。`≤760px` 顶栏收起「查找」「保存」独立图标并把导出 `.share-button` 收成纯图标，`.document-path` 在 ≤1120px 隐藏。专注模式（`.app.is-focus`）隐藏 `.app-header`、`.sidebar`、`.outline-panel`、`.mode-switch`、`.document-state`、`.readonly-badge` 及除 `.focus-toggle` 外的 `.document-actions` 子项，只保留全幅纸面、浮动退出控件与窗口控制键（快捷键 `Ctrl+Shift+D`）。
- **窗口本体、拖拽区与圆角**：`tauri.conf.json` 窗口默认 1440×900、最小 **980×640**，`decorations: false`、`transparent: true`、`noRedirectionBitmap: true`、`backgroundColor: "#00000000"`，打包目标 NSIS。`main.tsx` 在 Tauri 桌面（且非 `__PERF_FS` 测试环境）给 `<html>` 写 `data-desktop-frame="true"`，此时 `.app` 设 CSS `border-radius: 16px`，最大化（`data-window-maximized="true"`，由 `WindowControls.tsx` 监听 `isMaximized()`/`onResized` 写入）时归零。原生侧 `src-tauri/src/lib.rs` `window_shape::round_window` / `round_webview` 用 Win32 `CreateRoundRectRgn` 按 16 CSS px 圆角（椭圆直径 `round(32.0 * scale_factor)`）调 `SetWindowRgn` 裁切，`IsZoomed` 时传空 region 恢复直角——CSS 与原生 region 同为 16px 半径，无外圈透明留边或外阴影框。
- **拖拽实现真相**：当前 `App.tsx` 不使用 `data-tauri-drag-region` 属性，而是双保险机制：① `.brand-block`、`.header-drag-space`（及专注态 `.focus-window-bar`）绑定 `onMouseDown={startWindowDrag}`（仅左键 `event.button === 0`，且 `target.closest("button, a, input, textarea, select, [role='button']")` 命中交互子元素时跳过）调用 `getCurrentWindow().startDragging()`，`onDoubleClick` 调 `toggleMaximize()`；② `finish.css` 设 `.brand-block, .header-drag-space { -webkit-app-region: drag }` 并对 `.app-header :is(button, a, input, .tab-strip, .command-trigger, .window-controls)` 设 `-webkit-app-region: no-drag`（`WindowControls` 内部亦自设 `no-drag`）。改动顶栏结构时必须保留拖拽区弹性宽度（`flex: 1 1 24px; min-width: 8px`）与交互元素的 `no-drag` 隔离。

## 5. 排印与字体栈

字体令牌只在 `tokens.css` 定义（其他样式表无 `--font-*` 覆写），组件通过 `--r4e-serif` / `--r4e-heading` / `--r4e-ui` / `--r4e-mono`（均映射回下列全局变量）或 `var(--font-*)` 消费：

| 令牌（别名） | 完整字族栈（顺序即契约） | 用途 |
| --- | --- | --- |
| `--font-ui` | `"Segoe UI Variable Text", "Segoe UI", system-ui, "PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif` | 外壳、按钮、表格、数字标签；12–13.5px 为主，数字用 `tabular-nums` |
| `--font-serif`（`--font-reading: var(--font-serif)`） | `"STSong", "华文宋体", "Songti SC", "Noto Serif CJK SC", "Noto Serif SC", "SimSun", "Source Han Serif SC", serif` | 富文本正文、引用；中文宋体优先，不在 Windows 强行回落未安装字重 |
| `--font-heading`（`--font-display: var(--font-heading)`） | `"STZhongsong", "华文中宋", "STSong", "华文宋体", "Songti SC", "Source Han Serif SC", "Noto Serif SC", "SimSun", serif` | 文稿标题 h1–h4、设置大标题、欢迎页 h1/h2、最近文档名、水印 |
| `--font-mono` | `"Cascadia Code", "Cascadia Mono", "JetBrains Mono", Consolas, "Microsoft YaHei UI", "Microsoft YaHei", monospace` | 源码编辑器、代码块、行内代码、kbd、前导零序号 |
| `--font-kai` | `"STKaiti", "华文楷体", "KaiTi", "楷体", "STSong", serif` | 保留兼容别名（R4 正文引用块实际使用 `--font-serif` 而非楷体） |

- **等宽栈中文回落铁律**：`--font-mono` 把 `"Microsoft YaHei UI", "Microsoft YaHei"` 放在 `monospace` **之前**。若把裸 `monospace` 提前，Windows 下中文字符会落进默认宋体等宽，与 Cascadia 西文气质割裂。`ios-ui-check.mjs` 同时断言 `tokens.css` 字面包含 `--font-reading: var(--font-serif)`，重构别名写法时不得改掉这一行。
- **富文本正文（`.ProseMirror`）**：字体 `var(--font-serif)`、字号 `var(--editor-font-size, 17px)`（`App.tsx` 在 `<div className="editor-viewport" style={editorStyle}>` 内联注入 `--editor-font-size` 与 `--reading-measure`，来自 `settings.fontSize` 与 `settings.measure`）；版心 `max-width: min(var(--reading-measure, 740px), calc(100% - clamp(44px, 6vw, 96px)))` 居中，上 padding `clamp(30px, 4.2vh, 44px)`、下 padding `150px`；默认字号 17px（设置滑块 **14–24px**、步进 1）、默认版心 **740px**（滑块 **560–920px**、步进 20）。行高 **1.88**（`finish.css` 覆盖 `rich-editor.css` 的 1.85）、字距 **.022em**（覆盖 0.01em）、段距 `p` margin `.82em 0`、`font-kerning: normal`、连字 `common-ligatures contextual`、`caret-color: var(--accent)`、`overflow-wrap: break-word`。
- **标题层级（`finish.css` Pass 2 生效值）**：统一 `--font-heading`、`color: var(--text-primary)`、`font-synthesis: none`（禁伪粗体）、`font-weight: 500 !important`（覆盖 `rich-editor.css` 的 600/700，靠字号与留白而非粗黑取胜）。**h1** `1.82em` / 行高 `1.34` / 字距 `.035em` / margin `.26em 0 .72em`；**h2** `1.38em` / `1.44` / `.03em` / `1.68em 0 .58em`；**h3** `1.17em` / `1.5` / `.028em` / `1.46em 0 .48em`；h4 沿用 `rich-editor.css` 的 `1.06em`。
- **行内代码、链接、分割线**：行内代码 `:not(pre) > code` 用 `var(--font-mono)`、`0.865em`、字重 500、`color: var(--text-primary)` 墨字 + 5.5% 墨色底纹 + 6.5% 细边、圆角 **4px**、padding `.12em .42em .16em`、`white-space: break-spaces`；链接用 `--text-link`（paper `#244d70` / night `#b4cde8`）；`hr` 为 0 高 + `border-top: 1px solid var(--border-strong)`（`--r4e-border-strong`）细线。Crepe 主题在编辑器 chunk 内后加载，故所有富文本覆盖统一带 `.editor-paper` 前缀并按真实 DOM（`li > .label-wrapper + .children`）校准。
- **源码模式（`SourceEditor` / CodeMirror 6）**：`.source-editor-shell .cm-editor` 强制 `font-family: var(--font-mono) !important`，字号 `clamp(13px, calc(var(--editor-font-size, 17px) - 2px), 16px) !important`（默认 15px），行高 `1.68 !important`（`.cm-scroller` 同 1.68）。`.cm-line` 与 `.cm-line span` 强制 `font-size: inherit !important`、`line-height: inherit !important`、`letter-spacing: normal !important`——**源码模式标题绝不跳字号**，层级只靠 `src/lib/codeTheme.ts` 的 `sourceCodeTheme` 颜色与适度字重表达（heading `--syntax-heading` + weight 600、strong weight 600、keyword weight 500、正文 weight 400，分隔标记 `#`/`>`/`-` 用 `--syntax-mark` weight 400 保持安静），门禁要求各行计算字号 spread **< 0.5px**。
- **源码 gutter 与光标**：行号列与折叠列都铺在 `--bg-paper` 上（`.cm-gutters` 透明/同色底，仅右 1px `color-mix(in srgb, var(--border-subtle) 65%, transparent)` 分隔线，无色差补丁块）。行号格 `min-width: 40px`、padding `0 10px 0 8px`、字号 `.84em`、宽度 `auto`（非固定绝对定位；`source-editor.css` 的 `!important` 最终值覆盖 `finish.css` 非 important 的右侧 9px）；折叠 gutter 宽 **20px**（`source-editor.css` 的 `width: 20px !important` 优先于 `finish.css` 非 important 的 22px），`.cm-fold-chevron` 最终为 22×22px、常态 opacity `.68`；gutter hover 或当前行提亮至 1 并转 `--text-secondary`，只有直接悬停箭头本身才以 `!important` 切到 opacity 1 与 `--accent`。两列在 CM6 gutter 流内并排排列，**严禁折叠箭头压住行号数字**（`r4-visual-check.py` 专门断言 gutter 不重叠）。光标 `2px solid var(--accent)`，当前行底 `var(--bg-subtle)`。
- **两套语法色板严格分流（`src/lib/codeTheme.ts`）**：① **源码模式**直接铺在 `--bg-paper` 上，只用 `--syntax-*` 令牌（如 paper `--syntax-keyword #244d70`、`--syntax-string #2d5f47`、`--syntax-number` 深棕、night 雾蓝/柔绿浅色令牌），全部对纸面 ≥4.5:1；② **富文本代码块**（内嵌 CodeMirror）只用 `--code-*` 令牌，`codeTheme` 把 `defaultHighlightStyle` 的每一个颜色（含注释、转义、正则、无效 token）显式映射到 `--code-muted` / `--code-string` / `--code-keyword` / `--code-number` 等，**不允许任何 token 漏配后回落成白底上的浅色或深底上的白字导致对比度失守**。

## 6. 核心组件规范

### 6.1 按钮四级层级（另加危险语义）

| 层级 | 角色与令牌 | 尺寸 / 圆角 / 状态 | 代表实例 |
| --- | --- | --- | --- |
| L1 主行动 CTA | `--cta-bg` / `--cta-fg` / `--cta-border` / `--cta-shadow`；hover `--cta-bg-hover`（paper `#36332b`、night `#36536a`） | 侧栏内高 34px、圆角 7px、12.5px/600；欢迎页高 40px、圆角 8px、13px/600；弹窗内高 34px、圆角 8px | 侧栏「新建文稿」`.sidebar-compose`、欢迎页 `.primary-button`（hover `translateY(-1px)`，active 归零）、命名弹窗 `.primary-button`（`overlays.css` 用 `--text-primary` 墨底 `--bg-popover` 字） |
| L2 次行动（描边/浅底） | 透明或 `--bg-shell` 淡底 + 1px `--border-subtle` 或 `--border-strong`，字 `--text-primary` / `--text-secondary` | 高 32–40px、圆角 7–8px、12–12.5px | `.sidebar-open`（34px）、欢迎页 `.text-button`（40px、`--border-strong` 边）、`.settings-storage-actions button`（28px） |
| L3 幽灵/图标按钮 | 透明底 + `--text-secondary`；hover `--bg-subtle`/`--bg-active` + `--text-primary`；开启态 `--accent-soft` + `--accent-ink` | 顶栏 30×30px、工具条/页签头 26×26px，圆角 6–7px，disabled opacity .4 | `.header-actions .icon-button`、`.document-actions .icon-button`、`.outline-close`、`.settings-close`（30×30px） |
| L4 文字/行内入口 | 无底无边，字 `--accent-ink` 或 `--text-tertiary`，hover 转 `--text-primary` / `--accent-ink` | 行内自适应，12px / 600 或 11.5px | `.starter-cta`（hover 箭头 `translate(2px, -2px)`）、`.welcome-secondary button`、`.open-folder-link` |
| 危险/冲突（专用语义） | 常态 `--seal` 字 + `--seal-wash` 或透明底 + `--seal` 调和边；hover 实心 `--seal` 底反白 | 高 24–32px、圆角 5–6px | `.conflict-actions button`、删除/清空确认按钮；不用朱砂做普通装饰按钮 |

### 6.2 侧栏树与导航

- **树行 `.tree-row` 最终生效值**：高 **32px**（min-height 32px，`finish.css` 覆盖 `sidebar.css` 的 28px）、margin `1px 0`、gap 6px、圆角 **6px**、字号 **13px**、行高 1.4、字色 `--text-secondary`，缩进按层级内边距递进。`.tree-icon` 15×15px（常态 opacity .78），`.tree-chevron` 取 `--text-tertiary`。
- **树行状态**：hover `background: var(--bg-subtle)` + `color: var(--text-primary)`；选中 `.is-active` 背景 `color-mix(in srgb, var(--accent) 10%, transparent)`（night 显式 `rgba(157, 185, 213, .12)`）、字色 `--text-primary`、字重 **550**，左侧 `::before` 2px 短竖条（`top: 9px; bottom: 9px`、`--accent` 底、opacity .85），图标转 `--accent-ink`（night `--accent`）。选中不靠大面积蓝底，层级引导线 `.tree-guide` 宽 1px。行内更多钮 `.tree-more` 桌面 22×22px；粗指针触控放大契约见第 8 节。
- **侧栏底部安全区**：`.sidebar-safe` 顶部 1px `--border-subtle` + 28% `--bg-inset` 淡底，承载恢复仓入口 `.recovery-entry`（高 30px、11.5px、计数胶囊 `--accent-soft` 底 `--accent` 字圆角 999px）；为保持安静仪器面，`.sidebar-storage` 与 `.sidebar-footer .local-note` 默认 `display: none`，底部 `.sidebar-footer` min-height 30px 只留轻量入口。

### 6.3 大纲与统计

- **大纲行 `.outline-item`**：高 **31px**（min-height 31px，`finish.css` 覆盖 `outline.css` 的 28px）、margin-bottom 1px、圆角 6px、12.5px、字距 .022em，缩进 `padding-left: calc(8px + var(--outline-depth, 0) * 14px)`（每级 14px）。一级标题 `.level-1` 字重 500、`--text-primary`。hover `--bg-subtle`；当前项 `.is-current` 背景 `color-mix(in srgb, var(--accent) 10%, transparent)`（night `rgba(157, 185, 213, .12)`）、字重 600 + 左侧 2px `--accent` 短条（上下各 8px）。当前高亮索引由 `App.tsx` 的 `activeOutlineIndex` 驱动。
- **统计视图（`.outline-info`）**：主指标 `.outline-metric-primary` 为 **44px** / 字重 550 / 行高 .98 / 字距 -.038em 大数字（`--text-primary`）+ 12px `--text-secondary` 单位说明，底部 1px 分隔线；次级指标 `.outline-metric-sub` 多格横排（`.outline-metric-cell` strong **21px** / 560，格间以 1px `--border-subtle` 竖线分隔、左 padding 17px）；小节标签 `.outline-info-label` 10.5px / 650 / 字距 .14em；底部专注入口按钮 `.outline-focus-entry` 高 43px。数字不使用荧光绿或渐变。

### 6.4 开关、滑块、选择器与主题卡

- **开关 `.settings-toggle input[role="switch"]`**：最终轨道 **36×20px**（圆角 `999px`，`finish.css` 覆盖 shell 的 32×18px），未选中轨道背景 `var(--border-strong)` 加内侧 `inset 0 0 0 1px` 10% 墨色细环（不叠灰色卡片底块）；旋钮 `::before` **16×16px** 正圆（`top: 2px; left: 2px`），关态 `--switch-knob-off`（paper `#ffffff`、night `#ece7dc`），开态 `translateX(16px)` 并换 `--switch-knob-on`（paper `#ffffff`、night 深墨 `#192731` 压浅雾蓝轨道，旋钮/轨道对比 paper 7.15:1、night 7.51:1，均远超非文字 3:1 要求）。**选中轨道背景必须是 `var(--accent)`**（paper 靛青 `#2c5b84` / night 雾蓝 `#9db9d5`），`ios-ui-check.mjs` 硬性断言 `:checked` 使用 `var(--accent)` 且禁止硬编码 iOS 荧光绿。过渡 `background-color` 与 `transform` 走 `var(--dur-med)`（180ms）`var(--ease-out)`。文案 `.toggle-copy strong` 12.5px/600，辅助说明 `small` 11.5px `--text-tertiary`（行高 1.6），行内边距由 `finish.css` 末段收敛为 `6px 0`。
- **滑块 `input[type="range"]`**：控件盒高 **20px**；轨道高 **4px** 圆角 4px，已选段 `--accent`、未选段 `--border-strong`（按内联 `--range-progress` 百分比线性分割）；滑钮 **16×16px**、`--bg-surface` 底、**2px `--accent` 描边** + 3px 8% accent 外光晕（hover 扩至 4px 13%）。右侧读数 `.range-row > b` 为 min-width 46px、11.5px、圆角 5px 的 `--bg-subtle` 小数值牌，而非裸文本。
- **下拉框与复选框**：设置内 `select` 统一高 **32px**、圆角 7px、`--bg-surface` 底 + 1px `--border-subtle`、12px 字、`appearance: none` 配内嵌 12px chevron SVG 图标（右 9px 居中）；PDF 换行开关 `.pdf-wrap-toggle input` 为 16×16px 方框（1.5px `--border-strong`、圆角 4px），勾选后 `--accent` 底 + `--text-on-accent` 勾。
- **主题卡 `.theme-option`**：`.theme-options` 两列网格 `gap: 10px`；卡片圆角 **10px**、上下 padding 7px（`finish.css` 末段）、`box-shadow: inset 0 0 0 1px var(--border-subtle)`、12px 字。预览色票 `.theme-swatch` 高 **46px**（末段最终值，覆盖前段 50px 与 `shell.css` 48px）圆角 7px，内置 CSS 文档线条示意；日间卡 `#f6f3eb` 底 / `#34312b` 字、夜间卡 `#202124` 底 / `#ebe8e1` 字（在 night 全局下未选中的日间卡降为 `#292824` 底 `#bdb6aa` 字防止刺眼）。选中 `.is-active` 用 `box-shadow: 0 0 0 1.5px var(--accent), …` 1.5px 靛青外环 + 右上角 **16×16px** 圆形 `✓` 徽章（`--accent` 底白勾，night 深卡徽章字 `#18232d`），DOM 同步暴露 `aria-pressed`（`ios-ui-check.mjs` 断言）。

### 6.5 命令中心（Ctrl+K）

- **外观与防透字**：面板 `.command-dialog` 宽 `min(640px, calc(100vw - 36px))`、圆角 14px、背景 `--bg-popover`（night `rgba(39, 39, 36, 0.975)`）且面板自身 `backdrop-filter: none`，配合 `--border-strong` 细边与深柔阴影，确保**有效 alpha ≥ 0.95 不透背后字**。选中项与行内 kbd 叠在半透明底上时以最终合成 `effectiveAlpha` 验收。外观细节同时兼容 `ios-ui-check.mjs` 对 `.command-dialog` 使用 `var(--bg-popover)` 的正则契约，改动时保留该 `background-color: var(--bg-popover)` 声明。
- **内部几何**：搜索行 `.command-search-row` 高 **56px**、padding `0 18px`、gap 11px、底 1px `--border-subtle`，搜索图标 17px `--text-tertiary`，输入框 **15.5px** / 字重 450（输入框自身 `outline: none`，焦点由容器底边 `--accent` 调和线表达），右侧 `kbd` 高 23px、10.5px、`--bg-subtle` 底；结果列表 `.command-results` 高 **410px**（`max-height: min(410px, calc(100dvh - 250px))`）、padding `7px 10px 9px`；分组标签 `.command-section-label` 10.5px / 650 / 字距 .11em。
- **选项行 `.command-option`**：固定高 **52px**、圆角 **8px**、padding `7px 13px`、gap 12px；图标位 `.command-option-icon` 30×30px 圆角 7px、svg 18px，选中时图标位转 `--accent-soft` 底 + `--accent-ink` 字（night `--accent` 字）+ 14% accent 细边。主标题 13.5px/600、副说明 `small` 12px `--text-tertiary`（night `#c0baae`，选中 night `#cbc5b9`）。选中 `.is-active` 底 `color-mix(in srgb, var(--text-primary) 7.5%, var(--bg-popover))`（night `rgba(239, 234, 222, .105)`）+ 左 **2.5px** 竖条（`--accent`、上下 13px）。底栏 `.command-footer` min-height 41px、11px `--text-tertiary` 键位提示。
- **行为契约**：支持模糊搜索、最近命令分组、方向键/Home/End 移动并自动 `scrollIntoView` 保持选中项可见、Enter 执行；快捷键标签只写 `Ctrl …` 等跨平台真实键位，**搜索行与命令按钮严禁出现 `⌘` 误导文本**（`r4-visual-check.py` 自动断言 `search_row_has_command_glyph` 与按钮文本无 `⌘`）。命令触发后先退场（`useAnimatedClose`）再执行下一动作，避免模态叠压。

### 6.6 对话框、菜单与 Toast

- 命名弹窗 `.prompt-dialog`（宽 ≤400px）与快捷键帮助 `.shortcut-dialog`（宽 ≤520px）采用 12px 圆角、`--bg-popover` 面与 22px 内边距；输入框 `.prompt-input` 高 38px、圆角 8px、`--bg-inset` 底（focus 时 3px 15% `--accent` 柔光环）；底部 `.prompt-actions` 中 `.text-button` 为 34px 高透明幽灵钮、`.primary-button` 为 34px 高墨底主按钮（`--text-primary` 底 / `--bg-popover` 字）。
- 导出与上下文菜单 `.export-menu` / `.context-menu`：菜单项标题 12px/500 + 次级说明 10.5px `--text-tertiary`，图标 15px；交互遵循 WAI-ARIA `role="menu"` / `[role="menuitem"]`，由 `useMenuA11y.ts` 接管打开首项聚焦、上下键循环、Home/End、Esc 与非抢占式焦点归还（与弹窗同款：仅当焦点仍留在菜单内或 `body` 时才归还触发器）。
- **Toast 与异步提示**：`.toast` 最大宽 420px、圆角 10px、`--bg-popover` 面 + `--shadow-md`，图标 17–18px 按 info / success / error 语义使用现有语义色令牌（不另造荧光色），关闭钮 24px。退场期间由 `useAnimatedPresence` 保留最后一条消息内容并置 `data-state="closing"`，直到 **180ms**（`OVERLAY_EXIT_MS`）结束再卸载，不闪空文案。

### 6.7 欢迎页（无工作区案头）

- **版式骨架**：`.welcome` 不是卡片墙，而是一张铺开的案头纸。双列网格 `minmax(0, 1.14fr) minmax(328px, .86fr)`、`gap: clamp(34px, 4.6vw, 72px)`、`padding: clamp(34px, 5.6vh, 68px) clamp(38px, 5.3vw, 82px)`、背景 `--bg-paper`。背景叠三层极淡纹理：4.5% `--accent` 径向微光与 `--paper-ink-wash` 斜切晕染、5px 网格纸点（opacity .38）、以及右上方超大「**砚**」字水印（`--font-heading`、`clamp(280px, 29vw, 430px)`、opacity .027（night .035）、`rotate(-5deg)`、`pointer-events: none`）。
- **左栏（`.welcome-copy`）**：34×34px 圆角 8px 品牌标 `.welcome-mark` + 12px/700 字距 .23em 品牌字标与副标，下接 1px `--border-subtle` 横线（左端 30×2px `--accent` 起笔）；`h1` 用 `--font-heading`、`clamp(42px, 4vw, 58px)` / 600 / 行高 1.26 / 字距 .018em，`text-wrap: balance`；导语 14.5px `--text-secondary` 行高 1.95；主按钮区 40px 高 L1 CTA + L2 `.text-button`。下方 `.welcome-features` 以 11px `--text-tertiary` 列出本地优先特性，不铺彩色徽章。
- **右栏（`.welcome-aside`）**：以 1px 左竖线分隔（左 padding `clamp(27px, 3vw, 44px)`），无卡片外框。上方起手式预览 `.starter-preview` 透明底、底边 1px 细线、右上 126px Georgia `“` 引号水印（opacity .055），`h2` `--font-heading` `clamp(25px, 2.12vw, 30px)` / 1.5；下方最近文稿 `.recent-list` 用 CSS 计数器生成 `01` 前导零序号（`--font-mono` 9.5px）+ `--font-heading` **15.5px**/600 文档名 + tabular 时间，行 min-height **57px**、圆角 7px（相邻行间 1px 细线），hover 铺 `--bg-subtle` 底并将序号与箭头染成 `--accent-ink`（箭头 `translateX(2px)`）。
- **紧凑适配**：`@media (max-width: 1100px)` 收紧列距至 22px、padding `26px 24px`、`h1` 40px、按钮高 36px、最近行 min-height 44px；`@media (max-height: 700px) and (min-width: 1101px)` 压低上下留白保证矮屏一屏看完。

### 6.8 富文本内容块（代码块、表格、任务列表、引用）

- **富文本代码块（`.milkdown-code-block`）——日间浅米 inset，杜绝发白 token**：块 margin `1.55em 0`、圆角 **11px**（覆盖 `rich-editor.css` 10px）、1px 边 `color-mix(in srgb, var(--r4e-code-fg) 14%, transparent)`（night 用 `--r4e-border-strong`）。顶部工具行 `.tools` 高 **34px**（语言按钮与复制按钮高 25px、圆角 6px、10.5px）；代码区 `.cm-scroller` padding `13px 18px`、行高 **1.68**，块字号 `calc(var(--editor-font-size, 17px) - 1px)`（默认 16px），`.codemirror-host` `max-height: 460px` 超出块内滚动；行号 gutter 宽 36px 透明底、字色 `--r4e-code-muted`。字体沿用 `--r4e-mono`（`var(--font-mono)`）。
- **代码块底色与 token 对比度硬契约**：日间（`paper` 与 `sepia`）`finish.css` 在 `.milkdown-code-block` 局部将 `--code-bg` 与 `--r4e-code-bg` 覆写为**浅米 inset `#f3eee2`**，并在同一局部块给出深色 `--code-fg`（`#292720`）与各 `--code-*` 语法色；夜间保持深墨底 `--code-bg: #161614` 配暖白 `--code-fg: #ece6da`。**每一个语法高亮 token（keyword、string、number、comment/muted、link、fn、tag、attr 及标点默认色）在日间必须对实际计算的浅米底（含当前行合成背景）≥4.5:1，在夜间必须对 `#161614` 深墨底 ≥4.5:1**；本轮正式 dist 实测全部语法 span 的最小对比度为 paper **5.169:1**、night **5.679:1**——严禁直接复用为深底设计的 oneDark 浅亮粉彩铺到浅米 inset 上造成发灰发白。调整日间 token 对比度时须同步核对 `finish.css` 局部 `--code-*` 覆写与 `tokens.css`（以及 `codeTheme.ts` 的全量映射，确保无 token 漏配回落成 `--code-fg` 以外的亮色），并以 `r4-visual-check.py` 新增的逐 token 计算颜色/实际块背景对比度断言为准。
- **表格 `.milkdown-table-block`**：外层 `.table-wrapper` 1px `--r4e-border` 边、圆角 **10px**、`color-mix(in srgb, var(--r4e-paper) 82%, var(--r4e-surface))` 底 + `--r4e-shadow-xs` 轻影。表格本体改用 `--font-ui` **13.5px** / 行高 **1.55**（不继承正文宋体 1.88 行高），`th, td` padding `10px 14px`；表头 `th` 12px / 650 / 字距 .085em + 3.5% 墨色底，偶数行 1.5% 墨色斑马纹、hover 5% `--accent` 淡染。表格行/列插入、表头边界与键盘导航由 `src/lib/tableEditing.ts` 维护，视觉改造不改其交互契约。
- **列表与任务勾选框**：Crepe 结构 `li.list-item > .label-wrapper + .children`，label-wrapper 宽 20px（任务项 22px）；无序圆点为 `0.25em` 当前墨色圆点（二级 0.22em 小方点、三级短横），有序号用 `--font-ui` 0.89em `tabular-nums`。任务勾选框 `.label.checked` / `.unchecked` 为 **16×16px**、1.5px `--r4e-border-strong` 边、圆角 4px、`--r4e-paper` 底；**勾选态 `.checked` 背景与边均为 `var(--r4e-accent)`（靛青，非绿色）**，内部勾线用 `currentColor`（`--r4e-on-accent`）绘制（forced-colors 下切为 `Highlight` 底 `HighlightText` 勾）。
- **引用与数学/图块**：`blockquote` 在 `finish.css` 明确定义为 `--font-serif`（`--r4e-serif`）、`1.01em`、行高 1.9、字距 .024em、`--text-secondary`、**非斜体**（`font-style: normal`）、透明底，左侧 **2px** 竖线 `color-mix(in srgb, var(--accent) 68%, var(--border-strong))`（温润靛青调，不再用朱砂或蓝色块），左 padding `clamp(18px, 2.2vw, 24px)`、上下 margin `1.48em 0`。LaTeX 编辑小框 `.milkdown-latex-inline-edit .ProseMirror` 用 `--font-mono` 12.5px、max-width 294px，不干扰正文基线。

## 7. 图标与品牌规范

- **功能线稿图标（`src/components/IosIcons.tsx`）**：Inkstone 独立原创精密线稿（文件头明确非 Apple / Lucide 资产）。统一 `24×24` viewBox，默认 `size=24`、`strokeWidth={1.65}`、`color="currentColor"`、`stroke` 取 `currentColor`、`fill="none"`、`strokeLinecap="round"`、`strokeLinejoin="round"`、默认 `aria-hidden={true}` 与 `focusable="false"`，所有 SVG props（含 ref）透传且显式属性可覆写默认值。主轮廓落在 18–19px 视觉框（约坐标 3..21）内，斜线取 45°、关键点落在整数或半像素上，保证 14–16px 小尺寸锐利。
- **图标尺寸梯度**：顶栏按钮内 svg 15px（`Search` 14px、`strokeWidth={1.8}`）、标签文档图标 13px、侧栏树图标 14–15px（chevron 13px）、命令面板选项图标 18px（`stroke-width: 1.65` 写在 CSS 以稳定匹配）、窗口内小图标 16–17px。纯图标按钮必须提供 `title` 和/或 `aria-label`，装饰图标保持 `aria-hidden`。现状说明：绝大多数组件已统一从 `IosIcons.tsx` 引入（`CommandCenter.tsx` 尚保留一个 `lucide-react` 的 `Search` 导入），**新增图标一律在 `IosIcons.tsx` 中绘制并复用 `createIcon`，不得再引入不同线宽的新图标库**。下拉框 chevron 等内联图标使用中性灰描边（`finish.css` data-URI 内编码色 `%23908b80`，即 `rgb(144, 139, 128)`）。
- **窗口控制三键（`src/components/WindowControls.tsx`）**：仅在 Tauri 内渲染且仅当 `html[data-desktop-frame="true"]` 时显示。外容器高 **44px**、左侧 1px `--border-subtle` 竖分隔线、`align-self: flex-start`、透明底；按钮宽 **46px**（`min-width: 46px`，coarse 下 `min-width: 44px`）、高 100%（44px）、**圆角 0 直角贴窗右缘**、`cursor: default`、`-webkit-app-region: no-drag`（`finish.css` 外层写的 33×32px 规则特异性低于 `WindowControls` 内部选择器，不生效——改尺寸必须改组件内 `WINDOW_CONTROLS_CSS`）。
- **窗口字形网格**：`.window-glyph` 固定 **24×24** CSS px 盒、1px 描边并对齐半像素行/列防止发虚：最小化为 10×1 真实横条 `M7 12.5h10`（strokeWidth 1、`butt` 端点），最大化为 `7.5,7.5` 起 9×9 空心方框（strokeWidth 1），还原为无共线重叠的错位双方框（`strokeLinejoin="miter"`），关闭为 10×10 的 `M7 7l10 10M17 7 7 17`（strokeWidth 1.1、round 端点）。悬停最小化/最大化铺 `var(--bg-subtle)`，关闭铺 **`#c42b1c`**（active `#a82417`）配 `#ffffff` 字形；`focus-visible` 为 `outline: 2px solid var(--accent)`、`outline-offset: -2px`（关闭键 hover 时环色转白）。专注模式 `.focus-window-bar` 内切换为 40×28px、圆角 6px 的紧凑胶囊键。forced-colors 下统一映射 `ButtonText` / `Highlight` / `HighlightText`。
- **系统与安装器图标母版（[`src-tauri/icons/inkstone-icon-source.svg`](src-tauri/icons/inkstone-icon-source.svg)）**：1024×1024 母版采用「**靛蓝釉圈 · 砚台石身 · 暖瓷方池 · 一滴浓墨 · 角落朱印**」同心方章构图，取代旧叙述中的八瓣青莲：
  - 外圈靛蓝釉边：`32,32` 起 **960×960**、`rx="212"`（22.08%），渐变 `#356b97 → #2c5b84 → #224c72`（中心色即 R4 `--accent`）。
  - 砚台暖墨石身：同心内缩 `64,64` 起 **896×896**、`rx="180"`，暖墨渐变 `#2f343a → #1f1e1b`。
  - 暖瓷方形砚池：`208,208` 起 **608×608**、`rx="132"`，釉面渐变 `#e3d9c4 → #f5f0e6 → #f7f3ea → #f2ece0`。
  - 厚墨滴：精确外公切线路径加顶部 **10px** 圆角（`A10.00 10.00`）的墨滴形，暖墨渐变 `#2f343a → #1f1e1b`——以「砚 + 墨滴」直指产品名 Inkstone，小尺寸只剩墨滴与浅池仍有高对比。
  - 右下朱砂小方印：`668,668` 起 **100×100**、`rx="22"`，渐变 `#b0442f → #a63d28`（印色即 `--seal`），面积仅占 1024 画布的 **0.95%**（远低于 8% 印章面积上限）。
- **应用内品牌标（[`src/assets/brand-mark.svg`](src/assets/brand-mark.svg)）**：128×128 视图盒的圆形青花瓷盘变体——外圈钴蓝环（r=62，`id="cobaltRim"`，渐变 `#3D74A6 → #2C5B84 → #1F4466`）、瓷白釉盘（r=51，`id="porcelain"` 径向渐变 `#FDFBF7 → #F6F1E6 → #E8E0CF`）、底部钴蓝弧口（`stroke="#2C5B84"`、`stroke-width="11.5"`、round 端点）与中央浓墨滴（`id="brush"`，`#33322E → #252421 → #1F1E1B`）。用于顶栏 `.brand-mark`（22×22px、CSS 圆角 6px）、欢迎页 `.welcome-mark`（34×34px）和网页 favicon。
- **品牌资产硬契约**：`ios-ui-check.mjs` 断言 `brand-mark.svg` 含 `viewBox="0 0 128 128"`、`id="cobaltRim"`、`id="brush"`、`aria-label="Inkstone 青花瓷盘标识"`，且不得包含 `<script>`、`<image>`、`foreignObject` 等外部或可执行元素——重绘或改名时必须保留这些锚点。打包图标由 `inkstone-icon-source.svg` 经 Tauri 图标生成器重建 `32x32.png`、`128x128.png`、`icon.ico`（`tauri.conf.json` `bundle.icon` 引用）。系统任务栏固定同一枚主标，不随日/夜主题切换轮换；任何图标更新必须检查 16/24/32/256px、浅深任务栏底色、安装器与应用内 22px 顶栏表现。

## 8. 动效、无障碍与降级矩阵

- **动效哲学**：快速、克制、无廉价回弹。令牌时长 `--dur-fast: 110ms`、`--dur-med: 180ms`、`--dur-slow: 260ms`；默认缓动 `--ease-out: cubic-bezier(0.2, 0, 0, 1)`，`--ease-spring: cubic-bezier(0.2, 0.9, 0.3, 1)`（`--spring` 别名）仅留给极少数连续滑动。实际组件惯例：窗口键与命令选项背景色过渡 `90ms ease`；标签、按钮背景与字色 `var(--dur-fast)`；分段滑块位移、开关轨道与旋钮 `var(--dur-med)`；弹层 presence 退场 `OVERLAY_EXIT_MS = 180`（ms）。**输入、滚动、打字、正文重排不做装饰动画**；唯一循环动画是保存中状态点 `r4-breathe` 1.1s 呼吸，reduced-motion 下关闭。
- **生命周期（`src/lib/useAnimatedClose.ts`）**：`useAnimatedPresence(open, duration)` 管理外部受控浮层的 `present`/`closing` 状态（对应 CSS `data-state="open"` / `"closing"`），`useAnimatedClose(onClose)` 将用户 Esc/按钮关闭收敛为幂等的单次退场流程；`prefersReducedMotion()` 为真或 `duration <= 0` 时立即卸载，不白等 180ms。
- **键盘流契约**：全局快捷键在 `App.tsx` 统一注册，第一行先做 `if (isImeKeyEvent(event)) return;`，并在任一弹层打开时隔离背景快捷键：`Ctrl+K` 命令中心、`Ctrl+E` 或 `Ctrl+/` 切换富文本/源码、`Ctrl+F` 查找、`F3`/`Shift+F3` 查找下/上一处、`Ctrl+Shift+D` 专注、`Ctrl+P` 打印、`Ctrl+S`/`Ctrl+Shift+S` 保存/另存、`Ctrl+N` 新建、`Ctrl+O`/`Ctrl+Shift+O` 打开文件/文件夹、`Ctrl+W` 关闭标签、`Ctrl+Tab`/`Ctrl+Shift+Tab` 前后标签、`F1` 快捷键帮助。其中 `Ctrl+/` 通过捕获阶段监听 `event.code === "Slash"` 并 `stopPropagation()`，防止 CodeMirror 的 `Mod-/` 把它吃成 HTML 注释切换。标签内 roving tabindex（激活项 `tabIndex=0`，其余 `-1`）支持左右键、Home/End、Enter/Space；文件树支持方向键、Home/End、Enter/Space 与 `Shift+F10` 菜单。
- **IME 保护（`src/lib/keyboard.ts`）**：`isImeKeyEvent` 同时检查 `event.isComposing`、`event.nativeEvent?.isComposing` 与 `event.keyCode === 229`。所有自定义键盘处理（全局快捷键、标签键、命令列表、编辑器快捷键）必须先过此守卫，保证中文/日文候选窗确认键不被当作执行命令。`r4_perf_check.py` 在真实页面实测 IME 组合输入不留重复拼音。
- **模态焦点圈闭与归还（`src/lib/useModalA11y.ts`）**：打开时记录 `previous = document.activeElement`，下一帧聚焦首个可聚焦控件（无则容器本身）；Tab / Shift+Tab 在首尾可聚焦元素间循环圈闭；Escape 在未 `defaultPrevented` 且非 IME 时关闭。清理时**仅当当前焦点仍在弹层内部或等于 `document.body` 时才 `previous?.focus()`**，避免用户点击外部后焦点被强行抢回触发器。`useMenuA11y.ts` 用同一非抢占原则处理菜单焦点归还。
- **对比度与 `:focus-visible`**：所有正文、次要、三级文字、按钮标签与代码语法 token 在实际合成背景上对比度 **≥ 4.5:1**。全局焦点环由 `finish.css` 统一为 `:is(button, a, input, select, textarea, [role="tab"], [tabindex]):focus-visible { outline: 2px solid var(--border-focus) !important; outline-offset: 2px; }`；鼠标点击不触发外环。两个例外内部输入框（`.command-search-row input`、`.search-box input`）自身 `outline: none !important`，由外层容器 `:focus-within` 画边框与柔光，避免双层焦点环。ProseMirror 本体 `outline: none`，靠 `--accent` 光标与选区色表达焦点。
- **44px 粗指针触控契约（`@media (pointer: coarse)` 计算尺寸必须达标）**：桌面精细指针保持 26–34px 紧凑控件视觉；真实触屏指针下，**所有主要操作与导航目标计算命中盒 ≥ 44×44px**，包括 `.command-trigger`（≥44×44px，窄屏收起文字后同样 ≥44×44px）、`.header-actions .icon-button`（44×44px）、`.share-button`（min-width 44px、高 44px）、`.mode-switch button`（min-height 44px，配合壳层工具条高度预算）、`.window-control`（`WindowControls` 内联样式已保证宽 46px、min-width 44px、min-height 44px）、侧栏 `.sidebar-ws-trigger`（44px）、`.tree-row`（height/min-height 44px）以及大纲头主要操作按钮（44px）。次级行内图标 `.tree-more` 不得妨碍所在 44px 行高的有效触控。
- **粗指针覆写被末层非媒体规则压过的根因与铁律**：经选择器特异性计算，当前 `shell.css` / `sidebar.css` 里的早期 coarse 规则会被后导入的 `finish.css` 非媒体尺寸规则覆盖——`.command-trigger` 的 coarse 选择器为 (0,4,0) 对 `finish.css` 的 `html[data-theme] .app.studio-r3 .command-trigger` (0,4,1)（且 `shell.css` 另有 `@media (max-width: 760px)` 32px 规则）；顶栏 `.icon-button` coarse (0,5,0) 对 `finish.css` (0,5,1)；`.tree-row` 与 `.sidebar-ws-trigger` 两边同为 (0,6,1) 但 `finish.css` 后导入。**因此粗指针 44px 覆写必须集中放在导入链末层 `finish.css` 末尾的 `@media (pointer: coarse)` 块（位于一切非媒体尺寸规则之后），并使用与对应非媒体规则完全相同或更高的上下文选择器同时声明 `width`/`min-width`/`height`/`min-height`/`flex-basis`，对窄屏再加 `@media (pointer: coarse) and (max-width: 760px)` 显式确保宽度 ≥44px。窄屏只允许隐藏 `.command-trigger` 内部文字与 `kbd` 标签，绝不缩小命中盒。验收以 Playwright 真实 `getBoundingClientRect()` 计算尺寸 ≥44px 为准（不能只看源码里是否存在 `@media (pointer: coarse)` 字符串）。**

降级矩阵（任一降级触发时，功能、DOM 角色与键盘路径完全不变）：

| 模式 | 触发方式 | 材质与色彩降级 | 动效 / 图标行为 |
| --- | --- | --- | --- |
| 用户减少透明 | `settings.reduceTransparency = true` → `.app.reduce-transparency` + `clearEffects()` 移除 `data-native-glass` | `--bg-popover: var(--bg-surface)`、别名重声明、`--blur-*: 0px`、环境光透明、浮层落影降为 `--shadow-sm`；command/settings/popover 实色 `var(--bg-surface)`（night 命令框 `#292925`），scrim 纯墨色无模糊 | 焦点圈闭、快捷键不变 |
| 系统减少透明 | `@media (prefers-reduced-transparency: reduce)` | 与 `.reduce-transparency` 等效（tokens 5b + overlays/shell/finish 同步实色去 blur） | 不变 |
| 增强对比度 | `@media (prefers-contrast: more)` | paper 次/三级字加深至 `#2d2b26` / `#3c3a34`，night 提至 `#ece8df` / `#d6d1c5`；边界加深/提亮（paper `#9d9688`/`#6e6759`，night `#777267`/`#9e988b`），`.app.studio-r3` 内 `--border-subtle` 对齐 `--border-strong`；浮层 `var(--bg-surface)` 实心，所有 `--shadow-*: none`，blur 0px | 按钮、主题卡、标签边界额外转 `--text-secondary`（`shell.css`） |
| Windows 强制高对比 | `@media (forced-colors: active)` | 全部令牌映射系统色关键字（`Canvas`、`CanvasText`、`Highlight`、`HighlightText`、`LinkText`、`ButtonText`），背景 `Canvas`、正文 `CanvasText`、主行动/选中 `Highlight` 系；阴影/模糊/环境光清零 | 窗口键 hover 转 `Highlight`/`HighlightText`、焦点环 2px `Highlight`；勾选框 checked 用 `Highlight` 底 `HighlightText` 勾；侧栏树 hover/选中用 `Highlight`/`HighlightText` |
| 减少动态效果 | `@media (prefers-reduced-motion: reduce)` | 材质不变 | `--dur-fast`、`--dur-med`、`--dur-slow` → `0.01ms`，`--spring`/`--ease-spring` 回退 `--ease-out`；各表将动画/过渡压至 ≤0.01ms 并 `scroll-behavior: auto`，侧栏/大纲/富文本子元素 `animation/transition: none !important`；JS 退场立即完成 |
| 非桌面 / 非 Tauri 运行时 | 无 `window.__TAURI_INTERNALS__`（浏览器、`__PERF_FS` 测试） | `syncDesktopGlass` 不写 `data-native-glass`，纯 CSS 实色外壳正常显示 | 不渲染原生窗口三键、不写 `data-desktop-frame`，避免调用 Tauri IPC |

- **调试端口安全纪律**：`src-tauri/src/lib.rs` 仅当环境变量 `INKSTONE_CDP_PORT` 设为非零端口号时才给 WebView2 注入 `--remote-debugging-port={port} --remote-debugging-address=127.0.0.1`（只绑本机环回地址）。正常用户启动不设置该变量，绝不开放任何远程调试端口；自动化脚本不得要求在生产代码里常驻开放 CDP。

## 9. 打印规范

- **双层打印保护**：`tokens.css` `@media print` 在令牌层强制 `color-scheme: light`、纸白 `#ffffff`、墨色阶 `#000000`/`#222222`/`#444444`、细线 `#dddddd`/`#cccccc`，并把代码块令牌转浅底深字（`--code-bg: #f5f5f5`、`--code-fg: #1a1a1a` 及深色印刷语法色），同时清零 blur 与阴影；`finish.css` `@media print` 用高特异性 `!important` 负责最终 DOM 展开与纸墨样式。
- **页型与页边距**：`finish.css` 静态兜底为 `@page { size: A4; margin: 18mm 16mm; }`；真实打印前 `App.tsx` `applyPrintSettings()` 在 `<head>` 末尾注入 `<style id="inkstone-print-settings">`，按用户设置写 `@page { size: A4|Letter|A5; margin: <8–30 夹取值>mm; }`（默认 `pdfPageSize: "a4"`、`pdfMarginMm: 16`，故实际默认页边距为 **16mm**），并附带 `h1–h6 { break-after: avoid-page; page-break-after: avoid; }`、`p { orphans: 3; widows: 3; }` 与表格/图片/Mermaid 防跨页撕裂规则。
- **隐藏全部工作台 chrome**：打印时 `.app-header`、`.sidebar`、`.sidebar-scrim`、`.outline-panel`、`.tab-strip`、`.document-toolbar`、`.statusbar`、`.find-bar`、`.frontmatter-note`、`.conflict-banner`、`.toast`、`.busy-line`、`.command-backdrop`、`.modal-backdrop`、`.popover`、`.focus-window-bar`、`.editor-paper::before` 全部 `display: none !important`；同时隐藏 Crepe 编辑器浮层小部件（`.milkdown-toolbar`、`.milkdown-block-handle`、`.milkdown-slash-menu`、`.milkdown-link-preview`、`.milkdown-latex-inline-edit`、表格手柄/拖拽预览、代码块 `.tools`、`.heading-fold`、`.ProseMirror-widget`、`.cm-announced` 等），只输出纯正文。
- **容器解约束**：`.workspace-shell`、`.main-column`、`.editor-viewport`、`.editor-paper`、`.rich-editor-shell`、`.rich-editor-root`、`.milkdown` 与 `ProseMirror` 全部强制 `display: block !important`、`width/max-width: auto/none !important`、`height/min-height/max-height` 解除限制、`overflow: visible !important`、margin/padding 归零（`ProseMirror` 内边距归零）、圆角 0、边框与阴影去除，`html, body, #root, .app.studio-r3` 白底 `#fff` 深字 `#111`，彻底消除屏幕滚动容器把长文截成一页的问题。
- **省墨纸面排印**：正文 `ProseMirror` 用 `var(--font-serif)`、**11.5pt**、行高 **1.75**、字距 .01em、字色 `#111`（段落/列表/引用 `#222`）；标题 `var(--font-heading)`、weight 600、`font-synthesis: auto`、`break-after: avoid-page`；链接字色 `#111` 保留下划线（下划线色 `#555`）且不打印 URL 后缀（`a[href]::after { content: "" !important; }`）；引用改为 `1.5pt solid #777` 左竖线 + 透明底 + `break-inside: avoid`；行内代码浅底 `#f2f0ea`、深字 `#111`。
- **代码块转浅底省墨（核心防呆）**：打印时 `.milkdown-code-block` 背景强制 **`#f6f4ee`**、边框 `1px solid #ccc`、圆角 4pt、`margin: 12pt 0`、`break-inside: avoid`，局部 `--code-bg`/`--r4e-code-bg` 也锁定 `#f6f4ee`；并强制块内所有子元素与 `.cm-line span` 为 **`color: #1b1a17 !important; background-color: transparent !important; text-shadow: none !important`**——即使夜间主题带彩印代码，落纸也统一变浅底墨字，绝不出现深墨块大面积耗墨或彩色浅字在浅底上消失。`.codemirror-host` `max-height: none !important` 完整展开全部代码行，行号字色 `#666`。`settings.pdfWrapCode` 为 `true` 时注入规则强制 `pre` 与代码块各行 `white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word` 折行，为 `false`（默认）时保留不换行横向溢出控制。
- **表格与分页安全**：打印表格 `border-collapse: collapse !important`、单元格 `0.5pt solid #b8b4aa` 边、去底色透明，`thead { display: table-header-group }` 跨页自动重复表头；`tr, img, svg, .milkdown-code-block, .katex-display` 与表格整体均设 `break-inside: avoid(-page)`。
- **真实就绪后再打印**：若当前不在富文本模式或 `richReadyRef.current` 尚未为真，打印动作只设 `pendingPrintRef.current = true`（必要时切回 `rich` 模式）并提示「正在准备排版，完成后打开打印窗口…」；待 `handleRichReady` 回调里执行 `applyPrintSettings()` 后再 `window.print()`，绝不对 Suspense 占位页调起系统打印。

## 10. CSS 工程纪律与验证命令

### 10.1 `main.tsx` 导入顺序与四层收敛关系

`src/main.tsx` 按以下**固定顺序**静态导入 12 个 CSS 文件（后导入者覆盖先导入者；全部 CSS 内**禁止 `@import`**，`ios-ui-check.mjs` 强制检查）：

1. `./theme/tokens.css` — **令牌底座与旧变量别名映射**（单一事实源、降级/打印令牌）。注意：`tokens.css` 文件头注释里仍留有「本文件应最后导入」的早期草稿文字，**与当前代码不符，以 `main.tsx` 实际顺序（第 1 位）为准**；后续各层通过引用 `var(--token)` 继承并局部覆写变量，正常工作。
2. `./styles.css` — **旧基础层**（重置、通用控件、Crepe DOM 结构校准与历史选择器契约）。
3. `./ios.css` — **旧 iOS 材质/尺寸层**（玻璃参数、`--w-sidebar`/`--w-outline`、粗指针与媒体查询兜底）。
4. `./daynight.css` — **旧双境主题覆写层**（其硬编码色多被 `tokens.css` 旧变量映射中和；保留选择器契约）。
5. `./studio.css` — **R3「一纸工坊」壳层骨架**（`.studio-r3` 布局、`--studio-side-w: 240px`、`--studio-ol-w: 224px`、窄屏抽屉与专注骨架）。
6. `./styles/shell.css` — **R4 外壳层**（顶行 46px/标签 38px/工具条 36px/状态栏 25px 几何、顶栏/标签/工具条/状态栏与设置面板基础布局）。
7. `./styles/sidebar.css` — **R4 侧栏层**（`.sidebar-r4` 组件规则与 `--sb-*` 局部别名）。
8. `./styles/outline.css` — **R4 大纲与统计层**。
9. `./styles/overlays.css` — **R4 浮层组件层**（命令面板、对话框、菜单、Toast 的 `data-state` 动效与材质）。
10. `./styles/source-editor.css` — **R4 源码编辑器层**（等宽栈、gutter 宽度与 !important 防覆盖规则）。
11. `./styles/rich-editor.css` — **R4 富文本层**（`--r4e-*` 令牌别名、版心、标题/表格/代码块/引用结构）。
12. `./styles/finish.css` — **R4.1 最终收口层**（内部再分 Pass 1 与 Pass 2，**Pass 2 后段同名规则覆盖 Pass 1 前段值**）。

- **组件内联样式表**：`WindowControls.tsx` 在组件内渲染 `<style>`（位于 body，DOM 顺序晚于 head 中的打包 CSS，且自带 `html[data-theme] .app.studio-r3 …` 高特异性选择器），专门保证窗口三键不被 `shell.css`/`finish.css` 的通用 `.window-control` 宽度规则改写。
- **四层旧表的收敛方式**：`styles.css`、`ios.css`、`daynight.css`、`studio.css` 四层旧表现在承担「历史 DOM/选择器/行为契约底座」（不少测试断言直接检索其中的类名与契约字符串，如 `.is-focus .document-toolbar`、`.app.reduce-transparency`）。收敛纪律是：**保留其 DOM 与选择器契约，视觉规则由后导入的 R4 组件表与 `finish.css` 接管**，不在旧表里大面积重写制造回归，也不靠删除旧文件图省事。
- **禁止再新建补丁覆盖层**：严禁新增 `fix.css`、`override.css`、`polish2.css` 之类文件并在 `main.tsx` 末尾追加来「压住上一个补丁」。常规组件规则写回对应的 R4 组件表（`shell.css` / `sidebar.css` / `outline.css` / `overlays.css` / `source-editor.css` / `rich-editor.css`）；跨模块的最终一致性精修才进入 `finish.css`。发现同文件内已有 Pass 1/Pass 2 重复声明时，优先就近修改或明确注释最终生效值，不再叠加第三层。
- **令牌消费与特异性纪律**：组件 CSS 只引用 `var(--语义令牌)`，不写死主题 hex；局部 `--sb-*`、`--r4e-*` 别名必须以 `var(--全局令牌, 兜底值)` 定义，且 `finish.css` 用到的 `.editor-paper` 高优先级选择器（如重复的 `[data-theme][data-theme]` 仅用于压过运行时注入的 Crepe 内联/动态样式）属受控手段，普通外壳规则不得滥用重复属性选择器与 `!important`。
- **状态媒体查询的位置纪律**：`@media (pointer: coarse)`、`@media (prefers-contrast: more)`、`@media (forced-colors: active)`、`@media (prefers-reduced-motion: reduce)`、`@media (prefers-reduced-transparency: reduce)` 若写在样式表前部，会被文件后部同特异性的布局规则或 `@media (max-width: …)` 覆盖（`.command-trigger` 32px 即实证）。状态媒体覆写统一放在所属表末尾或 `finish.css` 末尾，且特异性 ≥ 被覆盖规则。
- **`tokens.css` 静态门禁解析细节**：`ios-ui-check.mjs` 用正则匹配每个 `[data-theme="…"]` 块内 `--bg-paper`、`--text-primary`、`--text-secondary` 的**第一个 hex** 与 `--bg-popover` 的 `rgba` alpha 做断言。因此每个主题块的基础声明块必须自身达标，R4.1 暖象牙微调写进对应的 paper/sepia 块或同特异性后置块时，绝不挂到裸 `:root` 上污染夜间。

### 10.2 性能、分包与 Rust 体积纪律

- **编辑器分包边界**：`RichEditor` 与 `SourceEditor` 均通过 `React.lazy(() => import(...))` 拆为独立异步 chunk（`App.tsx`），不进首屏静态闭包、不出现在 `index.html` 的 `modulepreload` 中。`loadSourceEditor` 使用模块级缓存 Promise 供 `lazy` 与预热共享，加载失败清空缓存使用户主动 `Ctrl+E` 可重试，预热失败静默吞掉不触发重试风暴。HTML 导出、DOCX 导出（`docx-export.ts`）与 `marked` 亦按需动态加载，不进冷启动主包。
- **空闲预热与往返**：首屏挂载后由 `setTimeout`（`SOURCE_EDITOR_PREWARM_MS = 1200` ms，卸载清理）预取 `SourceEditor` 分包，不与首屏纸面/富文本争抢解析；若恢复的草稿已是 `source` 模式则立即 `loadSourceEditor()`。切换模式就绪回调中 `prewarmOnIdle` 用 `setTimeout(..., 700)` 预热另一编辑器（刻意不用 `requestIdleCallback`，避免空闲回调被推迟到首次切换之后）；切换通过 `captureScrollContext` / `restoreScrollContext` 保持相对滚动位置，并在 `requestAnimationFrame` 记录绘制指标。
- **禁止 vendor 强捆与闭包预算**：`vite.config.ts` 明确禁止用 `manualChunks` 把 CodeMirror/Milkdown 或 React 强行打进 vendor 包（共享 CodeMirror 异步引用会触发 TDZ 循环），`chunkSizeWarningLimit: 800`（kB）对应离线富文本 chunk（实测约 761 kB raw），入口与源码包均远低于此限。首屏静态闭包 R4 实测锚点 **354,494 B raw / 109,142 B gzip**（gzip level 6、mtime=0，各闭包成员独立压缩；主入口 353,378 B raw / 108,515 B gzip），相对 S2 基线 **981,777 B raw / 321,310 B gzip** 大幅下降，验收时不允许回升；SourceEditor 独立分包、DOMContentLoaded 时不请求 SourceEditor、空闲等待后预取请求数 ≥1 且预热期间不挂载编辑器 DOM，均由 `r4_perf_check.py` 断言。
- **渲染与计算性能**：`Sidebar`、`Outline` 以 `memo()` 包装（`MemoSidebar` / `MemoOutline`），回调通过 `useLatestCallback` 与 `useMemo` 保持引用稳定；大纲/统计基于延迟值与可见性计算，输入过程通过 `src/lib/editorScheduler.ts` 与 `editorMetrics.ts` 调度与埋点（`installWindowProbe`、`observeLongTasks`）。打字 p95 对比基线回退不得超过 30%（`r4_perf_check.py --compare-baseline` 门禁），长任务 >50ms 被记录审查。
- **Rust release 体积优化铁律**：`src-tauri/Cargo.toml` 的 `[profile.release]` 必须保持 **`lto = true`、`opt-level = "s"`、`strip = true`**，保证 release exe 回落到约 **7.84 MB**（7,844,352 B 量级）而非 `lto = "thin"` + `opt-level = 3` 的 ~10 MB 膨胀产物；任何优化构建时间的改动都不得以牺牲发布包体积与安装包体积为代价。版本号统一 `0.3.0`（`package.json`、`tauri.conf.json`、Cargo 包与安装器 `DisplayVersion` 一致）。

### 10.3 真实可跑的验证命令

以下命令均在仓库根目录 `inkstone-upstream` 下执行。标「需 1420 服务」的脚本默认访问 `http://127.0.0.1:1420`（`vite.config.ts` 配置 dev 端口 `1420`、`strictPort: true`），先执行 `npm run build` 后另开终端跑 `npm run preview -- --host 127.0.0.1 --port 1420`（或 `npm run dev -- --host 127.0.0.1 --port 1420`）即可。

```bash
# 1) 前端生产构建（tsc 类型检查 + vite build，产出 dist/）
npm run build

# 2) Rust 单元测试（项目级修复后裸命令必须直接 exit 0）与 release + NSIS 构建
cargo test --manifest-path src-tauri/Cargo.toml
npm run tauri build

# 3) 进程内组件/令牌/品牌契约检查（无需浏览器与端口，内置 Vite SSR）
npm run test:ui
# 等价于 node scripts/ios-ui-check.mjs，也可写进 npm scripts 直接调用

# 4) R4 视觉/对比度/命令面板/夜间去绿/源码 gutter/键盘综合审计（自起随机环回端口，无需 1420）
# 截图尺寸 1440×900 与 980×640；产物写入 --out（report.json + screenshots/）
python scripts/r4-visual-check.py --dist dist --out ../analysis/r4-artifacts/r4-visual
# 注：--dist 必须含已构建 index.html；不传 --dist 时默认找 <out>/dist 快照

# 5) 需要 1420 预览/开发服务的 Playwright 浏览器回归
python scripts/ios-motion-e2e.py                 # 动效、焦点与降级（或 npm run test:ios:motion）
python scripts/ui-v2-check.py                    # 多场景视觉基线截图（--url 默认 127.0.0.1:1420）
python scripts/commercial-ux-e2e.py              # 键盘流与焦点管理（或 npm run test:commercial）
python scripts/comprehensive-review-e2e.py       # 综合回归（npm run test:review 还会串跑最近路径等）
python scripts/markdown-syntax-e2e.py --label current
# 上一条或 npm run test:markdown 默认独立 Chromium；连真实 WebView2 用 --cdp --port <调试端口>
npm run test:perf:source                         # source_typing_e2e.py 分别跑 ascii 与 cjk 源码输入

# 6) Node 纯逻辑回归与 R4 分包/性能冒烟（脚本自行拉起 vite preview，默认端口 1436）
node scripts/recent-paths-regression.mjs
python scripts/perf/r4_perf_check.py --dist dist --port 1436 --label release
# r4_perf_check 报告默认写 <dist>/r4-perf-report.json；对比基线加 --compare-baseline <before.json>

# 7) 留档打包（必须附本次新生成的 verification JSON，禁止复用旧 BUILD-INFO）
python scripts/package-release.py --verification <verification.json> --target <构建说明>
```

- **各门禁覆盖重点（不允许为过关放宽行为断言）**：
  - `scripts/ios-ui-check.mjs`（`npm run test:ui`）：SSR 渲染断言 `paper`/`night` 主题属性、`sepia → paper` 迁移、`aria-pressed`、图标 `focusable="false"`；CSS 包含 `[data-theme="sepia"]`、八种降级/响应式媒体查询（`max-width: 760px`、`max-width: 400px`、`pointer: coarse`、`prefers-contrast: more`、`forced-colors: active`、`prefers-reduced-motion: reduce`、`prefers-reduced-transparency: reduce`、`print`）、`.app.reduce-transparency` 与 `.is-focus .document-toolbar`，无 `@import`；三主题 `--text-primary`/`--text-secondary` 对纸面 ≥4.5:1、`--bg-popover` alpha ≥0.95；paper 色温与 `--accent` 靛青校验、night 去绿幕 `--accent` 非荧光校验；开关 `:checked` 用 `var(--accent)`；品牌 SVG 契约。
  - `scripts/r4-visual-check.py`：在隔离静态 `dist` 快照 + `scripts/perf/tauri_mock.js` 上驱动真实 React UI，截取 **1440×900** 与 **980×640** 场景图；检查页面/控制台零报错、布局几何、按 WCAG 相对亮度 + alpha 合成背景计算的文字对比度 ≥4.5:1（代码块语法 token 对比度断言一并在此收口）、夜间计算态 `--bg-paper`/`--bg-shell` 去绿（spread ≤18、G-R ≤4、R ≥G-2）与根/`.app` 令牌一致性（收口项）、命令面板有效 alpha ≥0.95 且无 `⌘`、源码模式等宽栈与 `.cm-line` 字号统一（spread <0.5px）且折叠 gutter 不压行号、键盘操作。退出码非 0 即未通过。
  - `scripts/ios-motion-e2e.py`、`ui-v2-check.py`、`commercial-ux-e2e.py`、`comprehensive-review-e2e.py`、`markdown-syntax-e2e.py`：分别验证浮层动效与 `prefers-reduced-motion`/`reduceTransparency`/高对比降级、多场景视觉基线、商业桌面键盘流与焦点圈闭/归还/不抢焦、综合功能与数据安全回归、CommonMark/GFM/LaTeX 语法真实渲染。视觉基线更新必须逐条说明，键盘/aria/保存/数据安全断言一律不放宽。
  - `scripts/perf/r4_perf_check.py`：检查 `SourceEditor-*`/`RichEditor-*` 不在入口静态闭包或 modulepreload 中、入口含 `SourceEditor` 动态引用、Ctrl+E 首次切换懒加载无挂起无 `.editor-error`、往返后富文本与源码内容完整、模拟磁盘落盘标记完整、ASCII/中文/IME 组合输入三轮无重复拼音残留、零 `pageerror` 以及空闲预热行为。
- **真实安装版最终验收纪律**：release + NSIS 安装包构建后静默安装覆盖本机；核实注册表 `DisplayVersion` 与安装版 exe `FileVersion`/`ProductVersion` 均为 `0.3.0`，核实安装版与构建产物哈希关系（若仅差 Tauri bundle-type 标记字节须字节级证明）；以非零 `INKSTONE_CDP_PORT` 启动真实安装版并仅连 `127.0.0.1` CDP 复验 R4 主题、夜间 `<html>`/`.app` 根令牌一致、命令面板 alpha 与无 `⌘`、开关靛青/雾蓝非荧光绿、代码块各 token 对比度 ≥4.5:1；结束后用 `CloseMainWindow` 正常关闭并确认退出码 0、无残留 `inkstone.exe` 进程。