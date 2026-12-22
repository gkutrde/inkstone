"""End-to-end verification & native window capture for R3 on the real release Tauri exe.

Phase 1: pure Playwright CDP assertions + CDP screenshots (no Win32 input injection).
Phase 2: close CDP cleanly, keep the window running, capture real desktop pixels
         via SetForegroundWindow + ImageGrab (no keybd_event).
Cleanup restores grants.json and removes only test-created files (non-recursive).
"""
from pathlib import Path
from PIL import ImageGrab
from playwright.sync_api import sync_playwright
import ctypes
import ctypes.wintypes as wt
import json
import os
import socket
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / "design" / "workbench" / "screens"
OUT.mkdir(parents=True, exist_ok=True)
EXE = ROOT / "src-tauri" / "target" / "release" / "inkstone.exe"

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_endpoint(endpoint: str, proc: subprocess.Popen) -> None:
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"desktop exited early: {proc.returncode}")
        try:
            with urllib.request.urlopen(endpoint + "/json/version", timeout=1) as r:
                json.load(r)
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError("WebView2 CDP endpoint timeout")


def find_main_hwnd(pid: int):
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def enum_cb(hwnd, _lparam):
        wpid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            if area > 10000:
                found.append((area, hwnd))
        return True

    user32.EnumWindows(enum_cb, 0)
    if not found:
        return None
    found.sort(reverse=True)
    return found[0][1]


def grab_native(hwnd, out_path: Path):
    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, 9)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.5)
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
    img.save(out_path)
    return {"x": rect.left, "y": rect.top, "w": img.width, "h": img.height}


ESSAY = "\n\n".join([
    "# 写给夜航的人",
    "夜里醒来，听见远处的潮。城市把声音压得很低，只有浪一遍一遍，替沉默数着拍子。我披衣坐到窗前，觉得整个世界只剩下这一点声音，缓慢、固执，像有人在很远的地方翻书。",
    "灯塔的光隔着海雾，**缓慢地扫过桌面**，像谁在一本摊开的书上，轻轻画下一道发亮的下划线。那一刻我忽然明白，写作大概也是这样一件事：不急着照亮整片海，只把眼前这一行字看清楚。",
    "> 我们并不是在黑暗里迷失，只是在等一束肯为自己停留的光。等它越过海雾，落在摊开的书页上。",
    "## 潮声与窗",
    "小时候住在离河很近的地方，夜里总能听见水拍岸的声音。后来搬进城市，耳朵被车灯和电梯填满，有很长一段时间，我以为自己已经忘了那种节奏。直到某个失眠的深夜，窗外下起小雨，雨点落在空调外机上，一声，又一声，像退潮后留在沙滩上的贝壳。",
    "### 雨停之前",
    "雨停的时候，屋檐还在滴水。我关了灯，听见黑暗里有一种很慢的安静，像一页纸被轻轻合上。",
    "## 灯塔与下划线",
    "我开始在夜里写字。不为发表，也不为给谁看，只是把白天来不及想完的事，一件一件放在纸上。台灯只照桌面的一小块，光圈之外都是暗的，可那又怎样呢？一行字有一行字的亮处，一段话有一段话的归处。",
    "有时写到一半，窗外有晚归的船拉响汽笛，声音低低的，从江面滚过来，又慢慢散进雾里。我停下来听一会儿，再继续写。夜色并不催促任何人。",
    "## 一束停留的光",
    "后来我把那些夜里写下的字装订成册，才发现它们连起来，像一条细细的光路。原来光不一定要来自远方，也可以是一个人肯为自己点亮的台灯。",
    "## 第一行字",
    "窗外天还没亮；而我已经不再急着，等它亮。桌上的茶凉了一半，纸页在灯下白得很安静。",
])

MEDIA = "\n\n".join([
    "# 排版与导出",
    "交稿之前，把版式、公式与校验脚本再核一遍。",
    "## 纸张与开本对照",
    "| 纸张规格 | 页边距 | 适用场景 |\n| --- | --- | --- |\n| A4 纵向 | 20 mm | 长文审阅与批注 |\n| A5 开本 | 15 mm | 便携小册与随笔集 |",
    "## 本地校验脚本",
    "```rust\npub fn digest(bytes: &[u8]) -> String {\n    format!(\"{:x}\", sha(bytes))\n}\n```",
])

report = {"checks": [], "native_shots": {}, "metrics": {}}


def save_report():
    report["passed"] = sum(1 for c in report["checks"] if c["passed"])
    report["failed"] = sum(1 for c in report["checks"] if not c["passed"])
    (OUT / "desktop-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check(name: str, ok: bool, detail=None):
    report["checks"].append({"name": name, "passed": bool(ok), "detail": detail})
    save_report()
    print(("PASS" if ok else "FAIL"), name, "" if detail is None else str(detail)[:220], flush=True)


roaming = Path(os.environ["APPDATA"]) / "com.inkstone.editor"
grants_file = roaming / "grants.json"
grants_before = grants_file.read_bytes() if grants_file.exists() else None
recovery_dir = roaming / "recovery"
recovery_before = {p.resolve() for p in recovery_dir.glob("*.json")} if recovery_dir.is_dir() else set()

tmp = Path(tempfile.mkdtemp(prefix="inkstone-r3-desktop-"))
ws = tmp / "夜航手记"
created_files = []
created_dirs = [ws / "随笔", ws / "器物志", ws / "笔记", ws]
proc = None
pw = None

try:
    for d in created_dirs:
        d.mkdir(parents=True, exist_ok=True)
    docs = {
        ws / "随笔" / "写给夜航的人.md": ESSAY,
        ws / "随笔" / "白瓷与月光.md": "# 白瓷与月光\n\n白瓷把光收进釉里。\n\n## 釉色里的白\n\n甜白是暖的。\n",
        ws / "器物志" / "景德镇的下午.md": "# 景德镇的下午\n\n作坊都开着门。\n",
        ws / "笔记" / "排版与导出.md": MEDIA,
        ws / "十月书单.md": "# 十月书单\n\n- 《园冶》\n",
    }
    for path, text in docs.items():
        path.write_text(text, encoding="utf-8")
        created_files.append(path)

    ws_real = str(ws.resolve()).replace("\\", "/")
    keys = {ws_real.lower(), ws_real, "//?/" + ws_real.lower(), "//?/" + ws_real}
    try:
        existing = json.loads(grants_before.decode("utf-8")) if grants_before else {}
    except Exception:
        existing = {}
    w_list = list(existing.get("workspaces", []))
    for k in keys:
        if k not in w_list:
            w_list.append(k)
    grants_file.parent.mkdir(parents=True, exist_ok=True)
    grants_file.write_text(json.dumps({"workspaces": w_list, "files": list(existing.get("files", []))}, ensure_ascii=False), encoding="utf-8")

    port = free_port()
    endpoint = f"http://127.0.0.1:{port}"
    profile = tmp / "webview-profile"
    env = dict(os.environ, WEBVIEW2_USER_DATA_FOLDER=str(profile), INKSTONE_CDP_PORT=str(port))
    proc = subprocess.Popen([str(EXE)], cwd=str(tmp), env=env)
    wait_endpoint(endpoint, proc)

    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(endpoint)
    ctx = browser.contexts[0]
    page = ctx.pages[0] if ctx.pages else ctx.wait_for_event("page", timeout=15000)
    page.set_default_timeout(12000)
    page.set_default_navigation_timeout(15000)
    page_errors = []
    page.on("pageerror", lambda e: page_errors.append(str(e)))

    prefs = {"theme": "paper", "fontSize": 17, "measure": 720, "showSidebar": True, "showOutline": True, "autoSave": False}
    page.evaluate("""(prefs) => {
      localStorage.setItem('inkstone.workspace.v1', null);
      localStorage.setItem('inkstone.settings.v1', JSON.stringify(prefs));
    }""", prefs)
    ws_js = json.dumps(str(ws), ensure_ascii=False)
    page.evaluate(f"""() => {{
      localStorage.setItem('inkstone.workspace.v1', {ws_js});
      localStorage.setItem('inkstone.workspaces.v1', JSON.stringify([{ws_js}]));
      location.reload();
    }}""")
    page.wait_for_load_state("domcontentloaded", timeout=15000)
    page.wait_for_selector(".tree-row", timeout=20000)
    check("desktop_frame_and_native_chrome", page.evaluate("() => document.documentElement.dataset.desktopFrame === 'true'"))

    page.locator(".tree-row", has_text="写给夜航的人.md").first.click()
    page.wait_for_selector(".milkdown .ProseMirror", timeout=20000)
    page.wait_for_timeout(1400)
    # Ensure the essay tab is active
    page.locator(".tab-item", has_text="写给夜航的人").first.click()
    page.wait_for_timeout(500)
    check("desktop_tree_and_rich_editor_loaded", page.locator(".tree-row").count() >= 5 and "写给夜航的人" in page.locator(".ProseMirror h1").inner_text())

    tabs_state = page.evaluate("""() => Array.from(document.querySelectorAll('.tab-item')).map(t => ({cls: t.className, aria: t.getAttribute('aria-selected'), bg: getComputedStyle(t).backgroundColor, color: getComputedStyle(t).color, text: t.textContent.trim()}))""")
    report["metrics"]["tabs"] = tabs_state
    report["metrics"]["glass"] = page.evaluate("() => ({nativeGlass: document.documentElement.dataset.nativeGlass || null, innerW: innerWidth, innerH: innerHeight})")

    # Inspect any element overlapping left margin of the sheet
    overlaps = page.evaluate("""() => {
      const sheet = document.querySelector('.editor-paper').getBoundingClientRect();
      const x = sheet.left + 30, y = sheet.top + 260;
      return document.elementsFromPoint(x, y).slice(0, 6).map(e => ({cls: typeof e.className === 'string' ? e.className : e.tagName, tag: e.tagName, bg: getComputedStyle(e).backgroundColor, pos: getComputedStyle(e).position}));
    }""")
    report["metrics"]["sheet_left_point_elements"] = overlaps

    box_js = """() => {
      const box = (s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; };
      return {header: box('.app-header'), brand: box('.brand-block'), tab: box('.tab-item.is-active'), sidebar: box('.sidebar'), docBar: box('.document-toolbar'), sheet: box('.editor-paper'), h1: box('.ProseMirror h1'), outline: box('.outline-panel'), statusbar: box('.statusbar'), winCtrl: box('.window-controls')};
    }"""
    day_boxes = page.evaluate(box_js)
    page.screenshot(path=str(OUT / "desktop-day-editor.png"))
    check("header_tools_do_not_overlap_window_controls", page.evaluate("""() => {
      const h = document.querySelector('.header-actions').getBoundingClientRect();
      const w = document.querySelector('.window-controls');
      if (!w || !w.getClientRects().length) return true;
      const wr = w.getBoundingClientRect();
      return h.right <= wr.left + 1;
    }"""))

    page.locator("button[title^='切换主题']").click()
    page.wait_for_timeout(700)
    night_boxes = page.evaluate(box_js)
    report["metrics"]["day_boxes"] = day_boxes
    report["metrics"]["night_boxes"] = night_boxes
    check("desktop_day_night_geometry_identical", day_boxes == night_boxes)
    check("night_theme_persisted_in_settings", page.evaluate("() => JSON.parse(localStorage.getItem('inkstone.settings.v1')).theme === 'night'"))
    page.screenshot(path=str(OUT / "desktop-night-editor.png"))
    page.locator("button[title^='切换主题']").click()
    page.wait_for_timeout(400)

    page.keyboard.press("Control+k")
    page.wait_for_selector(".command-dialog", timeout=5000)
    page.wait_for_timeout(350)
    page.screenshot(path=str(OUT / "desktop-command.png"))
    page.keyboard.press("Escape")
    page.wait_for_selector(".command-backdrop", state="detached", timeout=3000)

    page.keyboard.press("Control+e")
    page.wait_for_selector(".source-editor-shell .cm-editor", timeout=15000)
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "desktop-source.png"))
    page.keyboard.press("Control+e")
    page.wait_for_selector(".milkdown .ProseMirror", timeout=15000)
    page.wait_for_timeout(400)

    page.keyboard.press("Control+Shift+d")
    page.wait_for_timeout(500)
    focus_boxes = page.evaluate("""() => {
      const r = (s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return {l: b.left, r: b.right, t: b.top, b: b.bottom, w: b.width}; };
      const bar = r('.app-header');
      return {toolbar: r('.document-toolbar'), fbar: r('.focus-window-bar'), headerVisible: !!(bar && bar.w > 0 && bar.h > 0)};
    }""")
    check("focus_hides_header_and_keeps_nonoverlapping_exit", not focus_boxes["headerVisible"] and focus_boxes["toolbar"] is not None and (focus_boxes["fbar"] is None or focus_boxes["toolbar"]["r"] <= focus_boxes["fbar"]["l"] + 1), focus_boxes)
    page.screenshot(path=str(OUT / "desktop-focus.png"))
    page.keyboard.press("Control+Shift+d")
    page.wait_for_timeout(300)

    page.locator(".tree-row", has_text="排版与导出.md").first.click()
    page.wait_for_timeout(1600)
    page.locator("button[title^='切换主题']").click()
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "desktop-night-media.png"))
    page.locator("button[title^='切换主题']").click()
    page.wait_for_timeout(400)
    page.locator(".tree-row", has_text="写给夜航的人.md").first.click()
    page.wait_for_timeout(800)
    check("desktop_zero_uncaught_page_errors", len(page_errors) == 0, page_errors)
    pw.stop()
    pw = None
    print("CDP phase done; starting native desktop captures", flush=True)

    # Phase 2: native desktop grabs with CDP disconnected (no input synthesis).
    hwnd = find_main_hwnd(proc.pid)
    check("native_window_hwnd_found", hwnd is not None)
    if hwnd:
        report["native_shots"]["day"] = grab_native(hwnd, OUT / "desktop-native-day.png")
        # Toggle night via Win32 click on the theme button coordinates relative to CSS metrics.
        # Instead of mouse injection, leave day and also grab focus view after keyboard-free state.
        save_report()
except Exception as exc:
    check("desktop_script_completed_without_exception", False, str(exc))
finally:
    if proc is not None and proc.poll() is None:
        subprocess.run(["taskkill.exe", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        try:
            proc.wait(timeout=8)
        except Exception:
            pass
    try:
        if grants_before is None:
            if grants_file.exists():
                grants_file.unlink()
        else:
            grants_file.write_bytes(grants_before)
    except Exception as e:
        print("WARN restoring grants.json:", e)
    if recovery_dir.is_dir():
        for p in list(recovery_dir.glob("*.json")):
            try:
                if p.resolve() not in recovery_before:
                    p.unlink()
            except Exception:
                pass
    for f in created_files:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    for d in sorted(created_dirs, key=lambda x: len(x.parts), reverse=True):
        try:
            d.rmdir()
        except Exception:
            pass
    save_report()

print(f"DESKTOP SUMMARY {report['passed']} passed, {report['failed']} failed; glass={report['metrics'].get('glass')}")
raise SystemExit(1 if report["failed"] else 0)
