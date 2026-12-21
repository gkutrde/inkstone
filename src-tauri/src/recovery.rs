use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::{AppHandle, Manager};

const RECOVERY_SCHEMA_VERSION: u32 = 1;
const MAX_RECOVERY_SNAPSHOTS: usize = 50;
const MAX_RECOVERY_CONTENT_BYTES: usize = 64 * 1024 * 1024;

static RECOVERY_IO_LOCK: Mutex<()> = Mutex::new(());

fn recovery_guard() -> MutexGuard<'static, ()> {
    RECOVERY_IO_LOCK
        .lock()
        .unwrap_or_else(|error| error.into_inner())
}

fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis() as u64)
        .unwrap_or(0)
}

fn sha256_hex(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

fn recovery_directory(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|directory| directory.join("recovery"))
        .map_err(|error| format!("无法确定恢复仓目录: {error}"))
}

fn snapshot_file(directory: &Path, tab_id: &str) -> PathBuf {
    directory.join(format!("{}.json", sha256_hex(tab_id.as_bytes())))
}

fn validate_snapshot(snapshot: &RecoveryInput) -> Result<(), String> {
    if snapshot.tab_id.is_empty() || snapshot.tab_id.len() > 160 {
        return Err("恢复快照的标签标识无效。".into());
    }
    if snapshot.name.trim().is_empty() || snapshot.name.len() > 512 {
        return Err("恢复快照的文稿名称无效。".into());
    }
    if snapshot.mode != "rich" && snapshot.mode != "source" {
        return Err("恢复快照的编辑模式无效。".into());
    }
    if snapshot.content.len() > MAX_RECOVERY_CONTENT_BYTES {
        return Err("恢复快照超过 64 MiB，无法保存。".into());
    }
    if snapshot.name.chars().any(|character| character.is_control()) {
        return Err("恢复快照的文稿名称包含控制字符。".into());
    }
    Ok(())
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RecoveryInput {
    pub tab_id: String,
    pub name: String,
    pub content: String,
    pub mode: String,
    pub source_path: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RecoverySnapshot {
    pub schema_version: u32,
    pub tab_id: String,
    pub name: String,
    pub content: String,
    pub mode: String,
    pub source_path: Option<String>,
    pub updated_at_ms: u64,
    pub checksum: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RecoveryMeta {
    pub tab_id: String,
    pub updated_at_ms: u64,
    pub checksum: String,
    pub bytes: u64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RecoveryList {
    pub snapshots: Vec<RecoverySnapshot>,
    pub skipped: usize,
    pub directory: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RecoveryInfo {
    pub directory: String,
    pub count: usize,
    pub bytes: u64,
}

fn read_snapshot(path: &Path) -> Result<RecoverySnapshot, String> {
    let bytes = fs::read(path).map_err(|error| error.to_string())?;
    let parsed: RecoverySnapshot = serde_json::from_slice(&bytes).map_err(|error| error.to_string())?;
    if parsed.schema_version != RECOVERY_SCHEMA_VERSION {
        return Err("unsupported recovery schema".into());
    }
    if parsed.tab_id.is_empty() || parsed.content.len() > MAX_RECOVERY_CONTENT_BYTES {
        return Err("invalid recovery bounds".into());
    }
    if sha256_hex(parsed.content.as_bytes()) != parsed.checksum {
        return Err("recovery checksum mismatch".into());
    }
    Ok(parsed)
}

/// Atomically persist one unnamed-draft snapshot. The checksum is calculated
/// over the document text, so a torn/edited recovery file is never restored.
#[tauri::command(async)]
pub fn save_recovery_snapshot(app: AppHandle, snapshot: RecoveryInput) -> Result<RecoveryMeta, String> {
    validate_snapshot(&snapshot)?;
    let _guard = recovery_guard();
    let directory = recovery_directory(&app)?;
    fs::create_dir_all(&directory).map_err(|error| format!("无法创建恢复仓: {error}"))?;
    let target = snapshot_file(&directory, &snapshot.tab_id);
    if !target.exists() {
        let existing = fs::read_dir(&directory)
            .map_err(|error| format!("无法读取恢复仓: {error}"))?
            .filter_map(Result::ok)
            .filter(|entry| entry.path().extension().and_then(|value| value.to_str()) == Some("json"))
            .count();
        if existing >= MAX_RECOVERY_SNAPSHOTS {
            return Err("本机草稿已达到 50 份上限，请先保存或关闭一部分草稿。".into());
        }
    }
    let checksum = sha256_hex(snapshot.content.as_bytes());
    let record = RecoverySnapshot {
        schema_version: RECOVERY_SCHEMA_VERSION,
        tab_id: snapshot.tab_id,
        name: snapshot.name.trim().chars().take(200).collect(),
        content: snapshot.content,
        mode: snapshot.mode,
        source_path: snapshot.source_path,
        updated_at_ms: now_ms(),
        checksum: checksum.clone(),
    };
    let bytes = serde_json::to_vec(&record).map_err(|error| format!("无法编码恢复快照: {error}"))?;
    crate::file_io::atomic_write(&target, &bytes)?;
    Ok(RecoveryMeta {
        tab_id: record.tab_id,
        updated_at_ms: record.updated_at_ms,
        checksum,
        bytes: bytes.len() as u64,
    })
}

/// Restore list is sorted newest first. Corrupt files are skipped and counted,
/// never allowed to block recovery of the remaining drafts.
#[tauri::command(async)]
pub fn list_recovery_snapshots(app: AppHandle) -> Result<RecoveryList, String> {
    let _guard = recovery_guard();
    let directory = recovery_directory(&app)?;
    let mut snapshots = Vec::new();
    let mut skipped = 0usize;
    if directory.is_dir() {
        for entry in fs::read_dir(&directory)
            .map_err(|error| format!("无法读取恢复仓: {error}"))?
            .filter_map(Result::ok)
        {
            let path = entry.path();
            if !path.is_file() || path.extension().and_then(|value| value.to_str()) != Some("json") {
                continue;
            }
            match read_snapshot(&path) {
                Ok(snapshot) => snapshots.push(snapshot),
                Err(_) => skipped += 1,
            }
        }
    }
    snapshots.sort_by(|left, right| right.updated_at_ms.cmp(&left.updated_at_ms));
    snapshots.truncate(MAX_RECOVERY_SNAPSHOTS);
    Ok(RecoveryList {
        snapshots,
        skipped,
        directory: directory.to_string_lossy().to_string(),
    })
}

/// Remove snapshots for tabs that are no longer unsaved unnamed drafts.
/// Only hash-named `.json` files owned by this directory are considered.
#[tauri::command(async)]
pub fn prune_recovery_snapshots(app: AppHandle, active_tab_ids: Vec<String>) -> Result<usize, String> {
    let _guard = recovery_guard();
    let directory = recovery_directory(&app)?;
    if !directory.is_dir() {
        return Ok(0);
    }
    let active: std::collections::HashSet<String> = active_tab_ids
        .iter()
        .map(|id| format!("{}.json", sha256_hex(id.as_bytes())))
        .collect();
    let mut removed = 0usize;
    for entry in fs::read_dir(&directory)
        .map_err(|error| format!("无法读取恢复仓: {error}"))?
        .filter_map(Result::ok)
    {
        let path = entry.path();
        let Some(name) = path.file_name().and_then(|value| value.to_str()) else {
            continue;
        };
        if path.is_file()
            && path.extension().and_then(|value| value.to_str()) == Some("json")
            && !active.contains(name)
        {
            fs::remove_file(&path).map_err(|error| format!("无法清理过期恢复快照: {error}"))?;
            removed += 1;
        }
    }
    Ok(removed)
}

#[tauri::command(async)]
pub fn recovery_info(app: AppHandle) -> Result<RecoveryInfo, String> {
    let directory = recovery_directory(&app)?;
    let mut count = 0usize;
    let mut bytes = 0u64;
    if directory.is_dir() {
        for entry in fs::read_dir(&directory)
            .map_err(|error| format!("无法读取恢复仓: {error}"))?
            .filter_map(Result::ok)
        {
            let path = entry.path();
            if path.is_file() && path.extension().and_then(|value| value.to_str()) == Some("json") {
                count += 1;
                bytes = bytes.saturating_add(entry.metadata().map(|metadata| metadata.len()).unwrap_or(0));
            }
        }
    }
    Ok(RecoveryInfo {
        directory: directory.to_string_lossy().to_string(),
        count,
        bytes,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checksum_detects_tampering_and_roundtrips() {
        let directory = tempfile::tempdir().unwrap();
        let id = "tab-one";
        let content = "未命名草稿\n第二行";
        let record = RecoverySnapshot {
            schema_version: 1,
            tab_id: id.into(),
            name: "未命名".into(),
            content: content.into(),
            mode: "rich".into(),
            source_path: None,
            updated_at_ms: 42,
            checksum: sha256_hex(content.as_bytes()),
        };
        let path = snapshot_file(directory.path(), id);
        crate::file_io::atomic_write(&path, &serde_json::to_vec(&record).unwrap()).unwrap();
        let read = read_snapshot(&path).unwrap();
        assert_eq!(read.content, content);

        let mut tampered = record.clone();
        tampered.content.push('!');
        crate::file_io::atomic_write(&path, &serde_json::to_vec(&tampered).unwrap()).unwrap();
        assert!(read_snapshot(&path).is_err());
    }

    #[test]
    fn snapshot_file_names_are_stable_and_path_safe() {
        let directory = tempfile::tempdir().unwrap();
        let name = snapshot_file(directory.path(), "../..\\unsafe/id");
        assert_eq!(name.parent().unwrap(), directory.path());
        assert_eq!(name.extension().and_then(|value| value.to_str()), Some("json"));
        assert_eq!(name, snapshot_file(directory.path(), "../..\\unsafe/id"));
    }
}
