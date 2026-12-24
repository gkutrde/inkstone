# Inkstone v0.4.0 发布说明

> 发布日期：2026-12-24　｜　平台：Windows x64　｜　基线：v0.3.1 (`0c0da7e`)

## 这一版是什么

v0.4.0 是新增「阅读模式」的小版本更新（minor）。阅读模式面向复习 Markdown 学习资料的场景：像浏览网页一样移动鼠标、划选文字、复制和查找，但无法误改文档。Markdown 文件格式、界面设置和草稿恢复格式与 v0.3.1 保持兼容，可直接覆盖升级。

普通用户下载并运行本页的 Windows 安装包或便携版即可使用新功能，**电脑上不需要安装 Rust 或任何编译工具链**；Rust 只在从源码自行编译开发时需要。

## 新增与改进

### 1. 阅读模式入口与快捷键

- 顶部模式条由两段扩展为三段：`编辑` | `源码` | `阅读`（「阅读」位于第三段），滑块平滑移动到对应档位。
- `Ctrl+Alt+R`：进入或退出阅读模式（从阅读回到编辑）。
- `Esc`：从阅读模式返回「编辑」；如果查找栏处于打开状态，第一次 `Esc` 只关闭查找栏，不会误退阅读模式。
- `Ctrl+E` / `Ctrl+/`：保持原有「编辑 ↔ 源码」切换习惯；在阅读模式按 `Ctrl+E` 回到「编辑」。
- 命令中心新增「进入阅读模式 / 退出阅读模式」，`F1` 快捷键帮助加入 `Ctrl Alt R` 说明。
- 阅读模式按标签页独立记录：一个标签在阅读、另一个标签编辑互不影响。

### 2. 像网页一样选择复制，但不能修改

- 鼠标移到正文文字上显示网页标准的 I 形文本指针，移到链接上显示小手；支持按住左键拖选、全选（`Ctrl+A`）与复制（`Ctrl+C`），选区高亮清晰可见。
- 不显示闪烁输入光标；选中文字时不再弹出加粗、斜体等悬浮格式工具栏。
- 隐藏块编辑手柄、表格行列增删/对齐手柄与工具条、链接预览中的编辑和删除按钮、查找栏中的替换行；顶部撤销与重做按钮在阅读模式下禁用。
- 拦截键盘输入、粘贴（含剪贴板文本与拖拽文件/图片）、代码块内编辑、`Ctrl+Z` / `Ctrl+Y` 历史键、替换调用和表格结构修改。

### 3. 保留复习所需工具与无损切换

- 保留侧栏文件切换、大纲点击平滑定位、`Ctrl+F` 查找（显示匹配计数、支持上一处/下一处）与代码块 `Copy` 按钮。
- 阅读模式直接复用所见即所得的富文本渲染：标题、公式、Mermaid、图片、表格、代码高亮和引用链接排版与编辑态一致，不会另起一套预览管线造成格式偏差。
- 在「编辑 ↔ 阅读」之间切换时复用同一个已挂载的 RichEditor 实例，不重新解析 Markdown、不丢失滚动位置。
- 进入阅读前若有尚未落盘的修改，切到阅读后内容完整保留，并可直接按 `Ctrl+S` 保存；`Ctrl+P` 在阅读模式下直接打开打印，不会强制切回编辑。
- 含 YAML frontmatter 的文稿保留原样元数据提示，按钮在阅读态显示「在源码中查看」，可直接查看源码或切回阅读。

### 4. 外链安全与恢复仓兼容

- 修复只读态下 ProseMirror 不再拦截原生链接导航、点击链接会把应用主窗口导航到外部网站的风险：现在 `http(s)` 链接只通过系统默认浏览器打开（`@tauri-apps/plugin-opener`），应用窗口保持在当前文稿；非 `http(s)` 链接不触发主窗口跳转。
- 未命名草稿写入桌面恢复仓时，`mode` 归一化为 `rich` / `source`：恢复出的未保存草稿以可编辑状态打开，避免 Rust 恢复仓拒绝未知模式字符串，也保证旧版本客户端读取恢复快照时不跳过草稿。
- 未新增或修改 Rust IPC 接口字段，`src-tauri/src/` 零改动；测试替身 `scripts/perf/tauri_mock.js` 按真实 `openUrl` 契约补充 `plugin:opener|open_url` 处理并记录 `__PERF_OPENED_URLS` 供测试断言。

## 验证

以下检查均在本轮 `0.4.0` 代码上实际运行通过：

| 检查 | 结果 |
| --- | --- |
| `cargo test --manifest-path src-tauri/Cargo.toml --lib` | 25 / 25 通过（仅出现既有的 GNU 链接资源 manifest 基线警告） |
| `npx tsc --noEmit` | 通过 |
| `npm run build` | 通过（保留既有的 docx 动态导入提示，退出码 0） |
| `npm run test:review-fixes` | 通过 |
| `npm run test:ui`（`scripts/ios-ui-check.mjs`） | 83 / 83 通过（含新增 `Eye` 图标检查） |
| `python scripts/reading-mode-e2e.py`（`npm run test:reading`） | 30 / 30 通过 |
| `python scripts/comprehensive-review-e2e.py` | 27 / 27 通过 |
| `python scripts/replace-all-regression.py` | 3 / 3 通过（退出码 0） |
| `python scripts/ios-motion-e2e.py` | 12 / 12 通过 |
| `scripts/editor-regressions-e2e.py`、`scripts/data-safety-e2e.py`、`scripts/remaining-features-e2e.py` | 全部退出码 0，无未捕获页面错误 |
| `git diff --check` | 通过 |

发行包在合并后的干净 `main` 提交上构建，构建产物的版本号、SHA-256 与验证记录随 `BUILD-INFO.json` 和发行校验文件一并提供。

## 发行文件

- `Inkstone-Setup-0.4.0-windows-x64.exe`：Windows x64 当前用户 NSIS 安装包，推荐升级方式。
- `Inkstone-0.4.0-windows-x64.zip`：Windows x64 便携版，内附 `BUILD-INFO.json` 与逐文件校验和。
- `Inkstone-0.4.0-source.zip`：对应合并提交（`v0.4.0` 标签）的 Git 跟踪源码。
- `SHA256SUMS.txt`：上述三份发行文件的 SHA-256。

## 兼容性与边界

- 建议从 v0.3.x 直接升级；文稿、设置、恢复仓和备份目录格式保持兼容。
- 当前发行物未做 Authenticode 签名，Windows SmartScreen 可能提示未知发布者，这是已知现状。
- 自动化验证在 Vite + Chromium（`tauri_mock.js`）与原生 Rust release/NSIS 构建层面完成；真实安装升级的人工 smoke 与原生系统选择器人工操作不在本轮自动化覆盖范围内，以 `BUILD-INFO.json` 的验证记录为准。
