# Inkstone v0.5.0 发布说明

> 发布日期：2026-12-24　｜　平台：Windows x64 与 Android（minSdk 24 / targetSdk 37）　｜　基线：v0.4.0 + PR #6 专注模式滚动修复

## 这一版是什么

v0.5.0 是新增 **Android 安卓客户端** 的小版本更新（minor）。在保留 Windows 端全部能力的基础上，Inkstone 现在提供可直接安装到安卓手机/模拟器的正式签名 APK（Universal 包，同时包含 `arm64-v8a` 与 `x86_64`），面向「在手机上像看网页一样阅读 Markdown 学习资料、做摘录与轻量编辑」的场景。同时合并了最新主分支上的专注模式长文档滚动修复（PR #6）。

Markdown 文件格式、界面设置和恢复仓草稿格式与 v0.4.0 保持兼容。普通用户在 Windows 上运行安装包或便携版、在安卓手机上安装 `Inkstone-0.5.0-android-universal.apk` 即可使用，**不需要在电脑或手机上安装 Rust 或任何编译工具链**。

## 1. Android 私有资料库（开箱即用，无需存储权限）

- 安卓首次启动自动进入应用私有资料库：位于 `/data/data/com.inkstone.editor/workspace`（由 Rust `app_local_data_dir()/workspace` 计算），并在欢迎页显示真实路径与「导入 Markdown 学习资料」「新建笔记」入口。
- 私有资料库授权完全由 Rust 后端原生计算并登记为受信工作区，**不接受前端传入任意路径充当授权**，也不申请 Android 外部存储敏感权限。桌面已有的文件树、多标签页、自动保存、恢复仓草稿、搜索与外链防护逻辑全部直接复用。
- 安卓端不再连接桌面单实例插件和 `trash` 回收站 crate；删除文稿时移入应用自身缓存目录下的 `trash` 子目录（提示文案如实显示「移入应用回收目录」），不再执行物理直接删除。

## 2. 系统 SAF 导入与导出（自研本地插件 `inkstone-saf`）

- 新增本地 Tauri 插件 `src-tauri/plugins/inkstone-saf`（Rust 桥接 + Kotlin `SafPlugin`）与三个 IPC 命令：`android_library_workspace`、`android_import_markdown`、`android_export_document`。非 Android 平台调用会明确返回不支持错误。
- **导入（系统文件选择器）**：使用 `ACTION_OPEN_DOCUMENT` + `Intent.CATEGORY_OPENABLE` 调起系统 `DocumentsUI`，Kotlin 通过 `ContentResolver.openInputStream` 将用户选中的文件流复制到插件私有缓存暂存目录，并只把受信任的临时路径交给 Rust。Rust 侧完成 canonical 前缀包含校验、`validated_child_path` 单组件文件名校验、扩展名白名单（`md`、`markdown`、`mdown`、`mkd`、`txt`）、严格 UTF-8 解码（剥离 BOM，非 UTF-8 报错）和单文件 16 MiB 上限检查；使用 `write_new_file` 在私有资料库中**不覆盖创建**，同名文件自动生成 `名称 (2).md`，写入成功后清理暂存文件并直接打开文稿。取消选择返回空结果而不报错。
- **导出（系统保存位置选择器）**：导出菜单提供「Word 文档 (.docx)」「网页 (.html)」「Markdown 副本」三项，使用 `ACTION_CREATE_DOCUMENT` + `Intent.CATEGORY_OPENABLE` 调起系统保存对话框，通过 `ContentResolver.openOutputStream(uri, "wt")` 写入并清理应用缓存暂存文件。导出内容有 MIME 白名单与解码后 32 MiB 上限；权限 ACL 使用自定义最小权限，不申请多余存储权限。
- **权限与退出权限修正**：应用 capability 加入 `inkstone-saf:default` 与 `core:app:allow-exit`，保证安卓返回键退出 Activity 不被 Tauri ACL 拒绝。`tauri_mock.js` 同步补齐三个 Android 命令替身供浏览器回归使用。

## 3. 移动端界面、阅读模式与触控适配

- 新增 `src/lib/platform.ts` 识别 Android 运行时（`data-platform="android"`），桌面端行为保持不变。安卓端不启用 Acrylic 窗口玻璃和 Win32 窗控拖动，使用不透明纸面背景。
- **欢迎与侧栏**：欢迎页主按钮为「导入 Markdown 学习资料」；侧栏底部切换工作区入口在安卓显示为「导入 Markdown」（`Sidebar` 可选属性 `openFolderLabel`）；点按「打开文件夹/切换工作区」在安卓上映射为从 SAF 导入 `.md` 到私有资料库。
- **阅读模式完整保留**：v0.4.0 的阅读模式（I 形指针、可框选复制、不弹格式工具栏、禁键盘/粘贴/撤销、保留大纲与查找）在触控设备上同样生效，切到阅读时自动收起软键盘，状态栏显示「阅读模式（只读）」。
- **导出与打印**：安卓隐藏桌面专属「打印 / 另存 PDF」菜单项与设置里的 PDF 页面设置，导出调用原生 SAF 保存接口而非浏览器下载；导出记录与成功/失败提示读取真实状态。
- **抽屉、安全区与系统返回键**：
  - 侧栏抽屉打开时点按遮罩区域可收起；在窄屏抽屉中点击文件树行（含已打开标签对应的行）会自动收起抽屉。
  - 安全区使用 `padding-top: max(env(safe-area-inset-top, 0px), 34px)`、底部 `max(env(safe-area-inset-bottom, 0px), 24px)` 固定兜底：规避部分 Android WebView 把 `env()` 报为 0 导致状态栏/手势条与按钮重叠的问题（实测修复前重叠、修复后无遮挡）。
  - 系统返回键按优先级处理：先关弹层/菜单 → 再收起侧栏抽屉 → 无浮层时先 flush 自动保存与恢复仓草稿，再调用 Tauri `exit(0)` 退出到桌面。

## 4. Windows 桌面端同步内容

- 包含 v0.4.0 全部桌面功能（阅读模式、只读防误改、外链系统浏览器打开等），桌面查找替换、导出、授权边界、原子写哈希冲突保护均保持原行为。
- 合入最新 `origin/main`（PR #6）的专注模式长文档滚动修复（`src/styles/shell.css` 与新增 `scripts/focus-mode-scroll-e2e.py`）。
- Windows 版本号统一升级为 `0.5.0`（`package.json`、`package-lock.json`、`src-tauri/Cargo.toml`、`Cargo.lock`、`src-tauri/tauri.conf.json`），PE `FileVersion` / `ProductVersion` 同步为 `0.5.0`。

## 5. 签名与安装说明

- **Windows**：NSIS 安装包、便携 ZIP 与源码 ZIP 由 `scripts/package-release.py` 生成，未做 Authenticode 代码签名（Windows SmartScreen 可能显示未知发布者）。
- **Android**：`Inkstone-0.5.0-android-universal.apk` 经 `zipalign` 对齐并使用本地生成的发布密钥库（JKS，别名 `inkstone`，RSA 2048）通过 `apksigner` 签名，**APK Signature Scheme v2 与 v3 均验证通过**，非 debuggable。该证书为自签名发布证书，未上架 Google Play。
  - 证书 SHA-256 指纹：`243b2fade0ab245280ad83d1681c3f79544fcad9d6ceec70544b9101810762b0`。
  - 安卓后续版本若要「覆盖安装升级」并保留私有资料库中的笔记，必须使用同一证书签名；卸载应用会清空私有资料库文件。
  - 支持系统 Android 7.0（API 24）及以上；若极老设备默认 WebView 版本过低（例如 Chromium 83）导致白屏，请先在应用商店更新「Android System WebView」（已在 WebView 113 实测正常）。

## 6. 实际执行的验证与结果

| 检查 | 实测结果 |
| --- | --- |
| `cargo test --manifest-path src-tauri/Cargo.toml --lib` | **33 / 33 通过**（原 25 + 新增 8 项 Android 库 base64/UTF-8/白名单/冲突命名/路径包含测试） |
| `npx tsc --noEmit` 与 `npm run build` | 通过（仅既有 `docx` `INEFFECTIVE_DYNAMIC_IMPORT` 提示） |
| `npm run test:review-fixes` 与 `npm run test:ui` | 通过；`test:ui` **83 / 83** |
| `npm run test:android-ui`（`scripts/android-mobile-e2e.py`） | **65 / 65 通过**（412×915 与 360×780 模拟、coarse pointer 触控命中、SAF 导入/导出参数断言、无打印项、无 pageerror） |
| Windows 浏览器回归 | `reading-mode-e2e.py` **30 / 30**；综合审查、替换回归、编辑回归、数据安全回归全部 exit 0 |
| Android 14（API 34，WebView 113）模拟器 + 正式签名 release APK | 安装与同密钥 `install -r` 覆盖升级（私有库文件保留）通过；真实系统 `DocumentsUI` SAF 导入正文完整、同名生成 `(2)` 防覆盖；阅读态注入按键文本零改动；系统 `CREATE_DOCUMENT` 保存到 Download 后 `adb pull` 拉回校验 192 字节含中英文标记完全无损；遮罩点按收起抽屉、点已打开树行收抽屉、返回键退出回系统桌面均通过；安全区修复后无重叠 |
| `scripts/focus-mode-scroll-e2e.py`（合并 `origin/main` 后在分支合并提交上执行） | **56 / 56 通过**（含阅读键 Home 滚到顶、退出专注恢复界面、滚轮交互与无 pageerror） |
| Windows NSIS 安装包与便携版 PE 版本号 | `0.5.0`（在干净合并提交上重新构建并写入 `BUILD-INFO.json` / `verification.json`） |

## 7. 已知边界（未覆盖项如实披露）

- **未在实体手机上安装测试**：验证环境为 x86_64 Android 14 模拟器（应用包同时包含真机 `arm64-v8a` 原生库）。不同品牌刘海/挖孔/手势导航形态可能存在细微视觉差异。
- **部分原生流程未专项实测**：手机相册/相机图片插入上传、云盘 provider（如 Google Drive）SAF 读取、DOCX/HTML 导出的逐字节拉回校验（与已实测通过的 Markdown 导出共用同一 `android_export_document` SAF 通道）、安卓应用内回收目录的图形化找回界面（回收文件保存在 `app_cache_dir/trash`）。
- **Windows 原生人工 smoke**：本轮未对全新机器上的安装/卸载/覆盖安装人工流程做独立重测（此前 v0.3.0 → v0.4.0 本机覆盖升级已验证正常）；Windows 与 Android 均未做商店渠道分发。
- **编译期提示**：Android target 编译存在 3 条跨平台 cfg 引起的 Rust 未使用/不可达代码警告（`Emitter/Manager` 导入、非 Windows `reveal_in_explorer` 早退、桌面单实例专用的 `OpenPayload::is_empty`）及 Gradle DSL 弃用提示，均不影响产物运行，未通过屏蔽日志或调高阈值掩盖。
