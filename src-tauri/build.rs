use std::env;
use std::path::PathBuf;
use std::process::Command;

fn main() {
    // Keep build.rs (and therefore the test resource) up to date for incremental runs.
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=app.manifest");
    println!("cargo:rerun-if-changed=test-manifest.rc");

    let windows_gnu = env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows")
        && env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("gnu");

    if !windows_gnu {
        tauri_build::build();
        return;
    }

    // Cargo has no unit-test-only link argument: rustc-link-arg-tests only applies
    // to explicit [[test]] targets. Link one manifest-only COFF resource to every
    // artifact and let Tauri keep ownership of its icon/version archive, without
    // embedding a second manifest in normal binaries.
    let attributes = tauri_build::Attributes::new()
        .windows_attributes(tauri_build::WindowsAttributes::new_without_app_manifest());
    tauri_build::try_build(attributes).expect("failed to run tauri-build");

    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let rc_path = manifest_dir.join("test-manifest.rc");
    let object_path = out_dir.join("test-manifest.o");
    let windres = env::var_os("WINDRES").unwrap_or_else(|| "windres".into());
    let status = Command::new(&windres)
        .current_dir(&manifest_dir)
        .arg("--input")
        .arg(&rc_path)
        .arg("--output")
        .arg(&object_path)
        .arg("--include-dir")
        .arg(&manifest_dir)
        .arg("--output-format=coff")
        .status()
        .unwrap_or_else(|error| {
            panic!("failed to run GNU windres ({windres:?}) for the test manifest: {error}")
        });
    assert!(
        status.success(),
        "GNU windres failed to compile {} (status: {status})",
        rc_path.display()
    );
    println!("cargo:rustc-link-arg={}", object_path.display());
}
