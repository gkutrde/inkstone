"""Capture Round 03 (一纸工坊) visual baselines on the real production frontend.

Runs against a Vite server with the inert Tauri IPC mock (`tauri_mock.js`), drives
real UI clicks (tree rows, theme toggle, Ctrl+K, Ctrl+E, Ctrl+Shift+D, settings,
outline tabs), records console/page errors, and verifies day/night geometry parity
and exact H1 / first-paragraph positions at 1440x900.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
import json

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = "C:/workspace/夜航手记"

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
    "交稿之前，把版式、公式与校验脚本再核一遍。文稿里的代码、表格和公式都是原生内容，导出 Word 与 PDF 时不会退化成截图。",
    "## 今日校对清单",
    "- [x] 核对三级标题层级与自动目录\n- [x] 将 LaTeX 公式转换为 Word 原生公式\n- [ ] 导出 A5 开本样张并检查分页",
    "## 纸张与开本对照",
    "| 纸张规格 | 页边距 | 适用场景 |\n| --- | --- | --- |\n| A4 纵向 | 20 mm | 长文审阅与批注 |\n| A5 开本 | 15 mm | 便携小册与随笔集 |\n| US Letter | 22 mm | 跨地区协作稿件 |",
    "## 本地校验脚本",
    "```rust\n// 写入恢复仓前计算 SHA-256，保证快照完整可还原\npub fn snapshot_digest(bytes: &[u8]) -> String {\n    let mut hasher = Sha256::new();\n    hasher.update(bytes);\n    format!(\"{:x}\", hasher.finalize())\n}\n```",
    "## 公式与链接",
    "正态分布密度函数在导出为 [DOCX 文档](https://example.com/docx) 时会转为 Word 原生公式：",
    "$$\nf(x) = \\frac{1}{\\sigma\\sqrt{2\\pi}} e^{-\\frac{(x-\\mu)^2}{2\\sigma^2}}\n$$",
])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:1420")
    parser.add_argument("--out", type=Path, default=ROOT.parent / "design" / "workbench" / "screens")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    files = {
        f"{WORKSPACE}/随笔/写给夜航的人.md": ESSAY,
        f"{WORKSPACE}/随笔/白瓷与月光.md": "# 白瓷与月光\n\n好的白瓷并不耀眼。它把光收进釉里，再慢慢还给你。\n\n## 釉色里的白\n\n甜白是暖的，影青是冷的。",
        f"{WORKSPACE}/随笔/渡口的雾.md": "# 渡口的雾\n\n清晨六点的渡口还没有开船，雾把江面折成很薄的一层纸。\n\n## 等船的人\n\n人们站在栈桥上，声音放得很轻。",
        f"{WORKSPACE}/器物志/景德镇的下午.md": "# 景德镇的下午\n\n巷子里的作坊都开着门。\n\n## 一束高白泥\n\n所谓手艺，不过是把急躁一点点磨掉。",
        f"{WORKSPACE}/器物志/一把旧壶.md": "# 一把旧壶\n\n壶身没有刻字，壶底有一方很浅的款。\n\n## 包浆是时间\n\n包浆是茶气一年一年渗进泥料的呼吸里。",
        f"{WORKSPACE}/笔记/排版与导出.md": MEDIA,
        f"{WORKSPACE}/十月书单.md": "# 十月书单\n\n- 《园冶》\n- 《陶庵梦忆》",
        f"{WORKSPACE}/阅读札记.md": "# 阅读札记\n\n水静了，才能照见东西。",
    }
    now = 1766400000000
    recent = [
        {"path": f"{WORKSPACE}/随笔/写给夜航的人.md", "name": "写给夜航的人.md", "at": now},
        {"path": f"{WORKSPACE}/随笔/白瓷与月光.md", "name": "白瓷与月光.md", "at": now - 3600000},
        {"path": f"{WORKSPACE}/器物志/景德镇的下午.md", "name": "景德镇的下午.md", "at": now - 86400000},
        {"path": f"{WORKSPACE}/笔记/排版与导出.md", "name": "排版与导出.md", "at": now - 172800000},
    ]
    prefs = {
        "theme": "paper", "fontSize": 17, "measure": 720,
        "showSidebar": True, "showOutline": True,
        "autoSave": False, "reduceTransparency": False,
        "fileBackups": True, "backupRetention": 10,
        "pdfPageSize": "a4", "pdfMarginMm": 16, "pdfWrapCode": False,
    }
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    seed = (
        f"window.__PERF_FS = {json.dumps(files, ensure_ascii=False)};\n"
        f"window.__PERF_WORKSPACE = {json.dumps(WORKSPACE, ensure_ascii=False)};\n"
        f"localStorage.setItem('inkstone.workspace.v1', {json.dumps(WORKSPACE, ensure_ascii=False)});\n"
        f"localStorage.setItem('inkstone.workspaces.v1', JSON.stringify([{json.dumps(WORKSPACE, ensure_ascii=False)}]));\n"
        f"localStorage.setItem('inkstone.settings.v1', JSON.stringify({json.dumps(prefs, ensure_ascii=False)}));\n"
        f"localStorage.setItem('inkstone.recent.v1', JSON.stringify({json.dumps(recent, ensure_ascii=False)}));\n"
        "localStorage.removeItem('inkstone.drafts.v1');\n"
    )

    report = {"shots": [], "metrics": {}, "errors": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        ctx.add_init_script(seed + "\n" + mock)
        page = ctx.new_page()
        page.on("pageerror", lambda e: report["errors"].append("pageerror: " + str(e)))
        page.on("console", lambda m: report["errors"].append("console: " + m.text) if m.type == "error" else None)

        def shot(name):
            page.wait_for_timeout(250)
            page.screenshot(path=str(args.out / f"{name}.png"))
            report["shots"].append(name)
            print("shot", name)

        page.goto(args.url, wait_until="networkidle")
        page.wait_for_selector(".tree-row", timeout=15000)
        page.wait_for_timeout(800)
        shot("real-day-welcome")

        # Open main essay through the real tree row
        page.locator(".tree-row", has_text="写给夜航的人.md").first.click()
        page.wait_for_selector(".milkdown .ProseMirror", timeout=20000)
        page.wait_for_timeout(1200)
        shot("real-day-editor")
        report["metrics"]["day"] = page.evaluate("""() => {
          const box = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}; };
          return {header: box('.app-header'), sidebar: box('.sidebar'), docBar: box('.document-toolbar'), sheet: box('.editor-paper'), outline: box('.outline-panel'), statusbar: box('.statusbar'), h1: box('.ProseMirror h1')};
        }""")

        # Night via real theme toggle button
        page.locator("button[title^='切换主题']").click()
        page.wait_for_timeout(400)
        shot("real-night-editor")
        report["metrics"]["night"] = page.evaluate("""() => {
          const box = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}; };
          return {header: box('.app-header'), sidebar: box('.sidebar'), docBar: box('.document-toolbar'), sheet: box('.editor-paper'), outline: box('.outline-panel'), statusbar: box('.statusbar'), h1: box('.ProseMirror h1')};
        }""")
        report["metrics"]["theme_parity"] = report["metrics"]["day"] == report["metrics"]["night"]
        page.locator("button[title^='切换主题']").click()
        page.wait_for_timeout(300)

        # Command palette
        page.keyboard.press("Control+k")
        page.wait_for_selector(".command-dialog")
        shot("real-command")
        page.keyboard.press("Escape")
        page.wait_for_selector(".command-backdrop", state="detached", timeout=3000)

        # Source mode
        page.keyboard.press("Control+e")
        page.wait_for_selector(".source-editor-shell .cm-editor", timeout=15000)
        page.wait_for_timeout(300)
        shot("real-source")
        page.keyboard.press("Control+e")
        page.wait_for_selector(".milkdown .ProseMirror", timeout=15000)
        page.wait_for_timeout(400)

        # Focus mode
        page.keyboard.press("Control+Shift+d")
        page.wait_for_timeout(400)
        shot("real-day-focus")
        page.keyboard.press("Control+Shift+d")
        page.wait_for_timeout(300)

        # Outline stats tab
        page.locator(".outline-tab", has_text="统计").click()
        shot("real-outline-stats")
        page.locator(".outline-tab", has_text="大纲").click()

        # Settings popover
        page.locator("button[title='偏好设置']").click()
        page.wait_for_selector(".settings-popover")
        shot("real-settings")
        page.keyboard.press("Escape")
        page.wait_for_selector(".settings-popover", state="detached", timeout=3000)

        # Rich media document
        page.locator(".tree-row", has_text="排版与导出.md").first.click()
        page.wait_for_timeout(1500)
        shot("real-day-media")
        page.locator("button[title^='切换主题']").click()
        page.wait_for_timeout(400)
        shot("real-night-media")

        browser.close()

    (args.out / "real-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("parity:", report["metrics"].get("theme_parity"), "errors:", len(report["errors"]))
    if report["errors"] or not report["metrics"].get("theme_parity"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
