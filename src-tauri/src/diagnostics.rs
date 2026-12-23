use serde::Serialize;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::{AppHandle, Manager};

const MAX_LOG_BYTES: u64 = 512 * 1024;
const MAX_DETAIL_CHARS: usize = 512;
static DIAGNOSTIC_LOCK: Mutex<()> = Mutex::new(());

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DiagnosticsInfo {
    pub directory: String,
    pub current_log: String,
    pub rotated_log: String,
    pub bytes: u64,
}

fn now_ms() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or(0)
}

fn log_directory(app: &AppHandle) -> Result<PathBuf, String> {
    if let Ok(directory) = app.path().app_log_dir() {
        return Ok(directory);
    }
    app.path()
        .app_data_dir()
        .map(|directory| directory.join("logs"))
        .map_err(|error| format!("无法确定日志目录: {error}"))
}

fn clean_token(value: &str, max_chars: usize) -> String {
    value
        .chars()
        .filter(|character| !character.is_control())
        .map(|character| {
            if character.is_ascii_alphanumeric() || matches!(character, '_' | '-' | '.') {
                character
            } else {
                '_'
            }
        })
        .take(max_chars)
        .collect()
}

fn clean_detail(value: Option<&str>) -> String {
    let Some(value) = value else { return String::new(); };
    // Never persist document text, tokens or user paths in diagnostic logs.
    if value.contains(":\\") || value.contains(":/") || value.contains("\\\\") {
        return "[path-redacted]".into();
    }
    value
        .chars()
        .map(|character| if character.is_control() { ' ' } else { character })
        .take(MAX_DETAIL_CHARS)
        .collect()
}

fn rotate_if_needed(directory: &Path) -> Result<PathBuf, String> {
    fs::create_dir_all(directory).map_err(|error| format!("无法创建日志目录: {error}"))?;
    let current = directory.join("inkstone.log");
    let rotated = directory.join("inkstone.old.log");
    let size = fs::metadata(&current).map(|metadata| metadata.len()).unwrap_or(0);
    if size >= MAX_LOG_BYTES {
        if rotated.exists() {
            fs::remove_file(&rotated).map_err(|error| format!("无法轮转旧日志: {error}"))?;
        }
        if current.exists() {
            fs::rename(&current, &rotated).map_err(|error| format!("无法轮转日志: {error}"))?;
        }
    }
    Ok(current)
}

pub fn log_event(app: &AppHandle, level: &str, event: &str, detail: Option<&str>) -> Result<(), String> {
    let _guard = DIAGNOSTIC_LOCK.lock().unwrap_or_else(|error| error.into_inner());
    let normalized_level = match level.to_ascii_lowercase().as_str() {
        "error" => "ERROR",
        "warn" | "warning" => "WARN",
        _ => "INFO",
    };
    let event = clean_token(event, 64);
    if event.is_empty() {
        return Err("诊断事件名不能为空。".into());
    }
    let detail = clean_detail(detail);
    let directory = log_directory(app)?;
    let current = rotate_if_needed(&directory)?;
    let mut line = format!("ts={} level={} event={}", now_ms(), normalized_level, event);
    if !detail.is_empty() {
        line.push_str(" detail=");
        line.push_str(&detail.replace(' ', "_"));
    }
    line.push('\n');
    if line.len() as u64 > MAX_LOG_BYTES {
        return Err("单条诊断记录过大。".into());
    }
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&current)
        .map_err(|error| format!("无法写入诊断日志: {error}"))?;
    file.write_all(line.as_bytes())
        .and_then(|_| file.sync_data())
        .map_err(|error| format!("无法写入诊断日志: {error}"))
}

#[tauri::command(async)]
pub fn log_diagnostic(app: AppHandle, level: String, event: String, detail: Option<String>) -> Result<(), String> {
    log_event(&app, &level, &event, detail.as_deref())
}

#[tauri::command(async)]
pub fn diagnostics_info(app: AppHandle) -> Result<DiagnosticsInfo, String> {
    let directory = log_directory(&app)?;
    let current = directory.join("inkstone.log");
    let rotated = directory.join("inkstone.old.log");
    let bytes = fs::metadata(&current).map(|metadata| metadata.len()).unwrap_or(0)
        + fs::metadata(&rotated).map(|metadata| metadata.len()).unwrap_or(0);
    Ok(DiagnosticsInfo {
        directory: directory.to_string_lossy().to_string(),
        current_log: current.to_string_lossy().to_string(),
        rotated_log: rotated.to_string_lossy().to_string(),
        bytes,
    })
}

/// Export only the two bounded log files. Caller chooses the destination via
/// the save dialog; no document content is read by this command.
#[tauri::command(async)]
pub fn export_diagnostics(app: AppHandle, store: tauri::State<'_, crate::grants::GrantStore>, destination: String) -> Result<String, String> {
    crate::authorize_path(&store, Path::new(&destination))?;
    let _guard = DIAGNOSTIC_LOCK.lock().unwrap_or_else(|error| error.into_inner());
    let directory = log_directory(&app)?;
    let mut output = Vec::new();
    output.extend_from_slice(format!("Inkstone diagnostics\nversion={}\n", env!("CARGO_PKG_VERSION")).as_bytes());
    for name in ["inkstone.old.log", "inkstone.log"] {
        let path = directory.join(name);
        if let Ok(bytes) = fs::read(&path) {
            output.extend_from_slice(format!("--- {name} ---\n").as_bytes());
            output.extend_from_slice(&bytes);
            if !bytes.ends_with(b"\n") {
                output.push(b'\n');
            }
        }
    }
    let target = PathBuf::from(destination);
    crate::file_io::atomic_write(&target, &output)?;
    Ok(target.to_string_lossy().to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tokens_and_details_are_sanitized() {
        assert_eq!(clean_token("save failed!\nnext", 64), "save_failed_next");
        assert_eq!(clean_detail(Some("C:\\Users\\alice\\note.md")), "[path-redacted]");
        assert_eq!(clean_detail(Some("io_error")), "io_error");
        assert!(clean_detail(Some(&"x".repeat(2000))).chars().count() <= MAX_DETAIL_CHARS);
    }
}
