use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::{AppHandle, Manager};

const MAX_BACKUP_RETENTION: usize = 100;
const MAX_BACKUP_BYTES: u64 = 64 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct BackupPolicy {
    pub enabled: bool,
    pub retention: usize,
    pub interval_secs: u64,
}

impl Default for BackupPolicy {
    fn default() -> Self {
        Self { enabled: false, retention: 10, interval_secs: 120 }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BackupInfo {
    pub directory: String,
    pub count: usize,
    pub bytes: u64,
}

fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis() as u64)
        .unwrap_or(0)
}

fn backup_root(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|directory| directory.join("backups"))
        .map_err(|error| format!("无法确定备份目录: {error}"))
}

fn document_key(path: &Path) -> String {
    let canonical = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
    let normalized = canonical.to_string_lossy().replace('\\', "/").to_lowercase();
    hex::encode(&Sha256::digest(normalized.as_bytes())[..8])
}

fn safe_file_name(path: &Path) -> String {
    let source = path
        .file_name()
        .and_then(|value| value.to_str())
        .unwrap_or("document.md");
    let mut result: String = source
        .chars()
        .map(|character| {
            if character.is_alphanumeric() || matches!(character, '.' | '-' | '_') {
                character
            } else {
                '-'
            }
        })
        .take(96)
        .collect();
    if result.trim_matches('.').is_empty() {
        result = "document.md".into();
    }
    result
}

fn backup_files(directory: &Path) -> Vec<PathBuf> {
    let Ok(entries) = fs::read_dir(directory) else { return Vec::new(); };
    let mut files: Vec<PathBuf> = entries
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .filter(|path| path.is_file())
        .collect();
    // File names start with the zero-padded UTC millisecond stamp.
    files.sort_by(|left, right| right.file_name().cmp(&left.file_name()));
    files
}

fn timestamp_of(path: &Path) -> Option<u64> {
    path.file_name()
        .and_then(|name| name.to_str())
        .and_then(|name| name.split('-').next())
        .and_then(|value| value.parse::<u64>().ok())
}

/// Copy the current on-disk version into the app-owned backup store before a
/// successful replacement. A failure here is returned to the caller as a
/// diagnostic warning; the save itself must not be blocked by backup pressure.
pub fn backup_before_overwrite(
    app: &AppHandle,
    path: &Path,
    replacement: &[u8],
    policy: BackupPolicy,
) -> Result<Option<PathBuf>, String> {
    if !policy.enabled {
        return Ok(None);
    }
    let metadata = fs::metadata(path).map_err(|error| format!("无法读取待备份文件信息: {error}"))?;
    if !metadata.is_file() || metadata.len() > MAX_BACKUP_BYTES {
        return Ok(None);
    }
    let original = fs::read(path).map_err(|error| format!("无法读取待备份文件: {error}"))?;
    if original == replacement {
        return Ok(None);
    }
    let retention = policy.retention.clamp(1, MAX_BACKUP_RETENTION);
    let interval_ms = policy.interval_secs.min(7 * 24 * 3600).saturating_mul(1000);
    let root = backup_root(app)?;
    let directory = root.join(document_key(path));
    fs::create_dir_all(&directory).map_err(|error| format!("无法创建备份目录: {error}"))?;

    let now = now_ms();
    let existing = backup_files(&directory);
    if interval_ms > 0 {
        if let Some(latest) = existing.iter().filter_map(|item| timestamp_of(item)).max() {
            if now.saturating_sub(latest) < interval_ms {
                return Ok(None);
            }
        }
    }

    let safe_name = safe_file_name(path);
    let mut target = directory.join(format!("{now:013}-{safe_name}"));
    let mut serial = 1u32;
    while target.exists() && serial < 1000 {
        target = directory.join(format!("{now:013}-{serial:03}-{safe_name}"));
        serial += 1;
    }
    crate::file_io::atomic_write(&target, &original)?;

    let mut after = backup_files(&directory);
    if after.len() > retention {
        for stale in after.drain(retention..) {
            let _ = fs::remove_file(stale);
        }
    }
    Ok(Some(target))
}

pub fn backup_info(app: &AppHandle) -> Result<BackupInfo, String> {
    let directory = backup_root(app)?;
    let mut count = 0usize;
    let mut bytes = 0u64;
    if directory.is_dir() {
        for entry in fs::read_dir(&directory)
            .map_err(|error| format!("无法读取备份目录: {error}"))?
            .filter_map(Result::ok)
        {
            let path = entry.path();
            if path.is_dir() {
                for file in backup_files(&path) {
                    count += 1;
                    bytes = bytes.saturating_add(fs::metadata(&file).map(|value| value.len()).unwrap_or(0));
                }
            }
        }
    }
    Ok(BackupInfo { directory: directory.to_string_lossy().to_string(), count, bytes })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backup_key_is_path_specific_and_filename_is_sanitized() {
        let directory = tempfile::tempdir().unwrap();
        let first = directory.path().join("a.md");
        let second = directory.path().join("b.md");
        fs::write(&first, b"a").unwrap();
        fs::write(&second, b"b").unwrap();
        assert_ne!(document_key(&first), document_key(&second));
        assert_eq!(document_key(&first), document_key(&first));
        assert!(!safe_file_name(Path::new("x/../bad:name?.md")).contains(['/', ':', '?']));
    }

    #[test]
    fn timestamp_parser_reads_backup_names_only() {
        assert_eq!(timestamp_of(Path::new("0000000000042-note.md")), Some(42));
        assert_eq!(timestamp_of(Path::new("manual.txt")), None);
    }
}
