mod android_library;
mod backups;
mod diagnostics;
mod file_io;
mod grants;
mod path_utils;
mod recovery;

use backups::{backup_before_overwrite, BackupInfo, BackupPolicy};
use diagnostics::DiagnosticsInfo;
use file_io::{atomic_write, atomic_write_versioned, content_digest, write_new_file, ExpectedFile};
use grants::GrantStore;
use path_utils::validated_child_path;
use recovery::RecoveryInfo;
use serde::Serialize;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Instant, UNIX_EPOCH};
use tauri::{Emitter, Manager};
use walkdir::WalkDir;

#[cfg(target_os = "windows")]
mod window_shape {
    use std::ffi::c_void;

    type Hwnd = *mut c_void;
    type Hrgn = *mut c_void;

    #[repr(C)]
    #[derive(Default)]
    struct Rect {
        left: i32,
        top: i32,
        right: i32,
        bottom: i32,
    }

    #[link(name = "user32")]
    extern "system" {
        fn GetWindowRect(hwnd: Hwnd, rect: *mut Rect) -> i32;
        fn SetWindowRgn(hwnd: Hwnd, region: Hrgn, redraw: i32) -> i32;
        fn IsZoomed(hwnd: Hwnd) -> i32;
    }

    #[link(name = "gdi32")]
    extern "system" {
        fn CreateRoundRectRgn(
            left: i32,
            top: i32,
            right: i32,
            bottom: i32,
            width: i32,
            height: i32,
        ) -> Hrgn;
        fn DeleteObject(object: *mut c_void) -> i32;
    }

    pub fn round_webview(window: &tauri::WebviewWindow) {
        if let Ok(hwnd) = window.hwnd() {
            apply(hwnd.0 as isize as Hwnd, window.scale_factor().unwrap_or(1.0));
        }
    }

    pub fn round_window(window: &tauri::Window) {
        if let Ok(hwnd) = window.hwnd() {
            apply(hwnd.0 as isize as Hwnd, window.scale_factor().unwrap_or(1.0));
        }
    }

    fn apply(hwnd: Hwnd, scale_factor: f64) {
        if hwnd.is_null() {
            return;
        }
        let mut rect = Rect::default();
        let measured = unsafe { GetWindowRect(hwnd, &mut rect) };
        if measured == 0 {
            return;
        }
        let width = (rect.right - rect.left).max(1);
        let height = (rect.bottom - rect.top).max(1);

        if unsafe { IsZoomed(hwnd) } != 0 {
            unsafe {
                SetWindowRgn(hwnd, std::ptr::null_mut(), 1);
            }
            return;
        }

        // 16 CSS-pixel radius. CreateRoundRectRgn expects the ellipse diameter.
        let diameter = ((32.0 * scale_factor).round() as i32).max(2);
        let region = unsafe { CreateRoundRectRgn(0, 0, width + 1, height + 1, diameter, diameter) };
        if region.is_null() {
            return;
        }
        let accepted = unsafe { SetWindowRgn(hwnd, region, 1) };
        if accepted == 0 {
            unsafe {
                DeleteObject(region);
            }
        }
    }
}

#[cfg(not(target_os = "windows"))]
mod window_shape {
    pub fn round_webview(_window: &tauri::WebviewWindow) {}
    pub fn round_window(_window: &tauri::Window) {}
}

static FILE_MUTATION_LOCK: Mutex<()> = Mutex::new(());
static IMAGE_COUNTER: AtomicU64 = AtomicU64::new(0);
#[cfg(target_os = "android")]
static ANDROID_EXPORT_COUNTER: AtomicU64 = AtomicU64::new(0);

#[derive(Default)]
struct SearchState {
    active: Mutex<HashMap<String, Arc<AtomicBool>>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct StorageInfo {
    recovery: RecoveryInfo,
    backups: BackupInfo,
    diagnostics: DiagnosticsInfo,
}
const MAX_DIRECTORY_DEPTH: usize = 16;
const MAX_DOCUMENT_BYTES: u64 = 64 * 1024 * 1024;
const MAX_IMAGE_BYTES: usize = 64 * 1024 * 1024;
const MAX_EXPORT_BYTES: usize = 128 * 1024 * 1024;
const MAX_SEARCH_RESULTS: usize = 50;

fn file_mutation_guard() -> MutexGuard<'static, ()> {
    FILE_MUTATION_LOCK.lock().unwrap_or_else(|error| error.into_inner())
}

const MARKDOWN_EXTENSIONS: &[&str] = &["md", "markdown", "mdown", "mkd", "txt"];
const SKIP_DIRECTORIES: &[&str] = &[
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "target",
    ".idea",
    ".vscode",
    ".obsidian",
    ".trash",
    "dist",
];

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
struct FileNode {
    name: String,
    path: String,
    is_dir: bool,
    children: Vec<FileNode>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct TextDocument {
    path: String,
    name: String,
    content: String,
    modified_ms: u64,
    size: u64,
    content_hash: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SaveResult {
    modified_ms: u64,
    size: u64,
    content_hash: String,
}

fn modified_ms(metadata: &fs::Metadata) -> u64 {
    metadata
        .modified()
        .ok()
        .and_then(|time| time.duration_since(UNIX_EPOCH).ok())
        .map(|duration| duration.as_millis() as u64)
        .unwrap_or(0)
}

fn is_markdown_file(path: &Path) -> bool {
    path.extension()
        .and_then(|extension| extension.to_str())
        .map(|extension| {
            MARKDOWN_EXTENSIONS
                .iter()
                .any(|candidate| extension.eq_ignore_ascii_case(candidate))
        })
        .unwrap_or(false)
}

fn should_skip_dir(name: &str) -> bool {
    name.starts_with('.')
        || SKIP_DIRECTORIES
            .iter()
            .any(|candidate| name.eq_ignore_ascii_case(candidate))
}

fn read_directory(path: &Path, depth: usize) -> Result<Vec<FileNode>, String> {
    if depth > MAX_DIRECTORY_DEPTH {
        return Ok(Vec::new());
    }
    let entries = fs::read_dir(path).map_err(|error| format!("无法读取目录 {}: {error}", path.display()))?;
    let mut nodes = Vec::new();
    for entry in entries.flatten() {
        let entry_path = entry.path();
        let Some(entry_path_text) = entry_path.to_str() else {
            continue;
        };
        let name = entry.file_name().to_string_lossy().to_string();
        let metadata = match fs::symlink_metadata(&entry_path) {
            Ok(metadata) => metadata,
            Err(_) => continue,
        };
        if metadata.file_type().is_symlink() {
            continue;
        }
        if metadata.is_dir() {
            if should_skip_dir(&name) {
                continue;
            }
            let children = read_directory(&entry_path, depth + 1).unwrap_or_default();
            nodes.push(FileNode {
                name,
                path: entry_path_text.to_string(),
                is_dir: true,
                children,
            });
        } else if metadata.is_file() && is_markdown_file(&entry_path) {
            nodes.push(FileNode {
                name,
                path: entry_path_text.to_string(),
                is_dir: false,
                children: Vec::new(),
            });
        }
    }
    nodes.sort_by(|left, right| {
        right
            .is_dir
            .cmp(&left.is_dir)
            .then_with(|| left.name.to_lowercase().cmp(&right.name.to_lowercase()))
    });
    Ok(nodes)
}

fn allow_asset_directory(app: &tauri::AppHandle, path: &Path) {
    if let Ok(canonical) = fs::canonicalize(path) {
        // This expansion is only for rendering images; it is not user consent
        // for opening or mutating files under this directory.
        let _ = grants::with_internal_scope_update(|| {
            app.asset_protocol_scope().allow_directory(canonical, true)
        });
    }
}

fn access_denied() -> String {
    "ACCESS_DENIED:该位置未通过文件选择器或工作区授权，请重新选择文件或文件夹。".into()
}

/// A path is user-authorized when it is covered by a persisted grant, or when
/// a native picker emitted a selection event for that exact path. Runtime
/// asset-scope expansions made only to render relative images are excluded
/// from that event source and must never authorize reads or mutations.
fn authorize_path(store: &GrantStore, path: &Path) -> Result<(), String> {
    if store.allows_existing(path) {
        return Ok(());
    }
    if grants::is_exact_user_selection(path) {
        if path.is_dir() {
            store.record_workspace(path)?;
        } else {
            store.record_file(path)?;
        }
        return Ok(());
    }
    Err(access_denied())
}

fn ensure_workspace_path(store: &GrantStore, path: &Path) -> Result<(), String> {
    if store.allows_under_workspace(path) {
        Ok(())
    } else {
        Err(access_denied())
    }
}

fn read_workspace_core(path: &str) -> Result<Vec<FileNode>, String> {
    let root = PathBuf::from(path);
    if !root.is_dir() {
        return Err(format!("工作区不是目录: {path}"));
    }
    read_directory(&root, 0)
}

#[tauri::command(async)]
fn read_workspace(app: tauri::AppHandle, store: tauri::State<'_, GrantStore>, path: String) -> Result<Vec<FileNode>, String> {
    let root = PathBuf::from(&path);
    authorize_path(&store, &root)?;
    let result = read_workspace_core(&path);
    if result.is_ok() {
        allow_asset_directory(&app, &root);
        let _ = diagnostics::log_event(&app, "info", "workspace_loaded", None);
    }
    result
}

fn read_text_file_core(path: &str) -> Result<TextDocument, String> {
    let file_path = PathBuf::from(path);
    let metadata = fs::metadata(&file_path).map_err(|error| format!("无法读取文件信息: {error}"))?;
    if !metadata.is_file() {
        return Err(format!("不是文件: {path}"));
    }
    if metadata.len() > MAX_DOCUMENT_BYTES {
        return Err(format!("文件超过 64 MiB，无法安全打开: {path}"));
    }
    let bytes = fs::read(&file_path)
        .map_err(|error| format!("无法读取文件 {}: {error}", file_path.display()))?;
    if bytes.len() as u64 > MAX_DOCUMENT_BYTES {
        return Err(format!("文件超过 64 MiB，无法安全打开: {path}"));
    }
    let content_hash = content_digest(&bytes);
    let content = String::from_utf8(bytes)
        .map_err(|_| format!("无法以 UTF-8 读取文件 {}", file_path.display()))?;
    Ok(TextDocument {
        path: file_path.to_string_lossy().to_string(),
        name: file_path
            .file_name()
            .map(|name| name.to_string_lossy().to_string())
            .unwrap_or_else(|| "Untitled".into()),
        content,
        modified_ms: modified_ms(&metadata),
        size: metadata.len(),
        content_hash,
    })
}

#[tauri::command(async)]
fn read_text_file(app: tauri::AppHandle, store: tauri::State<'_, GrantStore>, path: String) -> Result<TextDocument, String> {
    let candidate = PathBuf::from(&path);
    authorize_path(&store, &candidate)?;
    let result = read_text_file_core(&path);
    if result.is_ok() {
        if let Some(parent) = PathBuf::from(&path).parent() {
            allow_asset_directory(&app, parent);
        }
    }
    result
}

fn write_text_file_core(
    path: &str,
    content: &str,
    expected_modified_ms: Option<u64>,
    expected_size: Option<u64>,
    expected_content_hash: Option<String>,
    backup: Option<(&tauri::AppHandle, BackupPolicy)>,
) -> Result<SaveResult, String> {
    let _guard = file_mutation_guard();
    let file_path = PathBuf::from(path);
    let expected = match (expected_modified_ms, expected_size, expected_content_hash) {
        (Some(modified_ms), Some(size), Some(content_hash)) => Some(ExpectedFile { modified_ms, size, content_hash }),
        (None, None, None) => None,
        _ => return Err("保存版本信息不完整。".into()),
    };
    if let Some((app, policy)) = backup {
        if policy.enabled {
            match backup_before_overwrite(app, &file_path, content.as_bytes(), policy) {
                Ok(Some(_)) => {
                    let _ = diagnostics::log_event(app, "info", "backup_created", None);
                }
                Ok(None) => {}
                Err(error) => {
                    let _ = diagnostics::log_event(app, "warn", "backup_failed", Some(&error));
                }
            }
        }
    }
    atomic_write_versioned(&file_path, content.as_bytes(), expected)?;
    let metadata = fs::metadata(&file_path).map_err(|error| format!("无法读取保存结果: {error}"))?;
    Ok(SaveResult {
        modified_ms: modified_ms(&metadata),
        size: metadata.len(),
        content_hash: content_digest(content.as_bytes()),
    })
}

#[tauri::command(async)]
fn write_text_file(
    app: tauri::AppHandle,
    store: tauri::State<'_, GrantStore>,
    path: String,
    content: String,
    expected_modified_ms: Option<u64>,
    expected_size: Option<u64>,
    expected_content_hash: Option<String>,
    backup_policy: Option<BackupPolicy>,
) -> Result<SaveResult, String> {
    authorize_path(&store, &PathBuf::from(&path))?;
    write_text_file_core(
        &path,
        &content,
        expected_modified_ms,
        expected_size,
        expected_content_hash,
        backup_policy.map(|policy| (&app, policy)),
    )
}

fn create_file_core(parent: String, name: String, content: String) -> Result<String, String> {
    let _guard = file_mutation_guard();
    let path = validated_child_path(Path::new(&parent), &name)?;
    write_new_file(&path, content.as_bytes())?;
    Ok(path.to_string_lossy().to_string())
}

fn create_folder_core(parent: String, name: String) -> Result<String, String> {
    let _guard = file_mutation_guard();
    let path = validated_child_path(Path::new(&parent), &name)?;
    fs::create_dir(&path).map_err(|error| {
        if error.kind() == std::io::ErrorKind::AlreadyExists {
            format!("文件夹已存在: {}", path.display())
        } else {
            format!("无法创建文件夹: {error}")
        }
    })?;
    Ok(path.to_string_lossy().to_string())
}

fn rename_path_core(path: String, new_name: String) -> Result<String, String> {
    let _guard = file_mutation_guard();
    let source = PathBuf::from(&path);
    if !source.exists() {
        return Err(format!("路径不存在: {path}"));
    }
    let parent = source.parent().ok_or("无法确定父目录")?;
    let target = validated_child_path(parent, &new_name)?;
    if target.exists() {
        let same_file = match (fs::canonicalize(&source), fs::canonicalize(&target)) {
            (Ok(source), Ok(target)) => source == target,
            _ => false,
        };
        if !same_file {
            return Err(format!("目标已存在: {}", target.display()));
        }
        if source == target {
            return Ok(target.to_string_lossy().to_string());
        }
    }
    fs::rename(&source, &target).map_err(|error| format!("重命名失败: {error}"))?;
    Ok(target.to_string_lossy().to_string())
}

#[cfg(not(any(target_os = "android", target_os = "ios")))]
fn trash_path_core(path: String) -> Result<(), String> {
    let _guard = file_mutation_guard();
    trash::delete(PathBuf::from(&path)).map_err(|error| format!("无法移到回收站: {error}"))
}

#[cfg(target_os = "android")]
fn trash_path_core(path: String, app: &tauri::AppHandle) -> Result<(), String> {
    let _guard = file_mutation_guard();
    let source = PathBuf::from(&path);
    let metadata = fs::symlink_metadata(&source)
        .map_err(|error| format!("无法读取要移到回收站的文件信息: {error}"))?;
    let cache_dir = app
        .path()
        .app_cache_dir()
        .map_err(|error| format!("无法确定安卓回收站目录: {error}"))?;
    let trash_dir = cache_dir.join("trash");
    fs::create_dir_all(&trash_dir)
        .map_err(|error| format!("无法创建安卓回收站目录: {error}"))?;

    let original_name = source
        .file_name()
        .map(|name| name.to_string_lossy().into_owned())
        .filter(|name| !name.is_empty())
        .unwrap_or_else(|| "file".to_string());
    let millis = std::time::SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or(0);
    let mut destination = None;
    for serial in 0..=9999u32 {
        let name = if serial == 0 {
            format!("{millis}_{original_name}")
        } else {
            format!("{millis}_{original_name}_{serial}")
        };
        let candidate = trash_dir.join(name);
        if fs::symlink_metadata(&candidate).is_err() {
            destination = Some(candidate);
            break;
        }
    }
    let destination = destination.ok_or("无法在安卓回收站中分配唯一文件名")?;

    match fs::rename(&source, &destination) {
        Ok(()) => Ok(()),
        Err(_rename_error) if metadata.is_file() => {
            // Cache and library can live on different mounts. Fall back to a
            // byte copy, then remove the original only after the copy succeeds.
            if let Err(copy_error) = fs::copy(&source, &destination) {
                let _ = fs::remove_file(&destination);
                return Err(format!("无法把文件复制到安卓回收站: {copy_error}"));
            }
            if let Err(remove_error) = fs::remove_file(&source) {
                let _ = fs::remove_file(&destination);
                return Err(format!("文件已复制到回收站，但无法移除原文件: {remove_error}"));
            }
            Ok(())
        }
        Err(error) => Err(format!("无法移到回收站: {error}")),
    }
}

#[cfg(target_os = "ios")]
fn trash_path_core(_path: String) -> Result<(), String> {
    Err("该功能当前平台暂未支持".into())
}

#[tauri::command(async)]
fn create_file(store: tauri::State<'_, GrantStore>, parent: String, name: String, content: String) -> Result<String, String> {
    ensure_workspace_path(&store, Path::new(&parent))?;
    create_file_core(parent, name, content)
}

#[tauri::command(async)]
fn create_folder(store: tauri::State<'_, GrantStore>, parent: String, name: String) -> Result<String, String> {
    // The welcome flow lets the picker choose a new workspace's parent. Accept
    // that exact picker entry, then require the parent to be a workspace grant.
    authorize_path(&store, Path::new(&parent))?;
    ensure_workspace_path(&store, Path::new(&parent))?;
    create_folder_core(parent, name)
}

#[tauri::command(async)]
fn rename_path(store: tauri::State<'_, GrantStore>, path: String, new_name: String) -> Result<String, String> {
    ensure_workspace_path(&store, Path::new(&path))?;
    rename_path_core(path, new_name)
}

#[tauri::command(async)]
fn trash_path(
    store: tauri::State<'_, GrantStore>,
    app: tauri::AppHandle,
    path: String,
) -> Result<(), String> {
    ensure_workspace_path(&store, Path::new(&path))?;
    #[cfg(target_os = "android")]
    {
        trash_path_core(path, &app)
    }
    #[cfg(not(target_os = "android"))]
    {
        let _ = &app;
        trash_path_core(path)
    }
}

#[tauri::command]
fn reveal_in_explorer(path: String) -> Result<(), String> {
    let target = PathBuf::from(&path);
    let argument = if target.is_dir() {
        target.to_string_lossy().to_string()
    } else {
        format!("/select,{}", target.to_string_lossy())
    };
    #[cfg(target_os = "windows")]
    {
        std::process::Command::new("explorer.exe")
            .arg(argument)
            .spawn()
            .map_err(|error| format!("无法打开资源管理器: {error}"))?;
    }
    #[cfg(not(target_os = "windows"))]
    {
        let _ = argument;
        return Err("当前平台暂未实现打开资源管理器".into());
    }
    Ok(())
}

fn write_export_core(path: String, content: String) -> Result<(), String> {
    let _guard = file_mutation_guard();
    atomic_write(&PathBuf::from(&path), content.as_bytes())
}

#[tauri::command(async)]
fn write_export(store: tauri::State<'_, GrantStore>, path: String, content: String) -> Result<(), String> {
    authorize_path(&store, &PathBuf::from(&path))?;
    write_export_core(path, content)
}

fn write_export_bytes_core(path: String, bytes: Vec<u8>) -> Result<(), String> {
    if bytes.len() > MAX_EXPORT_BYTES {
        return Err("导出文件超过 128 MiB，无法写入。".into());
    }
    let _guard = file_mutation_guard();
    atomic_write(&PathBuf::from(&path), &bytes)
}

#[tauri::command(async)]
fn write_export_bytes(store: tauri::State<'_, GrantStore>, path: String, bytes: Vec<u8>) -> Result<(), String> {
    authorize_path(&store, &PathBuf::from(&path))?;
    write_export_bytes_core(path, bytes)
}

fn read_export_image_core(path: String) -> Result<Vec<u8>, String> {
    let file_path = PathBuf::from(&path);
    let metadata = fs::metadata(&file_path).map_err(|error| format!("无法读取图片信息: {error}"))?;
    if !metadata.is_file() {
        return Err("图片路径不是文件。".into());
    }
    if metadata.len() > MAX_IMAGE_BYTES as u64 {
        return Err("图片超过 64 MiB，无法嵌入导出。".into());
    }
    let bytes = fs::read(&file_path).map_err(|error| format!("无法读取图片 {}: {error}", file_path.display()))?;
    if bytes.len() > MAX_IMAGE_BYTES {
        return Err("图片超过 64 MiB，无法嵌入导出。".into());
    }
    Ok(bytes)
}

#[tauri::command(async)]
fn read_export_image(store: tauri::State<'_, GrantStore>, path: String) -> Result<Vec<u8>, String> {
    let file_path = PathBuf::from(&path);
    authorize_path(&store, &file_path)?;
    read_export_image_core(path)
}

#[tauri::command(async)]
fn save_image_core(workspace: String, file_name: String, bytes: Vec<u8>) -> Result<String, String> {
    let _guard = file_mutation_guard();
    if bytes.len() > MAX_IMAGE_BYTES {
        return Err("图片超过 64 MiB，无法保存。".into());
    }
    let workspace_path = PathBuf::from(&workspace);
    if !workspace_path.is_dir() {
        return Err("保存图片前需要先打开一个工作区。".into());
    }
    let canonical_workspace = fs::canonicalize(&workspace_path)
        .map_err(|error| format!("无法确认工作区位置: {error}"))?;
    let safe_name = Path::new(&file_name)
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or("image.png");
    let extension = Path::new(safe_name)
        .extension()
        .and_then(|value| value.to_str())
        .unwrap_or("png")
        .to_ascii_lowercase();
    if !["png", "jpg", "jpeg", "gif", "webp", "svg", "bmp"].contains(&extension.as_str()) {
        return Err("不支持的图片格式。".into());
    }
    let stem_source = Path::new(safe_name)
        .file_stem()
        .and_then(|value| value.to_str())
        .unwrap_or("image");
    let mut stem: String = stem_source
        .chars()
        .map(|character| {
            if character.is_alphanumeric() || character == '-' || character == '_' {
                character
            } else {
                '-'
            }
        })
        .take(64)
        .collect();
    while stem.contains("--") {
        stem = stem.replace("--", "-");
    }
    stem = stem.trim_matches('-').to_string();
    if stem.is_empty() {
        stem = "image".into();
    }

    let assets = workspace_path.join("assets");
    match fs::symlink_metadata(&assets) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() || !metadata.is_dir() {
                return Err("图片目录不能是链接或非目录文件。".into());
            }
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            fs::create_dir(&assets).map_err(|error| format!("无法创建图片目录: {error}"))?;
        }
        Err(error) => return Err(format!("无法检查图片目录: {error}")),
    }
    let canonical_assets = fs::canonicalize(&assets)
        .map_err(|error| format!("无法确认图片目录位置: {error}"))?;
    if !canonical_assets.starts_with(&canonical_workspace) {
        return Err("图片目录超出了当前工作区。".into());
    }

    let millis = std::time::SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or(0);
    for _ in 0..128 {
        let serial = IMAGE_COUNTER.fetch_add(1, Ordering::Relaxed);
        let file_name = format!("{stem}-{millis}-{serial}.{extension}");
        let target = assets.join(&file_name);
        match write_new_file(&target, &bytes) {
            Ok(()) => return Ok(format!("assets/{file_name}")),
            Err(_) if target.exists() => continue,
            Err(error) => return Err(error),
        }
    }
    Err("无法分配唯一的图片文件名。".into())
}

#[tauri::command(async)]
fn save_image(store: tauri::State<'_, GrantStore>, workspace: String, file_name: String, bytes: Vec<u8>) -> Result<String, String> {
    ensure_workspace_path(&store, Path::new(&workspace))?;
    save_image_core(workspace, file_name, bytes)
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SearchHit {
    name: String,
    path: String,
    snippet: String,
    line: usize,
    match_count: usize,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SearchResponse {
    items: Vec<SearchHit>,
    truncated: bool,
    skipped: usize,
    truncated_reason: Option<String>,
    cancelled: bool,
    bytes_scanned: u64,
    elapsed_ms: u64,
    skipped_oversized: usize,
    skipped_unreadable: usize,
    skipped_path: usize,
}

const MAX_SEARCH_FILE_BYTES: u64 = 2 * 1024 * 1024;
const MAX_SEARCH_TOTAL_BYTES: u64 = 128 * 1024 * 1024;
const MAX_SEARCH_TIME_MS: u64 = 6000;

fn empty_search_response() -> SearchResponse {
    SearchResponse {
        items: Vec::new(),
        truncated: false,
        skipped: 0,
        truncated_reason: None,
        cancelled: false,
        bytes_scanned: 0,
        elapsed_ms: 0,
        skipped_oversized: 0,
        skipped_unreadable: 0,
        skipped_path: 0,
    }
}

/// Bounded backend search. It reports why work stopped, never yields partial
/// snippets, and counts line-local matches in one UTF-8 pass per line.
fn search_directory(
    root_path: &Path,
    query: &str,
    cancel: Option<&AtomicBool>,
    time_budget_ms: u64,
) -> Result<SearchResponse, String> {
    if !root_path.is_dir() {
        return Err(format!("搜索位置不是目录: {}", root_path.display()));
    }
    let started = Instant::now();
    let needle = query.trim().to_lowercase();
    if needle.is_empty() {
        return Ok(empty_search_response());
    }
    let mut response = empty_search_response();
    let is_cancelled = || cancel.map(|flag| flag.load(Ordering::Relaxed)).unwrap_or(false);
    for entry in WalkDir::new(root_path)
        .max_depth(MAX_DIRECTORY_DEPTH)
        .into_iter()
        .filter_entry(|entry| {
            if entry.depth() == 0 {
                return true;
            }
            if entry.file_type().is_symlink() {
                return false;
            }
            if entry.file_type().is_dir() {
                return !entry
                    .file_name()
                    .to_str()
                    .map(should_skip_dir)
                    .unwrap_or(false);
            }
            true
        })
        .flatten()
    {
        if is_cancelled() {
            response.cancelled = true;
            break;
        }
        if started.elapsed().as_millis() as u64 >= time_budget_ms {
            response.truncated = true;
            response.truncated_reason = Some("time_budget".into());
            break;
        }
        let path = entry.path();
        if !entry.file_type().is_file() || !is_markdown_file(path) {
            continue;
        }
        let Some(path_text) = path.to_str() else {
            response.skipped += 1;
            response.skipped_path += 1;
            continue;
        };
        let metadata = match fs::metadata(path) {
            Ok(metadata) => metadata,
            Err(_) => {
                response.skipped += 1;
                response.skipped_unreadable += 1;
                continue;
            }
        };
        if metadata.len() > MAX_SEARCH_FILE_BYTES {
            response.skipped += 1;
            response.skipped_oversized += 1;
            continue;
        }
        if response.bytes_scanned.saturating_add(metadata.len()) > MAX_SEARCH_TOTAL_BYTES {
            response.truncated = true;
            response.truncated_reason = Some("byte_budget".into());
            break;
        }
        let content = match fs::read_to_string(path) {
            Ok(content) => content,
            Err(_) => {
                response.skipped += 1;
                response.skipped_unreadable += 1;
                continue;
            }
        };
        response.bytes_scanned = response.bytes_scanned.saturating_add(metadata.len());
        let mut match_count = 0usize;
        let mut first_line = 1usize;
        let mut snippet = String::new();
        for (index, line) in content.lines().enumerate() {
            let lowered = line.to_lowercase();
            let count = lowered.matches(&needle).count();
            if count > 0 {
                if match_count == 0 {
                    first_line = index + 1;
                    snippet = line.trim().chars().take(180).collect();
                }
                match_count += count;
            }
        }
        if match_count == 0 {
            continue;
        }
        response.items.push(SearchHit {
            name: path
                .file_name()
                .map(|name| name.to_string_lossy().to_string())
                .unwrap_or_default(),
            path: path_text.to_string(),
            snippet,
            line: first_line,
            match_count,
        });
        if response.items.len() > MAX_SEARCH_RESULTS {
            response.truncated = true;
            response.truncated_reason = Some("result_limit".into());
            break;
        }
    }
    response.items.truncate(MAX_SEARCH_RESULTS);
    response.items.sort_by(|left, right| {
        left.name
            .to_lowercase()
            .cmp(&right.name.to_lowercase())
            .then_with(|| left.path.cmp(&right.path))
    });
    response.elapsed_ms = started.elapsed().as_millis() as u64;
    Ok(response)
}

#[tauri::command(async)]
fn search_workspace(
    state: tauri::State<'_, SearchState>,
    store: tauri::State<'_, GrantStore>,
    root: String,
    query: String,
    request_id: Option<String>,
) -> Result<SearchResponse, String> {
    ensure_workspace_path(&store, Path::new(&root))?;
    let key = request_id.unwrap_or_else(|| "default".into());
    let token = Arc::new(AtomicBool::new(false));
    {
        let mut active = state.active.lock().unwrap_or_else(|error| error.into_inner());
        if let Some(previous) = active.insert(key.clone(), Arc::clone(&token)) {
            previous.store(true, Ordering::Relaxed);
        }
    }
    let outcome = search_directory(Path::new(&root), &query, Some(&token), MAX_SEARCH_TIME_MS);
    {
        let mut active = state.active.lock().unwrap_or_else(|error| error.into_inner());
        if active.get(&key).map(|current| Arc::ptr_eq(current, &token)).unwrap_or(false) {
            active.remove(&key);
        }
    }
    outcome
}

#[tauri::command]
fn cancel_search(state: tauri::State<'_, SearchState>, request_id: String) {
    if let Some(token) = state
        .active
        .lock()
        .unwrap_or_else(|error| error.into_inner())
        .remove(&request_id)
    {
        token.store(true, Ordering::Relaxed);
    }
}

#[tauri::command]
fn get_platform() -> String {
    std::env::consts::OS.to_string()
}

#[tauri::command(async)]
fn storage_info(app: tauri::AppHandle) -> Result<StorageInfo, String> {
    Ok(StorageInfo {
        recovery: recovery::recovery_info(app.clone())?,
        backups: backups::backup_info(&app)?,
        diagnostics: diagnostics::diagnostics_info(app)?,
    })
}

// ------------------------------------------------------- launch / open with ---

#[derive(Default)]
struct OpenQueue {
    paths: Mutex<Vec<String>>,
    errors: Mutex<Vec<String>>,
}

#[derive(Serialize, Clone, Default)]
#[serde(rename_all = "camelCase")]
struct OpenPayload {
    paths: Vec<String>,
    errors: Vec<String>,
}

impl OpenPayload {
    fn is_empty(&self) -> bool {
        self.paths.is_empty() && self.errors.is_empty()
    }
}

/// Windows canonicalize returns \\?\C:\... — strip it so launch paths match
/// the paths the workspace tree already uses (and so the UI shows a real path).
fn strip_verbatim_prefix(path: &Path) -> String {
    let value = path.to_string_lossy().to_string();
    if let Some(rest) = value.strip_prefix(r"\\?\UNC\") {
        format!(r"\\{}", rest)
    } else if let Some(rest) = value.strip_prefix(r"\\?\") {
        rest.to_string()
    } else {
        value
    }
}

fn normalize_open_path(raw: &Path) -> Result<String, String> {
    let metadata = fs::metadata(raw).map_err(|_| format!("无法访问文件：{}", raw.display()))?;
    if !metadata.is_file() {
        return Err(format!("不是可打开的文件：{}", raw.display()));
    }
    if metadata.len() > MAX_DOCUMENT_BYTES {
        return Err(format!("文件超过 64 MB，暂不支持：{}", raw.display()));
    }
    let extension = raw
        .extension()
        .and_then(|value| value.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if !MARKDOWN_EXTENSIONS.contains(&extension.as_str()) {
        return Err(format!(
            "不支持的文件类型（仅支持 Markdown / 文本）：{}",
            raw.display()
        ));
    }
    let canonical =
        fs::canonicalize(raw).map_err(|_| format!("无法解析路径：{}", raw.display()))?;
    Ok(strip_verbatim_prefix(&canonical))
}

/// Turn raw process arguments into validated files plus per-file error messages.
fn collect_open_payload(args: &[String]) -> OpenPayload {
    let mut payload = OpenPayload::default();
    for arg in args {
        let value = arg.trim();
        if value.is_empty() || value.starts_with('-') {
            continue;
        }
        match normalize_open_path(Path::new(value)) {
            Ok(path) => {
                if !payload.paths.iter().any(|item| item.eq_ignore_ascii_case(&path)) {
                    payload.paths.push(path);
                }
            }
            Err(message) => payload.errors.push(message),
        }
    }
    payload
}

fn queue_open_payload(queue: &OpenQueue, payload: OpenPayload) {
    let mut paths = queue.paths.lock().unwrap_or_else(|error| error.into_inner());
    for path in payload.paths {
        if !paths.iter().any(|item| item.eq_ignore_ascii_case(&path)) {
            paths.push(path);
        }
    }
    drop(paths);
    let mut errors = queue.errors.lock().unwrap_or_else(|error| error.into_inner());
    errors.extend(payload.errors);
}

#[cfg(not(any(target_os = "android", target_os = "ios")))]
fn focus_main_window(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.unminimize();
        let _ = window.set_focus();
    }
}

/// Probe whether the user can create files in a workspace. Used to show a
/// readable "read-only" state before the first failed save.
#[tauri::command]
fn workspace_writable(store: tauri::State<'_, GrantStore>, path: String) -> bool {
    let directory = PathBuf::from(&path);
    if !directory.is_dir() || !store.allows_under_workspace(&directory) {
        return false;
    }
    let probe = directory.join(format!(".inkstone-write-probe-{}", std::process::id()));
    match fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&probe)
    {
        Ok(file) => {
            drop(file);
            let _ = fs::remove_file(&probe);
            true
        }
        Err(_) => false,
    }
}

/// The frontend calls this once after mounting, so an early file-open request
/// can never be lost to the "event fired before the page loaded" race.
#[tauri::command]
fn take_pending_open(state: tauri::State<OpenQueue>) -> OpenPayload {
    let paths = std::mem::take(&mut *state.paths.lock().unwrap_or_else(|error| error.into_inner()));
    let errors = std::mem::take(&mut *state.errors.lock().unwrap_or_else(|error| error.into_inner()));
    OpenPayload { paths, errors }
}

// ------------------------------------------------ Android private library ---

#[cfg(target_os = "android")]
fn android_workspace_directory(
    app: &tauri::AppHandle,
    store: &GrantStore,
) -> Result<PathBuf, String> {
    let directory = app
        .path()
        .app_local_data_dir()
        .map_err(|error| format!("无法确定安卓私有资料库目录: {error}"))?
        .join("workspace");
    fs::create_dir_all(&directory)
        .map_err(|error| format!("无法创建安卓私有资料库目录: {error}"))?;
    store.record_workspace(&directory)?;
    // This only expands rendering scope; the persisted private workspace grant
    // recorded above is the source of authorization for reading and writing.
    allow_asset_directory(app, &directory);
    fs::canonicalize(&directory)
        .map_err(|error| format!("无法解析安卓私有资料库目录: {error}"))
}

#[cfg(target_os = "android")]
struct AndroidExportTempGuard {
    path: PathBuf,
}

#[cfg(target_os = "android")]
impl Drop for AndroidExportTempGuard {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
    }
}

#[tauri::command(async)]
fn android_library_workspace(
    app: tauri::AppHandle,
    store: tauri::State<'_, GrantStore>,
) -> Result<String, String> {
    #[cfg(target_os = "android")]
    {
        let directory = android_workspace_directory(&app, &store)?;
        Ok(directory.to_string_lossy().into_owned())
    }
    #[cfg(not(target_os = "android"))]
    {
        let _ = (&app, &store);
        Err("该功能仅 Android 平台支持".into())
    }
}

#[tauri::command]
async fn android_import_markdown(app: tauri::AppHandle) -> Result<Vec<String>, String> {
    #[cfg(not(target_os = "android"))]
    {
        let _ = &app;
        Err("该功能仅 Android 平台支持".into())
    }
    #[cfg(target_os = "android")]
    {
        let picked = inkstone_saf::pick_markdown(&app).await?;
        if picked.is_empty() {
            return Ok(Vec::new());
        }

        let store = app.state::<GrantStore>();
        let workspace = android_workspace_directory(&app, &store)?;
        let cache_dir = app
            .path()
            .app_cache_dir()
            .map_err(|error| format!("无法确定安卓导入缓存目录: {error}"))?;
        let import_dir = cache_dir.join("inkstone-imports");
        let mut imported = Vec::new();
        let mut errors = Vec::new();

        for file in picked {
            let label = if file.name.trim().is_empty() {
                "未命名文件"
            } else {
                file.name.trim()
            };
            let staged = match android_library::validate_staged_file(&file.temp_path, &import_dir) {
                Ok(path) => path,
                Err(error) => {
                    errors.push(format!("{label}: {error}"));
                    continue;
                }
            };
            let outcome = (|| -> Result<String, String> {
                let initial_target = validated_child_path(&workspace, &file.name)?;
                let original_name = initial_target
                    .file_name()
                    .and_then(|name| name.to_str())
                    .ok_or_else(|| format!("{label}: 文件名无效"))?
                    .to_string();
                if !android_library::is_supported_markdown_name(&original_name) {
                    return Err(format!(
                        "{label}: 不支持的文件类型，仅支持 Markdown / 文本文件。"
                    ));
                }
                let metadata = fs::metadata(&staged)
                    .map_err(|error| format!("{label}: 无法读取文件信息: {error}"))?;
                if !metadata.is_file() {
                    return Err(format!("{label}: 导入路径不是普通文件。"));
                }
                if !android_library::import_size_within_limit(metadata.len()) {
                    return Err(format!("{label}: 文件超过 16 MiB，无法导入。"));
                }
                let bytes = fs::read(&staged)
                    .map_err(|error| format!("{label}: 无法读取导入文件: {error}"))?;
                if !android_library::import_size_within_limit(bytes.len() as u64) {
                    return Err(format!("{label}: 文件超过 16 MiB，无法导入。"));
                }
                let content = android_library::decode_utf8_strip_bom(&bytes)
                    .map_err(|error| format!("{label}: {error}"))?;

                let target = {
                    let _guard = file_mutation_guard();
                    let candidate = android_library::unique_candidate_name(
                        &original_name,
                        |candidate| fs::symlink_metadata(workspace.join(candidate)).is_ok(),
                    );
                    let target = validated_child_path(&workspace, &candidate)?;
                    write_new_file(&target, content.as_bytes())?;
                    target
                };
                Ok(target.to_string_lossy().into_owned())
            })();
            // Staging files are owned by this import operation, success or not.
            let _ = fs::remove_file(&staged);
            match outcome {
                Ok(path) => imported.push(path),
                Err(error) => errors.push(error),
            }
        }

        if imported.is_empty() {
            if let Some(first_error) = errors.into_iter().next() {
                Err(first_error)
            } else {
                Err("导入失败：没有成功导入任何文件。".into())
            }
        } else {
            Ok(imported)
        }
    }
}

#[tauri::command]
async fn android_export_document(
    app: tauri::AppHandle,
    default_name: String,
    mime_type: String,
    content_base64: String,
) -> Result<Option<String>, String> {
    #[cfg(not(target_os = "android"))]
    {
        let _ = (&app, default_name, mime_type, content_base64);
        Err("该功能仅 Android 平台支持".into())
    }
    #[cfg(target_os = "android")]
    {
        if !android_library::is_allowed_export_mime(&mime_type) {
            return Err("不支持的导出 MIME 类型。".into());
        }
        let default_name = path_utils::validate_child_name(&default_name)?;
        let bytes = android_library::decode_export_base64(&content_base64)?;
        let cache_dir = app
            .path()
            .app_cache_dir()
            .map_err(|error| format!("无法确定安卓导出缓存目录: {error}"))?;
        let export_dir = cache_dir.join("inkstone-exports");
        fs::create_dir_all(&export_dir)
            .map_err(|error| format!("无法创建安卓导出暂存目录: {error}"))?;
        let canonical_export_dir = fs::canonicalize(&export_dir)
            .map_err(|error| format!("无法解析安卓导出暂存目录: {error}"))?;
        let millis = std::time::SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|duration| duration.as_millis())
            .unwrap_or(0);

        let mut staged_path = None;
        for _ in 0..128 {
            let serial = ANDROID_EXPORT_COUNTER.fetch_add(1, Ordering::Relaxed);
            let file_name = format!("inkstone-export-{millis}-{}-{serial}.tmp", std::process::id());
            let candidate = canonical_export_dir.join(file_name);
            let mut file = match fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&candidate)
            {
                Ok(file) => file,
                Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
                Err(error) => return Err(format!("无法创建导出暂存文件: {error}")),
            };
            let written = {
                use std::io::Write as _;
                file.write_all(&bytes).and_then(|_| file.sync_all())
            };
            drop(file);
            if let Err(error) = written {
                let _ = fs::remove_file(&candidate);
                return Err(format!("无法完整写入导出暂存文件: {error}"));
            }
            staged_path = Some(candidate);
            break;
        }
        let Some(temp_path) = staged_path else {
            return Err("无法分配唯一的导出暂存文件名。".into());
        };
        let _cleanup = AndroidExportTempGuard {
            path: temp_path.clone(),
        };
        drop(bytes);
        drop(content_base64);
        inkstone_saf::write_document(
            &app,
            default_name,
            mime_type,
            temp_path.to_string_lossy().into_owned(),
        )
        .await
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let startup_args: Vec<String> = std::env::args_os()
        .skip(1)
        .map(|value| value.to_string_lossy().to_string())
        .collect();
    let startup_payload = collect_open_payload(&startup_args);

    #[allow(unused_mut)]
    let mut builder = tauri::Builder::default()
        .manage(OpenQueue::default())
        .manage(SearchState::default());

    #[cfg(not(any(target_os = "android", target_os = "ios")))]
    {
        builder = builder.plugin(tauri_plugin_single_instance::init(|app, argv, _cwd| {
            let payload = collect_open_payload(&argv.iter().skip(1).cloned().collect::<Vec<_>>());
            if payload.is_empty() {
                focus_main_window(app);
                return;
            }
            let grants = app.state::<GrantStore>();
            for path in &payload.paths {
                let _ = grants.record_file(Path::new(path));
                let _ = app.asset_protocol_scope().allow_file(path);
            }
            let queue = app.state::<OpenQueue>();
            queue_open_payload(&queue, payload.clone());
            let _ = app.emit("inkstone://open-paths", payload);
            focus_main_window(app);
        }));
    }

    builder
        .plugin(inkstone_saf::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .setup(move |app| {
            let grants = GrantStore::load(app.handle()).map_err(std::io::Error::other)?;
            grants::install_picker_selection_listener(app.handle());
            for path in &startup_payload.paths {
                let _ = grants.record_file(Path::new(path));
                let _ = app.asset_protocol_scope().allow_file(path);
            }
            app.manage(grants);
            let queue = app.state::<OpenQueue>();
            queue_open_payload(&queue, startup_payload);
            if let Some(window) = app.get_webview_window("main") {
                window_shape::round_webview(&window);
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                #[cfg(not(target_os = "android"))]
                {
                    api.prevent_close();
                    let _ = window.emit("inkstone://close-requested", ());
                }
                #[cfg(target_os = "android")]
                {
                    let _ = &api;
                }
            }
            if matches!(
                event,
                tauri::WindowEvent::Resized(_) | tauri::WindowEvent::ScaleFactorChanged { .. }
            ) {
                window_shape::round_window(window);
            }
        })
        .invoke_handler(tauri::generate_handler![
            read_workspace,
            read_text_file,
            write_text_file,
            recovery::save_recovery_snapshot,
            recovery::list_recovery_snapshots,
            recovery::prune_recovery_snapshots,
            diagnostics::log_diagnostic,
            diagnostics::export_diagnostics,
            diagnostics::diagnostics_info,
            storage_info,
            create_file,
            create_folder,
            rename_path,
            trash_path,
            reveal_in_explorer,
            write_export,
            write_export_bytes,
            read_export_image,
            save_image,
            search_workspace,
            cancel_search,
            get_platform,
            take_pending_open,
            workspace_writable,
            android_library_workspace,
            android_import_markdown,
            android_export_document
        ])
        .run({
            // Opt-in WebView2 CDP endpoint for automated desktop tests only.
            // Normal launches do not set INKSTONE_CDP_PORT and never open a debug port.
            let mut context = tauri::generate_context!();
            if let Ok(port_value) = std::env::var("INKSTONE_CDP_PORT") {
                if let Ok(port) = port_value.parse::<u16>() {
                    if port != 0 {
                        for window in &mut context.config_mut().app.windows {
                            window.additional_browser_args = Some(format!(
                                "--remote-debugging-port={port} --remote-debugging-address=127.0.0.1"
                            ));
                        }
                    }
                }
            }
            context
        })
        .expect("error while running Inkstone");
}


#[cfg(test)]
mod tests {
    use super::*;

    fn temp_workspace(label: &str) -> PathBuf {
        let stamp = std::time::SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|value| value.as_nanos())
            .unwrap_or(0);
        let path = std::env::temp_dir().join(format!("inkstone-test-{label}-{}-{stamp}", std::process::id()));
        fs::create_dir_all(&path).expect("create temp workspace");
        path
    }

    #[test]
    fn workspace_document_roundtrip() {
        let root = temp_workspace("roundtrip");
        let path = root.join("hello.md");
        let path_text = path.to_string_lossy().to_string();
        let result = write_text_file_core(&path_text, "# Hello\n\nWorld", None, None, None, None)
            .expect("write document");
        assert!(result.size > 0);
        let document = read_text_file_core(&path_text).expect("read document");
        assert_eq!(document.content, "# Hello\n\nWorld");
        assert_eq!(result.content_hash, document.content_hash);
        let tree = read_workspace_core(&root.to_string_lossy()).expect("read workspace");
        assert_eq!(tree.len(), 1);
        assert_eq!(tree[0].name, "hello.md");

        let saved = write_text_file_core(
            &path_text,
            "# Updated",
            Some(document.modified_ms),
            Some(document.size),
            Some(document.content_hash.clone()),
            None,
        )
        .expect("save current generation");
        assert_eq!(saved.content_hash, content_digest(b"# Updated"));
        let conflict = write_text_file_core(
            &path_text,
            "stale edit",
            Some(document.modified_ms),
            Some(document.size),
            Some(document.content_hash.clone()),
            None,
        )
        .err()
        .expect("stale generation must conflict");
        assert!(conflict.starts_with("SAVE_CONFLICT:"));
        assert_eq!(read_text_file_core(&path_text).unwrap().content, "# Updated");
        fs::remove_dir_all(&root).ok();
    }

    #[test]
    fn create_rename_and_search() {
        let root = temp_workspace("files");
        let root_text = root.to_string_lossy().to_string();
        let file = create_file_core(root_text.clone(), "draft.md".into(), "needle in the haystack".into())
            .expect("create file");
        let folder = create_folder_core(root_text.clone(), "notes".into()).expect("create folder");
        assert!(create_file_core(root_text.clone(), "draft.md".into(), "replacement".into()).is_err());
        assert_eq!(fs::read_to_string(&file).unwrap(), "needle in the haystack");
        let renamed = rename_path_core(file.clone(), "final.md".into()).expect("rename file");
        assert!(Path::new(&renamed).exists());
        assert!(!Path::new(&file).exists());
        assert!(Path::new(&folder).is_dir());
        let matches = search_directory(Path::new(&root_text), "needle", None, MAX_SEARCH_TIME_MS).expect("search");
        assert_eq!(matches.items.len(), 1);
        assert_eq!(matches.items[0].name, "final.md");
        let export = root.join("export.html");
        write_export_core(export.to_string_lossy().to_string(), "<h1>ok</h1>".into()).expect("export");
        assert!(export.exists());
        fs::remove_dir_all(&root).ok();
    }

    #[test]
    fn image_is_saved_inside_workspace_assets() {
        let root = temp_workspace("images");
        let relative = save_image_core(
            root.to_string_lossy().to_string(),
            "a photo with spaces.png".into(),
            vec![137, 80, 78, 71],
        )
        .expect("save image");
        assert!(relative.starts_with("assets/"));
        let target = root.join(&relative);
        assert!(target.exists());
        assert_eq!(fs::read(target).expect("read image"), vec![137, 80, 78, 71]);
        fs::remove_dir_all(&root).ok();
    }

    #[test]
    fn image_names_are_unique_and_preserve_unicode() {
        let root = temp_workspace("image-unique");
        let first = save_image_core(root.to_string_lossy().to_string(), "中文 图片.png".into(), vec![1])
            .expect("first image");
        let second = save_image_core(root.to_string_lossy().to_string(), "中文 图片.png".into(), vec![2])
            .expect("second image");
        assert_ne!(first, second);
        assert!(first.contains("中文-图片"));
        assert_eq!(fs::read(root.join(first)).unwrap(), vec![1]);
        assert_eq!(fs::read(root.join(second)).unwrap(), vec![2]);
        fs::remove_dir_all(&root).ok();
    }

    #[test]
    fn binary_export_and_image_read_roundtrip() {
        let root = temp_workspace("binary-export");
        let path = root.join("document.docx");
        let bytes = vec![80, 75, 3, 4, 0, 255];
        write_export_bytes_core(path.to_string_lossy().to_string(), bytes.clone()).expect("binary export");
        assert_eq!(read_export_image_core(path.to_string_lossy().to_string()).unwrap(), bytes);
        fs::remove_dir_all(&root).ok();
    }

    #[test]
    fn search_includes_hidden_files_and_deep_documents() {
        let parent = temp_workspace("search-rules");
        let root = parent.join("target");
        fs::create_dir(&root).unwrap();
        fs::write(root.join(".hidden.md"), "needle hidden").unwrap();
        let mut deep = root.clone();
        for index in 0..13 {
            deep = deep.join(format!("level-{index}"));
        }
        fs::create_dir_all(&deep).unwrap();
        fs::write(deep.join("deep.md"), "needle deep").unwrap();
        let matches = search_directory(&root, "needle", None, MAX_SEARCH_TIME_MS).unwrap();
        assert_eq!(matches.items.len(), 2);
        assert!(matches.items.iter().any(|item| item.name == ".hidden.md"));
        assert!(matches.items.iter().any(|item| item.name == "deep.md"));
        assert!(search_directory(&parent.join("missing"), "needle", None, MAX_SEARCH_TIME_MS).is_err());
        fs::remove_dir_all(&parent).ok();
    }

    #[test]
    fn search_reports_truncation_and_skipped_files() {
        let root = temp_workspace("search-limits");
        for index in 0..=MAX_SEARCH_RESULTS {
            fs::write(root.join(format!("note-{index}.md")), "needle").unwrap();
        }
        fs::write(root.join("large.md"), vec![b'x'; MAX_SEARCH_FILE_BYTES as usize + 1]).unwrap();
        fs::write(root.join("invalid.md"), [0xff, 0xfe, 0xfd]).unwrap();
        let response = search_directory(&root, "needle", None, MAX_SEARCH_TIME_MS).unwrap();
        assert!(response.truncated);
        assert_eq!(response.truncated_reason.as_deref(), Some("result_limit"));
        assert_eq!(response.items.len(), MAX_SEARCH_RESULTS);
        assert_eq!(response.skipped, 2);
        assert_eq!(response.skipped_oversized, 1);
        assert_eq!(response.skipped_unreadable, 1);

        fs::remove_file(root.join("note-50.md")).unwrap();
        let exact_limit = search_directory(&root, "needle", None, MAX_SEARCH_TIME_MS).unwrap();
        assert!(!exact_limit.truncated);
        assert_eq!(exact_limit.items.len(), MAX_SEARCH_RESULTS);
        assert_eq!(exact_limit.skipped, 2);
        let cancelled = AtomicBool::new(true);
        let stopped = search_directory(&root, "needle", Some(&cancelled), MAX_SEARCH_TIME_MS).unwrap();
        assert!(stopped.cancelled);
        assert!(stopped.items.is_empty());
        fs::remove_dir_all(&root).ok();
    }

    #[cfg(target_os = "windows")]
    #[test]
    fn windows_special_names_cannot_escape_or_replace() {
        let root = temp_workspace("windows-names");
        let root_text = root.to_string_lossy().to_string();
        let source = create_file_core(root_text.clone(), "source.md".into(), "original".into()).unwrap();
        for name in ["C:inkstone-outside.md", "file:ads", "CON.md", "name. "] {
            assert!(create_file_core(root_text.clone(), name.into(), "outside".into()).is_err());
            assert!(create_folder_core(root_text.clone(), name.into()).is_err());
            assert!(rename_path_core(source.clone(), name.into()).is_err());
        }
        assert_eq!(fs::read_to_string(&source).unwrap(), "original");
        assert_eq!(fs::read_dir(&root).unwrap().count(), 1);
        fs::remove_dir_all(&root).ok();
    }

    #[cfg(target_os = "windows")]
    #[test]
    fn windows_case_only_rename_preserves_content() {
        let root = temp_workspace("case-rename");
        let file = create_file_core(root.to_string_lossy().to_string(), "note.md".into(), "content".into()).unwrap();
        let renamed = rename_path_core(file, "Note.md".into()).expect("case-only rename");
        assert_eq!(fs::read_to_string(renamed).unwrap(), "content");
        fs::remove_dir_all(&root).ok();
    }
}

