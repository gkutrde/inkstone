# Inkstone v0.3.1 发布说明

> 发布日期：2026-12-23　｜　平台：Windows x64　｜　基线：v0.3.0 (`22cfd17`)

## 这一版是什么

v0.3.1 是针对文件授权、保存冲突检测、文本替换和导出正确性的补丁版本。界面设计、Markdown 文件格式、用户设置和草稿恢复格式保持兼容，可从 v0.3.0 直接升级。

## 修复内容

### 1. 文件授权与敏感 IPC

- Rust 后端现在只把系统原生选择器产生的外部 `PathAllowed` 事件视为用户选择。`read_text_file` 为渲染相对路径图片而临时扩大的父目录作用域带有内部标记，不会再被当成打开工作区或写文件的授权。
- `search_workspace` 现在要求扫描根目录已通过持久化的授权根校验，不能再绕过授权搜索任意本地目录。
- `export_diagnostics` 写入前会验证目标路径；只有用户在系统保存对话框中选择的目标（或已授权工作区内的路径）可以导出。
- “新建工作区”流程会先登记选择器返回的父目录，再创建子目录并打开，修复仅选定新父目录时的授权失败。

### 2. 保存版本使用 SHA-256

- `read_text_file` 返回磁盘字节的内容 SHA-256；`write_text_file` 要求修改时间、长度和内容摘要同时匹配，并在写入完成后返回新摘要。
- 即使外部工具用相同字节长度改写文件，或恢复旧的修改时间，也会返回 `SAVE_CONFLICT`，不会静默覆盖。
- 前端标签页在打开、保存、另存为和重新加载时维护摘要；纯内存测试替身也同步了该契约。

### 3. Unicode 查找与替换

- 源码模式、富文本模式、匹配计数和全部替换统一使用原始文本上的大小写不敏感字面量匹配，不再将 `toLocaleLowerCase()` 后的偏移映射回文档。
- 修复 `İ` 等字符小写后码元数量增加导致后续匹配错位的问题。复现样例中查找 `x` 替换为 `Y`，源码与富文本模式都只改目标 `x`，不再误改换行或越界。
- 查询内容中的正则元字符继续按字面量处理，例如 `$x$`、`a.b`。

### 4. HTML 导出嵌套结构

- Mermaid 检测与渲染改为遍历 marked lexer token 树，覆盖引用块、列表、表格单元格等嵌套位置，不再依赖行首围栏正则。
- 表格单元格中的行内 LaTeX（例如 `$x^2$`）现在与其他正文公式一样输出自包含 MathML；Mermaid 图表输出经清洗的 SVG。

### 5. 文件名与界面细节

- Markdown 扩展名判断与 Rust 工作区扫描器共用白名单：`md`、`markdown`、`mdown`、`mkd`、`txt`。版本号中的最后一段（如 `设计稿 v1.2`）不再被误认为扩展名，新文件实际保存为 `.md` 并显示在文件树中。
- 当前激活标签若来自工作区外的单文件，新建文稿/文件夹仍以已授权工作区根目录为目标，不引导到外部目录。
- 侧栏底部“备份已开启 / 备份已关闭”跟随真实设置显示。
- README 顶部版本说明与 `package.json`、`Cargo.toml`、`tauri.conf.json` 对齐到 0.3.1。

## 验证

| 检查 | 结果 |
| --- | --- |
| `cargo test --manifest-path src-tauri/Cargo.toml --lib` | 25 / 25 通过，包括事件来源隔离与同长度/恢复 mtime 的冲突保护测试 |
| `npx tsc --noEmit` | 通过 |
| `npm run build` | 通过（Vite 保留既有的 docx 动态导入提示，退出码 0） |
| `npm run test:review-fixes` | 通过，新增 Unicode 偏移、元字符转义、Markdown 后缀回归 |
| `scripts/comprehensive-review-e2e.py` | 27 / 27 通过 |
| `scripts/replace-all-regression.py` | 3 / 3 通过 |
| `scripts/editor-regressions-e2e.py`、`scripts/data-safety-e2e.py` | 退出码 0，无未捕获页面错误 |
| Playwright 实际前端针对性验证 | 源码与富文本替换正确；连续两次保存成功；表格 MathML、引用块/列表 Mermaid SVG 正确；带版本号的新文稿进入文件树；关闭备份时侧栏状态正确 |

## 发行文件

- `Inkstone-Setup-0.3.1-windows-x64.exe`：Windows x64 当前用户 NSIS 安装包，推荐升级方式。
- `Inkstone-0.3.1-windows-x64.zip`：Windows x64 便携版，内附 `BUILD-INFO.json` 与逐文件校验和。
- `Inkstone-0.3.1-source.zip`：仅包含对应 `v0.3.1` 标签的 Git 跟踪源码。
- `SHA256SUMS.txt`：上述三份发行文件的 SHA-256。

## 兼容性与边界

- 建议从 v0.3.0 直接升级，文稿、设置、恢复仓和备份目录保持不变。
- 本轮完成前端生产构建与 Rust release/NSIS 打包；未执行 Authenticode 签名，SmartScreen 可能提示未知发布者。
- 真实 Windows 原生选择器授权与安装升级的人工 smoke 不在本轮自动化覆盖范围内；相关授权事件来源由单元测试与编译检查覆盖。
