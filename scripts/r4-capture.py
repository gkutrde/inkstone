"""R4 shell visual verification: real Vite frontend + inert Tauri mock.

Captures the welcome desk, rich/source editor, command palette, settings,
outline statistics and focus mode in both themes at 1440x900, plus 980x640
minimum-window welcome/editor shots. The script owns a strict-port Vite server,
writes geometries and contrast evidence beside the PNGs, and always stops it.
"""
from pathlib import Path
from urllib.request import urlopen
import json, os, runpy, subprocess, sys, time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / "analysis" / "r4-artifacts" / "w3-shell"
PORT = 1435
URL = f"http://127.0.0.1:{PORT}"
legacy = runpy.run_path(str(ROOT / "scripts" / "studio-r3-screens.py"))
WORKSPACE = "C:/workspace/夜航手记"
ESSAY, MEDIA = legacy["ESSAY"], legacy["MEDIA"]
FILES = {
    f"{WORKSPACE}/随笔/写给夜航的人.md": ESSAY,
    f"{WORKSPACE}/笔记/排版与导出.md": MEDIA,
    f"{WORKSPACE}/随笔/白瓷与月光.md": "# 白瓷与月光\n\n好的白瓷并不耀眼。它把光收进釉里，再慢慢还给你。",
    f"{WORKSPACE}/器物志/景德镇的下午.md": "# 景德镇的下午\n\n巷子里的作坊都开着门。",
}
NOW = 1766400000000
RECENT = [
    {"path": f"{WORKSPACE}/随笔/写给夜航的人.md", "name": "写给夜航的人.md", "at": NOW},
    {"path": f"{WORKSPACE}/随笔/白瓷与月光.md", "name": "白瓷与月光.md", "at": NOW - 3600000},
    {"path": f"{WORKSPACE}/器物志/景德镇的下午.md", "name": "景德镇的下午.md", "at": NOW - 86400000},
    {"path": f"{WORKSPACE}/笔记/排版与导出.md", "name": "排版与导出.md", "at": NOW - 172800000},
]
PREFS = {"theme": "paper", "fontSize": 17, "measure": 720, "showSidebar": True,
         "showOutline": True, "autoSave": False, "reduceTransparency": False,
         "fileBackups": True, "backupRetention": 10, "pdfPageSize": "a4",
         "pdfMarginMm": 16, "pdfWrapCode": False}


def report_metrics(page, label):
    return page.evaluate("""(label) => {
      const rect = s => { const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),right:Math.round(r.right),bottom:Math.round(r.bottom)}; };
      const style = s => { const e=document.querySelector(s); if(!e) return null; const c=getComputedStyle(e); return {background:c.backgroundColor,color:c.color,font:c.fontFamily,fontSize:c.fontSize,backdropFilter:c.backdropFilter,borderRadius:c.borderRadius}; };
      const active=document.querySelector('.tab-item.is-active');
      return {label, viewport:{w:innerWidth,h:innerHeight}, overflowX:document.documentElement.scrollWidth>innerWidth,
        boxes:{header:rect('.app-header'),brand:rect('.brand-block'),tabs:rect('.tab-strip'),activeTab:rect('.tab-item.is-active'),toolbar:rect('.document-toolbar'),sheet:rect('.editor-paper'),sidebar:rect('.sidebar'),outline:rect('.outline-panel'),status:rect('.statusbar'),welcome:rect('.welcome'),aside:rect('.welcome-aside'),settings:rect('.settings-popover')},
        styles:{header:style('.app-header'),toolbar:style('.document-toolbar'),status:style('.statusbar'),settings:style('.settings-popover'),h1:style('.welcome h1'),primary:style('.welcome-actions .primary-button'),switchOn:style('.settings-toggle input[role=switch]:checked'),starter:style('.starter-preview')},
        theme:document.querySelector('.app').dataset.theme, tabActive:active?getComputedStyle(active).backgroundColor:null,
        horizontalOverflow:document.documentElement.scrollWidth-innerWidth
      };
    }""", label)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    proc = subprocess.Popen(["cmd", "/c", "npm run dev -- --host 127.0.0.1 --port 1435 --strictPort"], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    report = {"shots": [], "metrics": {}, "errors": [], "settingsChecks": {}}
    try:
        for _ in range(100):
            try:
                with urlopen(URL, timeout=1) as r:
                    if r.status == 200: break
            except Exception: time.sleep(0.25)
        else: raise RuntimeError("Vite server did not start on " + URL)
        mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
        seed = ("window.__PERF_FS = " + json.dumps(FILES, ensure_ascii=False) + ";\n"
                "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE, ensure_ascii=False) + ";\n"
                "localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE, ensure_ascii=False) + ");\n"
                "localStorage.setItem('inkstone.workspaces.v1', JSON.stringify([" + json.dumps(WORKSPACE, ensure_ascii=False) + "]));\n"
                "localStorage.setItem('inkstone.settings.v1', JSON.stringify(" + json.dumps(PREFS, ensure_ascii=False) + "));\n"
                "localStorage.setItem('inkstone.recent.v1', JSON.stringify(" + json.dumps(RECENT, ensure_ascii=False) + "));\n"
                "localStorage.removeItem('inkstone.drafts.v1');\n")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            def open_context(width, height):
                ctx = browser.new_context(viewport={"width":width,"height":height}, device_scale_factor=1)
                ctx.add_init_script(seed + "\n" + mock)
                page = ctx.new_page()
                page.on("pageerror", lambda e: report["errors"].append("pageerror: " + str(e)))
                page.on("console", lambda m: report["errors"].append("console: " + m.text) if m.type == "error" else None)
                page.goto(URL, wait_until="networkidle")
                page.wait_for_selector(".welcome", timeout=20000)
                page.wait_for_timeout(350)
                return ctx, page
            def shot(page, name, width):
                page.wait_for_timeout(280)
                page.screenshot(path=str(OUT / name))
                report["shots"].append(name)
                report["metrics"][name] = report_metrics(page, name)
                print("SHOT", name, flush=True)
            def theme(page, wanted):
                for _ in range(3):
                    if page.evaluate("document.querySelector('.app').dataset.theme") == wanted: return
                    page.locator("button[title^='切换主题']").click()
                    page.wait_for_timeout(300)
                raise AssertionError("could not select theme " + wanted)
            def close_overlay(page, selector):
                page.keyboard.press("Escape")
                page.wait_for_selector(selector, state="detached", timeout=4000)
                page.wait_for_timeout(200)

            ctx, page = open_context(1440, 900)
            shot(page, "01-welcome-paper-1440.png", 1440)
            theme(page, "night"); shot(page, "02-welcome-night-1440.png", 1440); theme(page, "paper")
            page.locator(".tree-row", has_text="写给夜航的人.md").first.click()
            page.wait_for_selector(".milkdown .ProseMirror", timeout=30000)
            page.wait_for_timeout(700)
            for mode in ["paper", "night"]:
                theme(page, mode); suffix = mode + "-1440.png"
                shot(page, "03-rich-" + suffix, 1440)
                page.locator(".command-trigger").click(); page.wait_for_selector(".command-dialog"); page.wait_for_timeout(280)
                shot(page, "04-command-" + suffix, 1440); close_overlay(page, ".command-backdrop")
                page.locator(".mode-switch button").nth(1).click(); page.wait_for_selector(".source-editor-shell .cm-editor", timeout=20000); page.wait_for_timeout(500)
                shot(page, "05-source-" + suffix, 1440)
                page.locator(".mode-switch button").nth(0).click(); page.wait_for_selector(".milkdown .ProseMirror", timeout=20000); page.wait_for_timeout(500)
                page.locator(".outline-tab", has_text="统计").click(); page.wait_for_timeout(300)
                shot(page, "06-stats-" + suffix, 1440)
                page.locator(".outline-tab", has_text="大纲").click(); page.wait_for_timeout(180)
                page.locator("button[title='偏好设置']").click(); page.wait_for_selector(".settings-popover"); page.wait_for_timeout(420)
                shot(page, "07-settings-" + suffix, 1440)
                if mode == "paper":
                    checks = page.evaluate("""() => {
                      const pop=document.querySelector('.settings-popover'), r=pop.getBoundingClientRect(), sc=pop.querySelector('.settings-scroll');
                      const sw=Array.from(pop.querySelectorAll('.settings-toggle input')), ranges=Array.from(pop.querySelectorAll('.range-row input[type=range]'));
                      const ar=sw[0].getBoundingClientRect(), tr=pop.querySelector('.toggle-copy').getBoundingClientRect();
                      return {insideViewport:r.top>=0&&r.left>=0&&r.right<=innerWidth&&r.bottom<=innerHeight,width:Math.round(r.width),background:getComputedStyle(pop).backgroundColor,backdrop:getComputedStyle(pop).backdropFilter,scrollable:sc.scrollHeight>sc.clientHeight,scrollbarWidth:sc.clientWidth-sc.offsetWidth,switches:sw.map(x=>({role:x.getAttribute('role'),checked:x.checked,box:x.getBoundingClientRect().toJSON()})),ranges:ranges.map(x=>({value:x.value,box:x.getBoundingClientRect().toJSON()})),firstFocus:document.activeElement.innerText,switchGap:Math.round(ar.left-tr.right)};
                    }""")
                    report["settingsChecks"] = checks
                    sw = page.locator(".settings-toggle input").nth(1); sw.check(); page.wait_for_timeout(320)
                    report["settingsChecks"]["reducedBackdrop"] = page.evaluate("getComputedStyle(document.querySelector('.settings-popover')).backdropFilter")
                    page.screenshot(path=str(OUT / "08-settings-reduced-paper-1440.png")); report["shots"].append("08-settings-reduced-paper-1440.png"); sw.uncheck(); page.wait_for_timeout(250)
                close_overlay(page, ".settings-popover")
                page.keyboard.press("Control+Shift+d"); page.wait_for_selector(".app.is-focus"); page.wait_for_timeout(420)
                shot(page, "09-focus-" + suffix, 1440)
                page.keyboard.press("Control+Shift+d"); page.wait_for_selector(".app:not(.is-focus)"); page.wait_for_timeout(400)
            theme(page, "paper"); ctx.close()

            ctx, page = open_context(980, 640)
            shot(page, "10-welcome-paper-980.png", 980)
            theme(page, "night"); shot(page, "11-welcome-night-980.png", 980); theme(page, "paper")
            page.locator(".tree-row", has_text="写给夜航的人.md").first.click(); page.wait_for_selector(".milkdown .ProseMirror", timeout=30000); page.wait_for_timeout(650)
            shot(page, "12-editor-paper-980.png", 980)
            theme(page, "night"); shot(page, "13-editor-night-980.png", 980)
            ctx.close(); browser.close()
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("shots", len(report["shots"]), "errors", len(report["errors"]), "overflow", [k for k,v in report["metrics"].items() if v["overflowX"]])
    if report["errors"]: print("\n".join(report["errors"][:8]))
    return 1 if report["errors"] or any(v["overflowX"] for v in report["metrics"].values()) else 0

if __name__ == "__main__":
    sys.exit(main())
