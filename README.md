# Inkstone

> **v0.5.0：新增 Android 安卓客户端，并融合专注模式长文档滚动修复。** 安卓版采用私有资料库与系统 SAF 文件导入导出，支持触控阅读模式与移动端安全区/返回键适配；Windows 端同时包含 v0.4.0 阅读模式与最新专注模式滚动修复。完整变更见 [更新日志](CHANGELOG.md) 与 [v0.5.0 发布说明](docs/RELEASE-0.5.0.md)。

一个用 Rust 与 Tauri 构建的本地优先 Markdown 写作工作台。界面与交互为原创实现，不复刻 Typora 的品牌、主题或专有资源。

> A local-first Markdown writing studio for Windows and Android, built with Tauri 2, React 19 and Rust (with native Acrylic glass on Windows).

| 青花 · 日间（默认） | 墨玉 · 夜间 |
| --- | --- |
| ![青花日间：瓷白浮页、钴蓝强调与宋体编辑器](docs/theme-cobalt-day.png) | ![墨玉夜间：墨绿稿纸、玉色强调与暖金作者印](docs/theme-jade-night.png) |

两张截图均由真实生产前端在 1440 × 900 下渲染。主标为青花瓷盘，并已统一到应用内顶栏、favicon、主程序、NSIS 安装器与卸载器。

[下载 Windows 安装包 / 安卓 APK](https://github.com/gkutrde/inkstone/releases/latest) · [设计文档](DESIGN.md) · [更新日志](CHANGELOG.md) · [MIT License](LICENSE.txt)

## 青花 / 墨玉 · 双境主题

- **青花是默认日间主题**：瓷白浮页放在浅蓝釉色桌面上，钴蓝只强调导航、当前稿与重点句；正文回到宋体、标题用华文中宋，界面保留清晰的无衬线控件。
- **墨玉是夜间主题**：一次点击顶栏月亮即进入墨绿近黑的夜读稿纸，翡翠玉色接管强调，少量暖金留给作者小印与提示。再点太阳回到青花。
- **同一套应用，只换材质与光**：欢迎页、侧栏、标签、工具栏、编辑器、大纲、设置面板、命令浮层、源码模式与 HTML 导出都跟随主题；布局、文稿、光标与操作不变。
- **可记忆、可迁移**：所选主题写入既有本机设置，重启保持；旧的暖色设置自动迁到青花。顶栏与设置只提供青花 / 墨玉两套主题。
- **统一的青花主标**：母版为 [inkstone-icon-source.svg](src-tauri/icons/inkstone-icon-source.svg)，应用内与 favicon 使用同源 [brand-mark.svg](src/assets/brand-mark.svg)。Tauri 已生成 Windows PNG / ICO / MSIX、macOS、iOS、Android 图标；NSIS 的安装器、主程序、卸载器均指向同一枚青花图标。

实现规则与主题令牌见 [设计规范](DESIGN.md)，本轮变更与验证记录见 [更新日志](CHANGELOG.md)。

### 最新界面骨架：R3「一纸工坊」（源码已落地）

在青花 / 墨玉双境之上，源码已落地「一纸工坊」界面骨架（`src/studio.css` + `App.tsx` / `Sidebar.tsx` / `Outline.tsx`）：

- **框与纸两种平面**：连续窗框 + 唯一不透明稿纸；标签收进 44px 窗口顶行，激活标签与稿纸无缝相连。
- **工具退到纸四周**：模式切换、保存状态、撤销重做与专注收进纸面 38px 页眉行；侧栏底部常驻恢复仓保护入口；右栏改为「大纲 / 统计」双小页签。
- **中文书卷排版**：华文中宋标题、宋体正文、华文楷体引文配钴蓝/玉色竖线，代码块保留墨底。
- 当前已用 `build-app.cmd` 重新编译 release 主程序（`src-tauri/target/release/inkstone.exe`），**尚未覆盖本机 `%LOCALAPPDATA%\Programs\Inkstone` 安装版**。
- 新增真实前端与真实桌面验收脚本：`scripts/studio-r3-screens.py`（10 个生产状态渲染 + 日夜几何一致）与 `scripts/studio-r3-desktop-e2e.py`（真实 release exe + WebView2 断言 + 原生窗口抓图，8/8 通过）。

## 下载

- Windows 10/11 x64 安装包与便携 ZIP 见 [GitHub Releases](https://github.com/gkutrde/inkstone/releases/latest)。
- 安装版为每用户安装，默认目录 `%LOCALAPPDATA%\Programs\Inkstone`，无需管理员权限。
- 当前公开发布包未做代码签名，Windows SmartScreen 可能提示未知发布者。

## 已实现

- Milkdown / ProseMirror 所见即所得编辑
- CodeMirror 6 Markdown 源码模式，`Ctrl+E` 切换
- 本地文件树、全文搜索、右键新建/重命名/回收站删除
- 多标签文稿，未保存状态提示
- 大纲、字词统计、阅读时间
- 查找与全部替换
- 表格、任务列表、代码块、图片、LaTeX 公式
- Mermaid 图表：编辑区停顿后懒加载预览，语法错误就地提示且源码原样保留；HTML 导出为 SVG，DOCX 导出为 PNG
- LaTeX 公式导出：HTML 输出自包含 MathML，DOCX 经本地 `docx/math` 转为 Word 原生公式；无法解析的公式保留源码并提示
- 引用式链接/图片及定义保留，图片缩放通过独立 HTML 比例属性持久化
- YAML / TOML 前言富文本保护、文档目录相对图片、数字 alt 保留
- HTML 导出经 DOMPurify 清洗并带禁止脚本 CSP
- **青花（默认日间）/ 墨玉（夜间）双主题**：顶栏一键切换并持久化；瓷白浮页与墨绿夜读稿纸共用同一布局、组件与操作，旧暖色设置自动迁到青花
- 主题贯穿欢迎页、编辑器、大纲、设置、源码语法色、原生窗口玻璃染色与 HTML 导出；字号与版心宽度可调
- **青花瓷盘主标**：应用内顶栏、favicon、Tauri 全平台打包图标以及 NSIS 安装器 / 卸载器统一使用新标识
- 无边框一体化窗口、可拖动玻璃标题栏、原生 Acrylic/Mica 背景与 16px 原生圆角；透明模式可读性已单独调校
- DOCX、HTML、Markdown 副本导出；通过系统打印窗口另存 PDF
- DOCX 支持标题、列表、表格、代码、链接、原生公式及本地图片嵌入；SVG 与 WebP 在本地光栅化为 PNG 后嵌入
- 文件写入、目录扫描、图片落盘、搜索均由 Rust 后端执行
- 最近文稿与工作区记忆
- Ctrl+K 命令中心、最近命令与模糊搜索
- 可逆专注写作、快捷键帮助与全键盘导航
- 按需加载编辑器与导出模块，窄屏抽屉与完整弹层可访问性
- 已有文件停止输入后自动保存，保存队列避免乱序写入与误报
- 原子写入与磁盘版本冲突保护，外部修改不会被静默覆盖
- 未命名文稿由 Rust **恢复仓** 原子保存，SHA-256 校验、最多 50 份、启动时异步恢复；旧版 `localStorage` 草稿首次启动自动迁移
- 覆盖已有文稿前可生成轮转备份（默认开启，保留 10 份，每 2 分钟最多一份），保留份数可调
- 偏好设置可查看恢复仓/备份/日志占用并打开目录，或导出脱敏诊断日志
- 工作区搜索可取消，带 6 秒 / 128 MiB 扫描预算和结构化截断、跳过原因；命中行内大小写不敏感匹配单次扫描
- Windows 主窗启用生产/开发分离 CSP；资源协议默认不再开放全盘，文件与工作区通过持久化授权根 + 系统选择器 grant 访问
- 打印 / 另存 PDF 支持 A4、Letter、A5，10–28 mm 页边距、代码自动换行和分页规则

## 上游历史性能数据（v0.1.3 未重新测量）

- 输入路径不再对整篇文档做 Markdown 序列化：编辑器只上报变更，快照按文档大小在停顿后生成；保存、模式切换、标签切换、导出、关闭、页面隐藏与 IME 组合结束前强制 flush。顶层块增量缓存进一步减少重复序列化，1 MB 对照全量 434.10ms → 增量 0.80ms，parity=0。
- 真实 Tauri/WebView2（release）连续输入到下一帧 p95：31 KB 约 6 ms、251 KB 约 16 ms、1 MB 约 65 ms；连续输入期间无 >300 ms 长任务。
- 已知限制：缓存冷建与大文档模式切换仍需重建；主入口及富文本懒加载包仍需继续拆分共享依赖。完整数据、对照与复现命令见 [TYPING-PERF-REPORT.md](TYPING-PERF-REPORT.md)。
- 性能探针与回归：`scripts/perf/`（`bench.py`、`typing_e2e.py`、`typing_ime_e2e.py`、`source_typing_e2e.py`、`export_e2e.py`、`tauri_desktop_perf.py`、`tauri_soak.py`）。
- 硬化批次回归：`scripts/hardening-features-e2e.py`（Mermaid、HTML/DOCX 公式与图片、设置项）与 `scripts/hardening-desktop-smoke.py`（真实 release：CSP、grant、保存、恢复仓跨 WebView 配置恢复）。
- 全链路审查与复验见 [REVIEW-2026-10-26.md](REVIEW-2026-10-26.md)。

## 安装

- 安装包 `Inkstone-Setup-<版本>-windows-x64.exe`：每用户安装（默认 `%LOCALAPPDATA%\Programs\Inkstone`），无需管理员权限。
- 安装器创建开始菜单与桌面快捷方式，并注册 `Inkstone.md` ProgID 与 `.md` / `.markdown` 的 OpenWith 条目；**不修改**系统当前的默认打开方式，可在应用命令中心打开 Windows“默认应用”设置自行确认。
- 卸载移除程序、快捷方式与 Inkstone 自有注册项；默认保留用户文档、设置与草稿，卸载页可显式勾选删除应用数据。
- 便携 ZIP 仅作为辅助分发；安装版与便携版共用同一应用数据目录，切换不会丢失草稿与设置。
- 双击 Markdown 文件或“打开方式 → Inkstone”会把文件交给已运行的窗口；单实例转发，不会重复启动。

## 快捷键

| 快捷键 | 功能 |
| --- | --- |
| `Ctrl+N` | 新建文稿 |
| `Ctrl+O` | 打开文件 |
| `Ctrl+Shift+O` | 打开文件夹 |
| `Ctrl+S` | 保存 |
| `Ctrl+Shift+S` | 另存为 |
| `Ctrl+W` | 关闭当前标签 |
| `Ctrl+F` | 查找 |
| `Ctrl+P` | 打印 / 另存 PDF |
| `Ctrl+E` / `Ctrl+/` | 切换所见即所得 / 源码 |
| `Ctrl+K` | 打开命令中心 |
| `Ctrl+Shift+D` | 切换专注写作 |
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | 前后标签 |
| `F1` | 快捷键帮助 |
| `Shift+F10` | 文件树右键菜单 |
| `F3` / `Shift+F3` | 下一个 / 上一个匹配 |

## 开发

```powershell
npm install
npm run tauri dev
```

Windows release 构建可使用仓库中的 `build-app.cmd`（需要 Rust MSVC 工具链与 VS BuildTools）。

## 架构

- `src-tauri/src/lib.rs`：Rust 文件树、读写、可取消搜索、图片保存与导出命令
- `src-tauri/src/recovery.rs`：未命名草稿恢复仓（原子写、SHA-256、损坏隔离、清理）
- `src-tauri/src/backups.rs`：覆盖前版本备份与保留策略
- `src-tauri/src/grants.rs`：持久化 canonical 工作区/文件授权
- `src-tauri/src/diagnostics.rs`：512 KiB × 2 轮转日志、脱敏、导出
- `src/lib/mermaid.ts` / `src/lib/mermaidPreview.ts`：Mermaid 懒加载、DOMPurify 清洗与 ProseMirror 预览层
- `src-tauri/src/file_io.rs`：原子写入、版本冲突检查与防覆盖创建
- `src-tauri/src/path_utils.rs`：单个路径组件与 Windows 名称安全校验
- `BACKEND-REVIEW.md`：本轮后端修复范围、测试结果与剩余架构边界
- `src/App.tsx`：工作区、标签页、保存、查找、设置与快捷键
- `src/components/RichEditor.tsx`：Milkdown 所见即所得编辑器
- `src/components/SourceEditor.tsx`：CodeMirror Markdown 源码编辑器
- `src/components/Sidebar.tsx`：文件树与全文搜索
- `src/styles.css`：原创视觉系统、商业组件、抽屉与打印样式
- `src/daynight.css`：青花日间 / 墨玉夜间双主题令牌、纸面、阅读排版与源码阅读配色
- `src/assets/brand-mark.svg`：应用内青花主标（与 `src-tauri/icons/inkstone-icon-source.svg` 同源）
- `src/components/CommandCenter.tsx`：模糊搜索、最近命令与键盘执行
- `src/lib/useModalA11y.ts`：弹层焦点圈、Escape、焦点返回与快捷键隔离
- `src/lib/metrics.ts`：轻量大纲与统计
- `src/lib/editorMetrics.ts`：开发/测量态运行时探针（生产为空操作）
- `src/lib/editorScheduler.ts`：按文档大小的快照调度与 flush 边界
- `scripts/perf/`：性能基准、T0–T6 夹具、Tauri IPC 内存替身与打字/IME/导出回归
- `src/lib/export-html.ts`：按需 HTML 导出（Mermaid SVG、KaTeX MathML）
- `src/lib/mathSyntax.ts`：HTML/DOCX 共用的行内 LaTeX 切分
- `DESIGN.md`：商业级设计原则、参考模式与验证基线
- `src/lib/docx-export.ts`：Markdown 到 DOCX 的结构转换、图片尺寸处理与本地打包
- `scripts/export-e2e.py`、`scripts/validate-export.py`：真实导出与 Word 结构验收

## 边界

- 不包含 Typora 的授权、激活或专有代码。
- 未命名草稿、版本备份、授权与诊断日志保存在本机应用数据目录；清除应用数据会删除这些草稿与日志。恢复仓损坏快照会在启动时计数跳过。
- 资源协议与后端 grant 以工作区/文件为单位；单文件文档为显示相对图片会临时开放其所在目录的只读资源范围。该批次未将路径字符串全面替换为 opaque id。
- Markdown 编辑基于开放式 Web 技术，但文件系统、搜索、图片和构建外壳由 Rust 执行。
- PDF 由系统打印窗口生成，不内置 PDF 渲染引擎；打印/另存前可配置纸张、页边距、代码换行与分页。
- DOCX 可嵌入 PNG/JPEG/GIF/BMP，本地 SVG/WebP 会在本机光栅化为 PNG；远程图片仍以提示文字代替，不自动联网抓取。
- Mermaid 与公式渲染失败不会丢弃 Markdown 源码，导出会给出提示或告警。

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。

## License

MIT，详见 [LICENSE.txt](LICENSE.txt)。
