# Inkstone 0.3.0 · R4「纸墨骨架 + 现代精密外壳」发布说明

> 发布日期：2026-12-22　｜　源码基线：`main` @ `7ff39ca4d453b7f0d7c9f9a6ff6ddf8d7781e097` + 未提交 R4 工作区　｜　平台：Windows x64

## 1. 这一版是什么

0.3.0 是一次视觉系统、编辑器体验与前端装载性能的系统性重构，保留 Inkstone 的本地优先、数据格式、按键契约与原生无边框窗口，不改变用户文稿。正文保持温润纸面与宋体书卷排印；外壳由高饱和玻璃蓝色收敛为中性暖灰、发丝边界与克制的青花靛青。朱砂只留给印章、未保存与冲突语义。设计规范已同步重写为 `DESIGN.md`（R4 规范，与最终 CSS 级联与实测值一致）。

### 视觉与交互亮点

- **两种材质、一个语言**：正文是暖白纸、墨色阶与宋体标题/正文；顶栏、标签、侧栏、大纲、状态栏、设置、菜单、命令中心采用低对比暖灰容器。通过留白、1px 边界和字重建立层级，不再叠灰色卡片或使用大蓝 slab 主按钮。
- **统一令牌**：`src/theme/tokens.css` 作为单一语义令牌源驱动外壳、纸面和强调色，兼容旧 `var(--...)` 引用；`src/main.tsx` 明确按 tokens → base → shell → components 顺序加载，样式收敛进 `src/styles/` 分层。日间/夜间令牌的特异性已修正：在 `<html data-theme="night">` 下，`document.documentElement` 与 `.app` 的全部 19 个语义色令牌完全一致，body/html 根背景同为深色，直接挂到 body 的 portal 也不会串入日间米白。
- **青花日间**：应用根与 `documentElement` 令牌均为外壳 `#f1eee8`、纸面 `#fbf8f1`、主强调 `#2c5b84`；`.editor-paper` 的真实计算背景为 `rgb(251, 248, 241)`。
- **墨玉夜间去绿**：应用根与 `documentElement` 令牌均为外壳 `#171715`、纸面 `#1e1e1b`、强调 `#9db9d5`；编辑器真实背景为 `rgb(30, 30, 27)`，根节点与 body 计算背景为 `rgb(18, 18, 16)`，暖中性 R≈G≥B，无旧墨绿幕、无 `#34c759` 荧光绿开关。
- **命令中心**：日间实测背景 `rgba(253, 251, 246, 0.976)`，夜间 `rgba(39, 39, 36, 0.976)`，均为实感底色 alpha 0.976、无渐变底图；Windows 显示 Ctrl/Shift 等真实键帽，不含误用的 ⌘；方向键移动选中项、Esc 关闭并把焦点归还编辑器。窄屏粗指针（`@media(pointer:coarse)`）下顶栏 `.command-trigger` 触控目标已达 44px。
- **设置、代码块与细节**：开关为青花靛青轨道配白/陶色钮（安装版三枚开关全部置 ON 实测轨道 `rgb(44,91,132)`/`rgb(45,92,132)`，无荧光绿、无灰补丁卡）；日间代码块为浅米 inset 底，所有语法高亮 token 对实际合成背景的 WCAG 对比度实测均 ≥4.5:1（日间最低 5.169:1，安装版实测 5.155:1；夜间最低 5.679:1），不再发白；源码模式使用 Cascadia/Consolas + 中文 sans 回落的等宽栈，折叠 gutter 与行号分离；统计、欢迎、大纲、侧栏与富文本/表格/数学/图片同步精修。
- **新应用图标**：更新砚墨主标识 SVG、Windows ICO/PNG 与全平台打包图标，安装器、任务栏与窗口品牌统一。
- **无障碍/降级**：保留并验证 reduceTransparency、prefers-reduced-motion、forced-colors；键盘焦点圈闭、焦点归还、Ctrl+K/E/F、Ctrl+Shift+D、IME 保护不回归。最终全量自动检查见 C2 报告 `analysis/r4-artifacts/c-verify/summary.md`（全部 exit 0）。

## 2. 可量化性能

### 2.1 包体与装载边界（最终 Release 构建重新产出的 `dist`，Vite 8 Rolldown）

| 指标 | W4 同树分包前 | v0.2 / S2 既有参考 | v0.3.0 最终实测 | 收益 |
| --- | ---: | ---: | ---: | --- |
| 主入口 JS raw | 679,637 B | 663,906 B | **353,378 B（353.38 kB）** | 较分包前 −48.00%；较 S2 −46.77% |
| 主入口 JS gzip | 225,172 B | 219,139 B | **108,515 B（108.52 kB）** | 较分包前 −51.81%；较 S2 −50.48% |
| 首屏静态 JS 闭包 raw / gzip（入口 + rolldown runtime modulepreload） | 997,508 / 328,453 B | 981,777 / 321,310 B | **354,494 / 109,142 B** | 较 S2 −63.89% / −66.03% |
| SourceEditor | 无独立 chunk，静态回流 | 静态合入主入口 | **独立懒加载 `SourceEditor-Cq0eHgqR.js`，5,587 B raw / 2,267 B gzip** | 首屏不预载 CodeMirror/源码编辑器运行时，空闲时才预取 |
| RichEditor | — | 异步 chunk | **`RichEditor-C0HOarP9.js`，761.54 kB raw / 238.09 kB gzip，独立异步** | 富文本重型运行时不进首屏静态闭包 |
| 入口 CSS raw / gzip | 362,621 / 50,546 B | 未单列 | **387,520 / 54,445 B**（`index-DRQme9xN.css`） | +6.87% raw / +7.71% gzip，为 R4 令牌层与精修样式增量 |

口径：gzip 为 Python `gzip.compress(level=6, mtime=0)` 按闭包成员分别压缩后求和（与 Vite 报告一致）。证据：`analysis/r4-artifacts/c-verify/bundle-metrics.json`、`analysis/r4-artifacts/c-repackage/dist-metrics.json` 与本次 Release 构建日志 `analysis/r4-artifacts/c-repackage/build.log`。本次重新构建的主入口 `dist/assets/index-BNlha_RQ.js` SHA-256 为 `3be61dfe6641865b0bdafb5aa4e686e48881328dc9d1e251fd24951c9f28c87e`，与 C2 验证产物逐字节一致。首屏静态闭包仅 `index-BNlha_RQ.js` + `rolldown-runtime-COiEfhsA.js`；空闲预取只在 DOMContentLoaded 后请求 SourceEditor chunk，不提前挂载编辑器 DOM。

### 2.2 渲染、输入与模式切换（C2 最终独占验证实测）

| 路径 | 指标 | 最终结果 | 结论 |
| --- | --- | --- | --- |
| 生产 dist，输入路径 | input-to-next-frame p50 / p95 / max | **8.5 / 15.5 / 16.2 ms** | >50 ms 长任务 **0**；p95 低于一帧 16.7 ms |
| 生产 dist，Ctrl+E | 首次切入源码（观测到懒加载 fallback）/ 三轮热切回富文本 | **340 ms**；**22.6 / 17.5 / 18.0 ms** | lazy SourceEditor 正常解析无挂起；三轮均含 ASCII + 中文 + IME 组合输入与保存，标记全部保留 |
| Chromium dev，源码压力冒烟 | ASCII 320,000 字符 p95/max；中文 70,000 字符 p95/max | **29.94 / 38.6 ms**；**21.46 / 29.8 ms** | 输入期间 stats/outline/snapshot/flush 均为 0，长任务 0；均优于历史 headless 参考 34.58 / 24.00 ms |
| 组件更新 | 侧栏 `MemoSidebar`、大纲 memo、稳定回调/延迟统计 | C2 全量功能与性能回归通过 | 降低无关状态重渲染；未引入新的同步整篇序列化到输入路径 |

证据：`analysis/r4-artifacts/c-verify/r4-perf-report.json`（16/16 UI checks，`ok=true`，分包与空闲预热均 true，errors `[]`）、`source-typing-ascii.json`、`source-typing-cjk.json` 与 `analysis/r4-artifacts/c-verify/summary.md` §3。以上为最终代码树实跑结果；本机为单机 Windows x64 / GNU Rust 环境，不能外推到所有机器。

### 2.3 Rust Release profile 与产物体积

- `src-tauri/Cargo.toml` 的 `[profile.release]` 已恢复并逐项核实为原体积优化配置：`codegen-units = 1`、`lto = true`（fat LTO）、`opt-level = "s"`、`strip = true`。
- 最终执行 `npx tauri build --bundles nsis` 成功（GNU stable `x86_64-pc-windows-gnu` 1.99.1，本机无 MSVC，不设 vcvars64）：全任务墙钟约 **95 秒**，其中 Cargo `Finished release profile [optimized] target(s)` 记录 **1 分 28 秒**，随后 NSIS `makensis` 打包完成。
- 最终 `inkstone.exe`：**7,870,976 B**（约 7.51 MiB），相比原 v0.2.0 本机参考 `7,844,352 B` 仅 **+26,624 B（+0.34%）**，完全回到原 7.84 MB 量级；相比中途误改 `opt-level=3` / `lto="thin"` 时的 `9,994,240 B` 减少 **2,123,264 B（−21.25%）**。
- 最终 NSIS 安装包：**4,717,475 B / 4.50 MiB**，相比原参考 `4,694,150 B` 仅 **+23,325 B（+0.50%）**，相比上次偏大的 `5,123,076 B` 减少 **405,601 B（−7.92%）**。
- 构建日志仍有一条 GNU ld `.rsrc merge failure: multiple non-default manifests` 的 linker warning（源于测试 manifest 资源与 GNU 默认资源链接叠加），退出码为 0，不影响 Release exe、NSIS 安装包生成及原生/安装版实跑与全部单测。

## 3. 本机发版与真实验证结果（最终 C3 收口）

### 3.1 版本、构建与归档

- `package.json`、`package-lock.json`（顶层及 `packages[""]`）、`src-tauri/tauri.conf.json`、`src-tauri/Cargo.toml`、`src-tauri/Cargo.lock` 全部为 **0.3.0**。
- `npx tauri build --bundles nsis`（内含 `tsc && vite build`、Rust Release、makensis）以后台任务执行完成，exit code **0**，日志 `analysis/r4-artifacts/c-repackage/build.log`。最终产物 mtime 均为 **2026-12-22 23:50（+08:00）**，非旧包改名。安装包已按字节覆盖归档到 `release-v0.3.0/Inkstone_0.3.0_x64-setup.exe`，SHA-256 与 target 打包产物相同。
- 最终不可变构建与安装产物 SHA-256：

| 对象 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 归档 NSIS 安装包（与构建 bundle 相同） | 4,717,475 | `9cbfe19c9e0c73e0404cf2abdbe35ac17e3c7ddcfa70834fa706604f2596f894` |
| 构建树 `src-tauri/target/release/inkstone.exe` | 7,870,976 | `ab25e2bbef269e79452466ad3ffefbf91f83fc3316a73e791b3f51ed1ab4144f` |
| 静默安装后的 `%LOCALAPPDATA%\Programs\Inkstone\inkstone.exe` | 7,870,976 | `1238e9219a49d244267aba7df09dec6e76d2c9c83805f4684b886454e3459b20` |

### 3.2 构建产物与安装版哈希差异的字节级确证

1. 两份 exe **长度完全相同**（7,870,976 B），Python 逐字节比较只有 **3 个字节**不同，偏移 `0x6EC7E4..0x6EC7E6`（十进制 `7,260,132–7,260,134`）。
2. 这 3 字节正位于 Tauri 的 bundle-type 标记：构建树字节 `55 4e 4b`（ASCII `UNK`，上下文 `__TAURI_BUNDLE_TYPE_VAR_UNK`），安装版字节 `4e 53 53`（ASCII `NSS`，上下文 `__TAURI_BUNDLE_TYPE_VAR_NSS`）。
3. 除上述 3 字节外，其余 **7,870,973 字节（99.99996%）100% 逐字节一致**——包括 PE 代码、资源、前端资产与版本字符串。机器可读证据：`analysis/r4-artifacts/c-repackage/byte-diff.json`（`diffCount=3`、`onlyBundleMarkerDiffers=true`）。
4. 安装版 PE 元数据 ProductVersion=`0.3.0`、FileVersion=`0.3.0`，mtime 本次 `2026-12-22T23:50:00+08:00`；安装版实跑出的夜间根令牌、代码块对比度、开关 ON 色均为本次新代码行为。因此 `verification.json` 同时如实记录构建哈希、安装版哈希与安装包哈希，不伪称三者相等。

### 3.3 静默覆盖安装

- 安装前确认无运行中的 `inkstone.exe`；从归档的 `release-v0.3.0/Inkstone_0.3.0_x64-setup.exe` 以 NSIS `/S` 静默安装。
- 实测备注：NSIS `/S` 外层 stub 会自重启派生子进程后先行退出，PowerShell `Start-Process -PassThru` 在该句柄上读取 `ExitCode` 抛“进程已退出”（首次调用实际已完成覆盖）。随后改用 Python `subprocess.Popen([setup, "/S"]).wait(timeout=120)` 直接持有进程句柄再执行一次幂等 `/S`：**ExitCode = 0**，安装后无残留 setup 进程与 `inkstone.exe`（`analysis/r4-artifacts/c-repackage/install-result.json`）。
- 实测卸载注册表 `HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inkstone`：`DisplayName=Inkstone`、`DisplayVersion=0.3.0`、`Publisher=Inkstone`、InstallLocation=`"C:\Users\25088\AppData\Local\Programs\Inkstone"`；安装版 `FileVersion=0.3.0`、`ProductVersion=0.3.0`（`analysis/r4-artifacts/c-repackage/installed-info.json`）。

### 3.4 已安装 v0.3.0 真实桌面 CDP 终验

使用 `analysis/r4-artifacts/c-repackage/c_repackage_verify.py`（在 W7 脚本基础上扩充：隔离 `WEBVIEW2_USER_DATA_FOLDER`、只创建 `%TEMP%` 下自建的临时工作区文稿、不写用户真实文稿；结束后逐字节恢复原 `grants.json`，只清理由本次验证新增的恢复仓文件，按名单文件 `unlink` / 空目录 `rmdir` 清理临时文稿，绝不递归删除）。同时设置 `INKSTONE_CDP_PORT=9224` 与 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9224`，启动真实安装版进程并通过 Playwright `connect_over_cdp("http://127.0.0.1:9224")` 连接其 WebView2。

| 对象 | 检查结果 | 退出与清理 |
| --- | --- | --- |
| 已安装 v0.3.0 exe（`C:\Users\25088\AppData\Local\Programs\Inkstone\inkstone.exe`） | **19 / 19 PASS**；0 pageerror、0 console error | `CloseMainWindow()` 返回 **True**，进程退出码 **0**，`residual_inkstone_pids=[]`，`tasklist` 无 `inkstone.exe`，`grants_restored_exact=true` |

安装版实跑值与断言（`analysis/r4-artifacts/c-repackage/verify-installed.json`、`verify-installed.log`）：

- **日间根令牌**：`document.documentElement` 与 `.app` 的 `--bg-paper=#fbf8f1`、`--bg-shell=#f1eee8` 及全部 19 个色令牌完全一致（`mismatches={}`）；`.editor-paper` 实际背景 `rgb(251, 248, 241)`。
- **夜间根令牌（本次重点回归）**：通过真实点击顶栏 `button[title^="切换主题"]` 切至夜间，`getComputedStyle(document.documentElement).getPropertyValue("--bg-paper")` 解析为 **`#1e1e1b`（`rgb(30,30,27)`，绝非米白 `#fbf8f1`）**；`--bg-shell=#171715`、`--bg-popover=#282825f7` 在根节点与 `.app` 上完全相同；19 个语义色令牌 `mismatches={}`；`documentElement` 与 `body` 的计算背景色均为深色 `rgb(18, 18, 16)`，`.app` 为 `rgb(23, 23, 21)`。再切回日间根令牌同样恢复 `#fbf8f1`。
- **命令中心**：Ctrl+K 打开；日间 `rgba(253, 251, 246, 0.976)`（alpha 0.976 ≥ 0.95）、夜间 `rgba(39, 39, 36, 0.976)`，`background-image=none`、无 ⌘；ArrowDown 把活动项从 `command-option-find-replace` 移至 `command-option-save-as`；Esc 关闭弹层并将焦点归还 `ProseMirror` 编辑器。
- **设置开关 ON 态**：点击 `button[title="偏好设置"]` 打开弹层，将 3 枚 `input[role="switch"]` 全部置为 ON（`checkedStates=[True, True, True]`），轨道计算背景为 `rgb(44, 91, 132)` / `rgb(45, 92, 132)`，边框、文字、滑钮、`accent-color` 均无任何绿色分量告警；断言后把开关恢复至原始勾选状态再按 Esc 关闭。
- **安装版代码块 token 对比度**：在自建临时文档 `代码样张.md` 中渲染 Python 代码块（含 `def`/`class`/`return`/`if`、类型标注、字符串、数字、布尔、函数调用、中文注释），滚动挂载 `.milkdown-code-block .cm-content span` 后逐 span 合成实际背景并计算 WCAG 对比度：
  - paper（块背景 `rgb(243, 238, 226)`）：**123 个非空语法 span、7 种颜色，最小对比度 5.155:1、最大 12.907:1，低于 4.5:1 的 token 为 0**。关键字靛蓝、函数蓝绿、字符串墨绿、数字赭棕、注释暖灰，无发白 token。
  - night（块背景 `rgb(22, 22, 20)`）：**123 个非空语法 span、7 种颜色，最小对比度 5.679:1、最大 14.58:1，低于 4.5:1 的 token 为 0**。

### 3.5 截图证据与人工目视

以下截图均取自本次真实安装版进程，已全部用 `read_image` 逐张目视确认（位于 `analysis/r4-artifacts/c-repackage/`）：

- `installed-night-final.png`（另有原生窗口抓取 `installed-night-final-native.png`）：夜间标题栏、侧栏、标签、正文纸面、大纲、状态栏全为墨黑/暖墨，无米白串色、无绿色偏色，文字清晰、排版无遮挡。
- `installed-paper-final.png`（及 `installed-paper-final-native.png`）：日间外壳 `#f1eee8`、纸面 `#fbf8f1`、青花强调，层次干净。
- `installed-settings-on-final.png`：三枚开关全部 ON，青花蓝轨道 + 白色圆钮，无荧光绿、无灰补丁卡；主题卡、滑块、排版干净。
- `installed-command-final.png`：命令面板实感暖白浮层，键帽全为 Ctrl/Enter/Esc 等 Windows 键帽、无 ⌘，ArrowDown 后「另存为」高亮清晰。
- `installed-code-paper-closeup.png` / `installed-code-night-closeup.png`（另附整页 `installed-code-paper-page.png` / `installed-code-night-page.png`）：日间浅米 inset 代码块内所有 token 深色清晰不发白；夜间暖墨底 token 分明。

`docs/screenshot.png`、`docs/theme-cobalt-day.png`、`docs/theme-jade-night.png` 沿用此前已更新的 R4 实机配图，本次未重复改写。正常启动（不设上述 CDP 环境变量）不会开放调试端口。

## 4. 最终质量门禁（C2 独占全量验证 + C3 发版复核）

C2 在最终发版同一份源代码树上逐条串行实跑，**全部 `exitCode=0`**（机器可读汇总：`analysis/r4-artifacts/c-verify/summary.json`、`summary.md`）：

- **构建与 Rust 裸测试**：`npm run build`（`tsc && vite build`）exit 0；不加任何 `--config` / `--runner` / `--lib` 的裸命令 `~/.cargo/bin/cargo test --manifest-path src-tauri/Cargo.toml` **exit 0、23/23 单测 passed**。项目级干净修复包含两部分：`src-tauri/Cargo.toml` 的 `[lib] crate-type = ["staticlib", "rlib"]`（移除 debug cdylib，根除 MinGW 导出序号超 65535 问题）与 `src-tauri/build.rs` 在 GNU Windows 目标下用 `windres` 把 `test-manifest.rc`（Common-Controls v6 `app.manifest`）编译为 `test-manifest.o` 链接进测试目标（并用 `new_without_app_manifest()` 避免应用 manifest 重复嵌入）。仓库内无机器特定 `.cargo/config.toml` 或 runner 配置。
- **R4 视觉门禁** `scripts/r4-visual-check.py`：**11/11 通过、26 张截图**，pageerror 0 / console error 0；含新增的代码 token 对比度自动断言（dist 实测 paper 最小 **5.169:1** / night **5.679:1**）与 `html` 根节点 / `.app` 19 令牌一致性断言（`mismatches=[]`）。
- **本轮重点补跑三脚本全部 exit 0**：`scripts/ios-ui-check.mjs` **82/82 passed**；`scripts/ios-motion-e2e.py` **12/12 passed**（`pageErrors=[]`）；`scripts/ui-v2-check.py` **13/13**（`errors=[]`、`console=[]`；粗指针 `.command-trigger` 44px 触控目标断言通过）。
- **其余行为与回归**：`commercial-ux-e2e.py` 5/5、`comprehensive-review-e2e.py` 27/27、`remaining-features-e2e.py` 9/9、`replace-all-regression.py` 3/3、`markdown-syntax-e2e.py` 93/93（pageErrors/consoleErrors 空）、`recent-paths-regression.mjs` 10/10、`studio-r3-screens.py` 10 图 `theme_parity=true`、源码输入 ASCII/CJK 冒烟 `ok=true`、`r4_perf_check.py` 16/16。
- **测试适配披露（未放宽行为）**：C2 仅对两处测试绑定做适配——(1) `ios-ui-check.mjs` 原 SSR 断言直接找 `source-editor-shell`，与 R4 `React.lazy(SourceEditor)` 的 SSR fallback 不符，改为断言 App SSR 输出真实 `source-editor-loading` fallback 与源码草稿/`aria-pressed`，并显式导入渲染真实 `SourceEditor` 断言其 `source-editor-shell`，浏览器真挂载仍由 motion/visual/perf 实测；(2) `ui-v2-check.py` 在 mock 前声明 `window.__PERF_FS = {}` 既有测试哨兵，避免普通 Chromium 被当作桌面态去 invoke `list_recovery_snapshots` 产生 console error。视觉与行为断言阈值均未降低。

## 5. 残余风险与限制

- **未签名**：安装包与 exe 未做 Authenticode 签名，Windows SmartScreen 可能显示未知发布者提示；本次未做云端代码签名。
- **覆盖范围**：仅在本机 Windows x64（既有 WebView2 Runtime）实测覆盖升级安装与运行；未测全新无 WebView2 机器、其他 Windows 版本、ARM64、企业策略或多用户环境。
- **GNU 链接告警**：GNU ld 仍打印非致命 `.rsrc merge failure: multiple non-default manifests` warning（链接与测试退出码均为 0），后续若追求零告警可合并资源清单，不影响本版功能与体积指标。
- **未签名/哈希差异说明**：构建树与安装版 exe 的 SHA-256 因 Tauri/NSIS 写入 3 字节 `UNK`→`NSS` 标记而不同（已逐字节证明其余字节完全相同）；安装包本身因 NSIS 非确定性时间戳/压缩头，每次重新打包哈希会变化，故 `verification.json` 记录的是本次最终实测值。

## 6. 发版产物与复现入口

- 归档安装包：`release-v0.3.0/Inkstone_0.3.0_x64-setup.exe`
- 机器可读验证：`release-v0.3.0/verification.json`
- 包元数据：`release-v0.3.0/package-result.json`
- C3 最终构建/安装/字节对比/安装版 CDP 原始证据：`analysis/r4-artifacts/c-repackage/`
- C2 全量门禁与性能/对比度原始证据：`analysis/r4-artifacts/c-verify/`
- 复现命令：`npx tauri build --bundles nsis`（本机 GNU stable，后台运行并收集 job_output）→ 归档 setup 至 `release-v0.3.0/` → `subprocess.Popen([setup, "/S"]).wait()` 静默安装 → `python analysis/r4-artifacts/c-repackage/c_repackage_verify.py --exe "%LOCALAPPDATA%\Programs\Inkstone\inkstone.exe" --out analysis/r4-artifacts/c-repackage --port 9224`。
