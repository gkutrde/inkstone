use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};
use tauri::{AppHandle, Manager};

const MAX_WORKSPACE_GRANTS: usize = 32;
const MAX_FILE_GRANTS: usize = 200;

#[derive(Clone, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct PersistedGrants {
    workspaces: Vec<String>,
    files: Vec<String>,
}

pub struct GrantStore {
    inner: Mutex<PersistedGrants>,
    manifest: PathBuf,
}

impl GrantStore {
    pub fn load(app: &AppHandle) -> Result<Self, String> {
        let directory = app
            .path()
            .app_data_dir()
            .map_err(|error| format!("无法确定授权目录: {error}"))?;
        let manifest = directory.join("grants.json");
        let mut grants = fs::read(&manifest)
            .ok()
            .and_then(|bytes| serde_json::from_slice::<PersistedGrants>(&bytes).ok())
            .unwrap_or_default();
        grants.workspaces.retain(|item| is_valid_key(item));
        grants.files.retain(|item| is_valid_key(item));
        Ok(Self { inner: Mutex::new(grants), manifest })
    }

    fn lock(&self) -> MutexGuard<'_, PersistedGrants> {
        self.inner.lock().unwrap_or_else(|error| error.into_inner())
    }

    fn persist(&self, grants: &PersistedGrants) {
        if let Ok(bytes) = serde_json::to_vec(grants) {
            let _ = crate::file_io::atomic_write(&self.manifest, &bytes);
        }
    }

    pub fn allows_existing(&self, path: &Path) -> bool {
        let Some(key) = canonical_key(path) else { return false; };
        let grants = self.lock();
        grants.workspaces.iter().any(|root| is_under(&key, root))
            || grants.files.iter().any(|file| file == &key)
    }

    pub fn allows_under_workspace(&self, path: &Path) -> bool {
        let Some(key) = canonical_key(path) else { return false; };
        self.lock().workspaces.iter().any(|root| is_under(&key, root))
    }

    pub fn record_workspace(&self, path: &Path) -> Result<(), String> {
        let Some(key) = canonical_key(path) else { return Err("无法规范化工作区路径。".into()); };
        let mut grants = self.lock();
        if !grants.workspaces.iter().any(|item| item == &key) {
            grants.workspaces.push(key);
            while grants.workspaces.len() > MAX_WORKSPACE_GRANTS {
                grants.workspaces.remove(0);
            }
            self.persist(&grants);
        }
        Ok(())
    }

    pub fn record_file(&self, path: &Path) -> Result<(), String> {
        let Some(key) = canonical_key(path) else { return Err("无法规范化文件路径。".into()); };
        let mut grants = self.lock();
        if !grants.files.iter().any(|item| item == &key) {
            grants.files.push(key);
            while grants.files.len() > MAX_FILE_GRANTS {
                grants.files.remove(0);
            }
            self.persist(&grants);
        }
        Ok(())
    }
}

fn is_valid_key(value: &str) -> bool {
    !value.is_empty() && value.len() <= 1024 && !value.contains('\0') && !value.chars().any(char::is_control)
}

fn canonical_key(path: &Path) -> Option<String> {
    let canonical = if let Ok(existing) = fs::canonicalize(path) {
        existing
    } else {
        let parent = path.parent()?;
        let name = path.file_name()?;
        fs::canonicalize(parent).ok()?.join(name)
    };
    let value = canonical.to_string_lossy().replace('\\', "/");
    #[cfg(target_os = "windows")]
    let value = value.to_lowercase();
    Some(value.trim_end_matches('/').to_string())
}

fn is_under(key: &str, root: &str) -> bool {
    key == root || key.strip_prefix(root).map(|rest| rest.starts_with('/')).unwrap_or(false)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn path_prefix_checks_do_not_match_siblings() {
        let root = "/tmp/notes";
        assert!(is_under("/tmp/notes/a.md", root));
        assert!(is_under("/tmp/notes/sub/a.md", root));
        assert!(!is_under("/tmp/notes-other/a.md", root));
    }
}

