use serde::{Deserialize, Serialize};
use std::cell::Cell;
use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard, OnceLock};
use tauri::scope::fs::Event as ScopeEvent;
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

// Tauri's asset scope is shared by native dialogs, startup file arguments and
// our read-only image expansion. The scope itself cannot distinguish which
// PathAllowed event came from a user picker, so record only external events
// and suppress the synchronous events emitted by our own image allow-list.
thread_local! {
    static INTERNAL_SCOPE_UPDATE: Cell<bool> = const { Cell::new(false) };
}
static PICKER_SELECTIONS: OnceLock<Mutex<HashSet<String>>> = OnceLock::new();

fn picker_selections() -> &'static Mutex<HashSet<String>> {
    PICKER_SELECTIONS.get_or_init(|| Mutex::new(HashSet::new()))
}

/// Run an internal asset-scope expansion without mistaking it for user consent.
pub fn with_internal_scope_update<T>(update: impl FnOnce() -> T) -> T {
    INTERNAL_SCOPE_UPDATE.with(|internal| {
        let previous = internal.replace(true);
        let result = update();
        internal.set(previous);
        result
    })
}

fn record_scope_event(event: &ScopeEvent) {
    if INTERNAL_SCOPE_UPDATE.with(Cell::get) { return; }
    let ScopeEvent::PathAllowed(path) = event else { return; };
    if let Some(key) = canonical_key(path) {
        picker_selections().lock().unwrap_or_else(|error| error.into_inner()).insert(key);
    }
}

/// Install before the first runtime dialog can emit a PathAllowed event.
pub fn install_picker_selection_listener(app: &AppHandle) {
    app.asset_protocol_scope().listen(|event| record_scope_event(event));
}

pub fn is_exact_user_selection(path: &Path) -> bool {
    canonical_key(path)
        .map(|key| picker_selections().lock().unwrap_or_else(|error| error.into_inner()).contains(&key))
        .unwrap_or(false)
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

    #[test]
    fn internal_image_scopes_never_become_picker_grants() {
        let directory = tempfile::tempdir().unwrap();
        let selected = directory.path().join("selected [draft].md");
        let sibling = directory.path().join("sibling.md");
        let picked_later = directory.path().join("picked-later.md");
        fs::write(&selected, "selected").unwrap();
        fs::write(&sibling, "sibling").unwrap();
        fs::write(&picked_later, "later").unwrap();

        record_scope_event(&ScopeEvent::PathAllowed(selected.clone()));
        assert!(is_exact_user_selection(&selected));
        assert!(!is_exact_user_selection(directory.path()));
        assert!(!is_exact_user_selection(&sibling));

        // read_text_file expands the parent and its children for images only.
        with_internal_scope_update(|| {
            assert!(INTERNAL_SCOPE_UPDATE.with(Cell::get));
            for path in [directory.path(), sibling.as_path()] {
                record_scope_event(&ScopeEvent::PathAllowed(path.to_path_buf()));
            }
        });
        assert!(!INTERNAL_SCOPE_UPDATE.with(Cell::get));
        assert!(!is_exact_user_selection(directory.path()));
        assert!(!is_exact_user_selection(&sibling));

        // A later native pick is an external event and is accepted explicitly.
        record_scope_event(&ScopeEvent::PathAllowed(sibling.clone()));
        assert!(is_exact_user_selection(&sibling));
        assert!(!is_exact_user_selection(&picked_later));
    }
}

