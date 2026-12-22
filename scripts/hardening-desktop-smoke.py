from __future__ import annotations
import ctypes, ctypes.wintypes as wt, json, os, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "src-tauri" / "target" / "release" / "inkstone.exe"
OUT = ROOT.parent / "analysis" / "hardening-features"
OUT.mkdir(parents=True, exist_ok=True)
checks = {}
def check(name, passed, actual=None):
    checks[name] = {"passed": bool(passed), "actual": actual}
    print(("PASS" if passed else "FAIL"), name, "" if passed else str(actual)[:260], flush=True)

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def wait_endpoint(endpoint, proc):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"desktop exited early {proc.returncode}")
        try:
            with urllib.request.urlopen(endpoint + "/json/version", timeout=1) as response:
                json.load(response); return
        except OSError:
            time.sleep(.2)
    raise RuntimeError("WebView2 remote endpoint timeout")

def launch(profile, args):
    port = int(os.environ.get("INKSTONE_SMOKE_PORT", "0")) or free_port()
    endpoint = f"http://127.0.0.1:{port}"
    env = dict(os.environ, WEBVIEW2_USER_DATA_FOLDER=str(profile),
               INKSTONE_CDP_PORT=str(port),
               WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-port={port} --remote-debugging-address=127.0.0.1")
    proc = subprocess.Popen([str(EXE), *args], cwd=str(EXE.parent), env=env)
    wait_endpoint(endpoint, proc)
    return proc, endpoint

def connect(endpoint):
    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(endpoint)
    ctx = browser.contexts[0]
    page = ctx.pages[0] if ctx.pages else ctx.wait_for_event("page", timeout=15000)
    return pw, browser, page

def stop(proc):
    if proc.poll() is None:
        subprocess.run(["taskkill.exe", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        try: proc.wait(timeout=8)
        except subprocess.TimeoutExpired: pass

# Snapshot the few app-owned files this smoke test touches; never recursive-delete.
roaming = Path(os.environ["APPDATA"]) / "com.inkstone.editor"
local = Path(os.environ["LOCALAPPDATA"]) / "com.inkstone.editor"
possible = [roaming / "grants.json", roaming / "recovery" / "__none__", local / "logs" / "inkstone.log", local / "logs" / "inkstone.old.log"]
backup = {p: (p.read_bytes() if p.exists() and p.is_file() else None) for p in possible}
preexisting_backup_files = {p.resolve() for p in (roaming / "backups").rglob("*") if p.is_file()} if (roaming / "backups").is_dir() else set()
preexisting_recovery_files = {p.resolve() for p in (roaming / "recovery").glob("*.json")} if (roaming / "recovery").is_dir() else set()
tmp = Path(tempfile.mkdtemp(prefix="inkstone-desktop-hardening-"))
fixture = tmp / "native-hardening.md"
fixture.write_text("# Native hardening smoke\n\n原始正文。\n", encoding="utf-8")
profile1 = tmp / "webview1"; profile2 = tmp / "webview2"
proc = None
pw = None
try:
    proc, endpoint = launch(profile1, [str(fixture)])
    pw, browser, page = connect(endpoint)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    headers = {}
    page.on("response", lambda resp: headers.update({k.lower(): v for k, v in resp.headers.items()}) if "tauri.localhost" in resp.url else None)
    page.wait_for_selector("#root", timeout=15000)
    page.wait_for_selector(".milkdown .ProseMirror", timeout=30000)
    body = page.locator(".milkdown .ProseMirror").inner_text()
    check("desktop_opens_os_supplied_file", "Native hardening smoke" in body, body[:100])
    csp_test = page.evaluate("""() => new Promise(resolve => { window.__inkInlineRan = false; let settled=false; const done=(violation)=>{if(settled)return; settled=true; resolve({ran: window.__inkInlineRan, violation});}; document.addEventListener('securitypolicyviolation', e => done(e.violatedDirective), {once:true}); const s=document.createElement('script'); s.textContent='window.__inkInlineRan=true'; document.body.appendChild(s); setTimeout(()=>done(null), 350); })""")
    check("csp_blocks_inline_script", csp_test.get("ran") is False and bool(csp_test.get("violation")), csp_test)
    denied = page.evaluate("""async () => { try { await window.__TAURI_INTERNALS__.invoke('read_text_file', {path: 'C:/Windows/win.ini'}); return 'ALLOWED'; } catch (e) { return String(e); } }""")
    check("grant_denies_ungranted_file", denied.startswith("ACCESS_DENIED"), denied[:140])

    # Save through the real Rust command: startup argv grant must cover this file.
    page.locator(".mode-switch button").nth(1).click()
    page.wait_for_selector(".source-editor-shell .cm-content", timeout=15000)
    editor = page.locator(".source-editor-shell .cm-content")
    editor.click(); page.keyboard.press("Control+End"); page.keyboard.press("Enter"); page.keyboard.insert_text("VERIFIED_NATIVE_DESKTOP_WRITE")
    page.keyboard.press("Control+s")
    deadline = time.monotonic() + 10
    while "VERIFIED_NATIVE_DESKTOP_WRITE" not in fixture.read_text(encoding="utf-8"):
        if time.monotonic() > deadline: break
        time.sleep(.15)
    check("granted_desktop_save_reaches_disk", "VERIFIED_NATIVE_DESKTOP_WRITE" in fixture.read_text(encoding="utf-8"), fixture.read_text(encoding="utf-8")[-100:])
    backup_info = page.evaluate("async () => await window.__TAURI_INTERNALS__.invoke('storage_info')")
    check("overwrite_creates_local_backup", backup_info["backups"]["count"] >= 1, backup_info["backups"])

    # Create an unnamed draft and wait for the debounced Rust recovery write.
    page.keyboard.press("Control+n")
    page.wait_for_timeout(500)
    page.keyboard.insert_text("恢复仓端到端验证草稿 2026")
    page.wait_for_timeout(1800)
    info = page.evaluate("async () => await window.__TAURI_INTERNALS__.invoke('storage_info')")
    check("desktop_uses_rust_recovery_store", info["recovery"]["count"] >= 1 and info["recovery"]["directory"].lower().endswith("recovery"), info["recovery"])
    recovery_dir = Path(info["recovery"]["directory"])
    snapshots = list(recovery_dir.glob("*.json")) if recovery_dir.exists() else []
    check("recovery_snapshot_is_checksummed_json", len(snapshots) >= 1 and '"checksum"' in snapshots[0].read_text(encoding="utf-8"), [p.name for p in snapshots])
    check("desktop_no_page_errors", not errors, errors)
    (OUT / "native-storage-info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    browser.close(); pw.stop(); pw = None
    stop(proc); proc = None

    # Relaunch with a fresh WebView profile: recovery must come from Rust, not localStorage.
    proc, endpoint2 = launch(profile2, [])
    pw, browser, page = connect(endpoint2)
    csp_headers = {}
    page.on("response", lambda resp: csp_headers.update({k.lower(): v for k, v in resp.headers.items()}) if "tauri.localhost" in resp.url else None)
    page.reload(wait_until="networkidle")
    page.wait_for_selector("#root", timeout=15000)
    page.wait_for_selector(".tab-item", timeout=20000)
    page.wait_for_timeout(900)
    meta = page.locator('meta[http-equiv="Content-Security-Policy"]').first
    csp_meta = meta.get_attribute("content", timeout=2000) if meta.count() else ""
    csp = csp_headers.get("content-security-policy", "") or csp_meta
    check("prod_csp_header_or_meta_present", "script-src 'self'" in csp and "asset: http://asset.localhost" in csp and "default-src 'self'" in csp, {"header": csp_headers.get("content-security-policy", "")[:180], "meta": csp_meta[:120]})
    tabs = page.locator(".tab-item").all_inner_texts()
    editor_text = page.locator(".milkdown .ProseMirror").inner_text() if page.locator(".milkdown .ProseMirror").count() else ""
    check("recovery_survives_new_webview_profile", any("未命名" in t or "恢复" in t for t in tabs) or "恢复仓端到端验证草稿" in editor_text, {"tabs": tabs, "text": editor_text[:120]})
    # Remove only snapshots created by this isolated smoke run.
    if not preexisting_recovery_files:
        page.evaluate("async () => await window.__TAURI_INTERNALS__.invoke('prune_recovery_snapshots', {activeTabIds: []})")
    page.wait_for_timeout(300)
    browser.close(); pw.stop(); pw = None
    stop(proc); proc = None
finally:
    if pw is not None:
        try: pw.stop()
        except Exception: pass
    if proc is not None: stop(proc)
    # Restore only the specific app-owned files that existed before the smoke test.
    for path, content in backup.items():
        if path.name == "__none__": continue
        try:
            if content is None:
                if path.exists() and path.is_file(): path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
        except OSError:
            pass
    if (roaming / "backups").is_dir():
        for p in sorted([p for p in (roaming / "backups").rglob("*") if p.is_file() and p.resolve() not in preexisting_backup_files], key=lambda x: len(x.parts), reverse=True):
            try:
                if "native-hardening" in p.name: p.unlink()
            except OSError: pass
        for d in sorted([d for d in (roaming / "backups").rglob("*") if d.is_dir()], key=lambda x: len(x.parts), reverse=True):
            try: d.rmdir()
            except OSError: pass
        try: (roaming / "backups").rmdir()
        except OSError: pass

report = {"checks": checks, "passed": sum(1 for v in checks.values() if v["passed"]), "total": len(checks)}
(OUT / "desktop-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
for name, value in checks.items():
    print(("PASS" if value["passed"] else "FAIL"), name, "" if value["passed"] else str(value["actual"])[:350])
print("TOTAL", report["passed"], "/", report["total"])
sys.exit(0 if report["passed"] == report["total"] else 1)
