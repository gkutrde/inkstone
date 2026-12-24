//! Local Storage Access Framework bridge used by Inkstone on Android.

use serde::Deserialize;
#[cfg(not(target_os = "android"))]
use std::marker::PhantomData;
use tauri::{
    plugin::{Builder, TauriPlugin},
    AppHandle, Manager, Runtime,
};
#[cfg(target_os = "android")]
use tauri::plugin::PluginHandle;

#[cfg(not(target_os = "android"))]
const UNSUPPORTED: &str = "该功能仅 Android 平台支持";

/// A user-picked document staged by the Android plugin inside the app cache.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PickedFile {
    pub name: String,
    pub temp_path: String,
}

/// Managed state holding the Android plugin handle. The desktop build still
/// manages an inert value so plugin initialization is identical everywhere.
pub struct Saf<R: Runtime> {
    #[cfg(target_os = "android")]
    mobile: PluginHandle<R>,
    #[cfg(not(target_os = "android"))]
    _runtime: PhantomData<fn() -> R>,
}

/// Initialize the local plugin on every platform. Tauri's plugin build helper
/// links the Android library project when compiling the mobile application.
pub fn init<R: Runtime>() -> TauriPlugin<R> {
    Builder::new("inkstone-saf")
        .setup(|app, api| {
            #[cfg(target_os = "android")]
            {
                let mobile = api.register_android_plugin("app.tauri.inkstone_saf", "SafPlugin")?;
                app.manage(Saf::<R> { mobile });
            }
            #[cfg(not(target_os = "android"))]
            {
                let _ = &api;
                app.manage(Saf::<R> {
                    _runtime: PhantomData,
                });
            }
            Ok(())
        })
        .build()
}

/// Open the Android document picker and return the files it successfully
/// copied to the app cache. This function only marshals the request/response.
pub async fn pick_markdown<R: Runtime>(app: &AppHandle<R>) -> Result<Vec<PickedFile>, String> {
    #[cfg(not(target_os = "android"))]
    {
        let _ = app;
        Err(UNSUPPORTED.into())
    }
    #[cfg(target_os = "android")]
    {
        #[derive(Deserialize)]
        struct PickResponse {
            files: Vec<PickedFile>,
        }

        let handle = &app.state::<Saf<R>>().mobile;
        let response = handle
            .run_mobile_plugin::<PickResponse>("pickMarkdown", serde_json::json!({}))
            .map_err(|error| format!("无法调用 Android 文件选择器: {error}"))?;
        Ok(response.files)
    }
}

/// Ask Android to create a document and copy the staged export bytes into it.
/// Ok(None) means the user cancelled; the plugin owns removal of the cache file.
pub async fn write_document<R: Runtime>(
    app: &AppHandle<R>,
    default_name: String,
    mime_type: String,
    export_temp_path: String,
) -> Result<Option<String>, String> {
    #[cfg(not(target_os = "android"))]
    {
        let _ = (app, default_name, mime_type, export_temp_path);
        Err(UNSUPPORTED.into())
    }
    #[cfg(target_os = "android")]
    {
        #[derive(Deserialize)]
        struct WriteResponse {
            uri: Option<String>,
        }

        let handle = &app.state::<Saf<R>>().mobile;
        let response = handle
            .run_mobile_plugin::<WriteResponse>(
                "writeDocument",
                serde_json::json!({
                    "defaultName": default_name,
                    "mimeType": mime_type,
                    "exportTempPath": export_temp_path,
                }),
            )
            .map_err(|error| format!("无法调用 Android 文档保存器: {error}"))?;
        Ok(response.uri)
    }
}
