from __future__ import annotations

import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = "C:/focus-scroll-e2e"
DOC = WORKSPACE + "/long.md"

MARKDOWN = "# 专注写作滚动回归\n\n" + "\n\n".join(
    f"## 第 {i} 节 标题\n\n第 {i} 段正文：验证专注写作全屏模式下的鼠标滚轮、触控板与键盘翻页滚动行为，"
    "包含足够的中文与 English words 让段落自然换行并撑开文档排版高度。"
    for i in range(1, 180)
)

results: dict[str, bool] = {}
details: dict[str, object] = {}
all_errors: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    results[name] = bool(ok)
    if detail != "":
        details[name] = detail
    print(("PASS " if ok else "FAIL ") + name + (f" :: {str(detail)[:300]}" if not ok and detail != "" else ""), flush=True)


METRICS_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const visible = (s) => { const el = q(s); return !!el && getComputedStyle(el).display !== "none" && el.getBoundingClientRect().height > 0; };
  const vp = q(".editor-viewport");
  const shell = q(".workspace-shell");
  const main = q(".main-column");
  const root = q("#root");
  return {
    innerHeight: window.innerHeight,
    innerWidth: window.innerWidth,
    vpClient: vp ? vp.clientHeight : 0,
    vpScroll: vp ? vp.scrollHeight : 0,
    vpTop: vp ? vp.scrollTop : 0,
    vpOverflowY: vp ? getComputedStyle(vp).overflowY : "",
    shellHeight: shell ? shell.clientHeight : 0,
    shellDisplay: shell ? getComputedStyle(shell).display : "",
    shellPaddingTop: shell ? getComputedStyle(shell).paddingTop : "",
    mainHeight: main ? main.clientHeight : 0,
    rootClient: root ? root.clientHeight : 0,
    rootScroll: root ? root.scrollHeight : 0,
    rootTop: root ? root.scrollTop : 0,
    winScrollY: window.scrollY,
    isFocus: !!(q(".app") && q(".app").classList.contains("is-focus")),
    headerVisible: visible(".app-header"),
    sidebarVisible: visible(".sidebar"),
    statusbarVisible: visible(".statusbar"),
    focusToggleVisible: visible(".focus-toggle"),
    desktopFrame: document.documentElement.getAttribute("data-desktop-frame"),
  };
}"""


def boot(browser, url: str, mode_label: str | None, viewport: dict, desktop_frame: bool):
    ctx = browser.new_context(viewport=viewport)
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    prefs = {"autoSave": False, "showOutline": True, "showSidebar": True, "theme": "paper"}
    seed = (
        "window.__PERF_FS = " + json.dumps({DOC: MARKDOWN}, ensure_ascii=False) + ";"
        "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE) + ";"
        "window.__PERF_DIALOG = null;"
        "localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE) + ");"
        "localStorage.removeItem('inkstone.drafts.v1');"
        "localStorage.setItem('inkstone.settings.v1', " + json.dumps(json.dumps(prefs, ensure_ascii=False), ensure_ascii=False) + ");"
    )
    ctx.add_init_script(seed + "\n" + mock)
    page = ctx.new_page()
    page.set_default_timeout(10000)
    page.on("pageerror", lambda e: all_errors.append(str(e)[:300]))
    page.goto(url, wait_until="networkidle")
    if desktop_frame:
        page.evaluate("() => { document.documentElement.dataset.desktopFrame = 'true'; }")
    page.locator(".tree-row").filter(has_text="long.md").click()
    page.wait_for_selector(".milkdown .ProseMirror p", state="attached", timeout=30000)
    page.wait_for_function("() => !document.querySelector('.editor-paper .editor-loading')", timeout=20000)
    page.wait_for_timeout(500)
    if mode_label is not None:
        page.get_by_role("button", name=mode_label, exact=True).click()
        target = {"源码": "source", "阅读": "read"}.get(mode_label, "rich")
        page.wait_for_function("(m) => document.querySelector('.mode-switch')?.getAttribute('data-mode') === m", arg=target, timeout=10000)
        if target == "source":
            page.wait_for_selector(".source-editor-shell .cm-content .cm-line", state="attached", timeout=15000)
        else:
            page.wait_for_selector(".milkdown .ProseMirror p", state="attached", timeout=15000)
            page.wait_for_function("() => !document.querySelector('.editor-paper .editor-loading')", timeout=15000)
        page.wait_for_timeout(400)
    return ctx, page


def reset_top(page) -> None:
    page.evaluate("() => { const vp = document.querySelector('.editor-viewport'); vp.scrollTop = 0; document.querySelector('#root').scrollTop = 0; window.scrollTo(0, 0); }")
    page.wait_for_timeout(120)


def wheel_over_editor(page) -> None:
    box = page.locator(".editor-viewport").bounding_box()
    x = box["x"] + box["width"] * 0.5
    y = box["y"] + min(box["height"] * 0.55, box["height"] - 20)
    page.mouse.move(x, y)
    page.mouse.wheel(0, 900)


def run_case(browser, url: str, tag: str, mode_label: str | None, enter_via_key: bool, exit_via_key: bool, viewport: dict, desktop_frame: bool) -> None:
    ctx, page = boot(browser, url, mode_label, viewport, desktop_frame)
    try:
        normal = page.evaluate(METRICS_JS)
        check(f"{tag}_normal_viewport_constrained", 200 < normal["vpClient"] < normal["innerHeight"] and normal["vpScroll"] > normal["vpClient"] + 1000, normal)
        reset_top(page)
        wheel_over_editor(page)
        page.wait_for_function("() => document.querySelector('.editor-viewport').scrollTop > 200", timeout=3000)
        normal_after = page.evaluate(METRICS_JS)
        check(f"{tag}_normal_wheel_scrolls", normal_after["vpTop"] > 200 and normal_after["rootTop"] == 0, normal_after)
        reset_top(page)

        if enter_via_key:
            page.keyboard.press("Control+Shift+D")
        else:
            page.locator(".focus-toggle").click()
        page.wait_for_selector(".app.is-focus", state="attached", timeout=5000)
        page.wait_for_timeout(350)

        f0 = page.evaluate(METRICS_JS)
        check(f"{tag}_focus_chrome_hidden_exit_visible", f0["isFocus"] and not f0["headerVisible"] and not f0["sidebarVisible"] and not f0["statusbarVisible"] and f0["focusToggleVisible"], f0)
        check(
            f"{tag}_focus_viewport_height_bounded",
            0 < f0["vpClient"] <= f0["innerHeight"] and f0["vpClient"] >= f0["innerHeight"] * 0.8 and f0["mainHeight"] <= f0["innerHeight"],
            f0,
        )
        check(f"{tag}_focus_viewport_scrollable_overflow", f0["vpScroll"] > f0["vpClient"] + 1000 and f0["vpOverflowY"] in ("auto", "scroll"), f0)
        check(f"{tag}_focus_root_not_blown_out", f0["rootScroll"] <= f0["innerHeight"] and f0["shellHeight"] <= f0["innerHeight"], f0)

        # Mouse wheel / touchpad scrolling inside the editor viewport.
        reset_top(page)
        wheel_over_editor(page)
        wheel_ok = True
        try:
            page.wait_for_function("() => document.querySelector('.editor-viewport').scrollTop > 200", timeout=2500)
        except Exception:
            wheel_ok = False
        w = page.evaluate(METRICS_JS)
        check(f"{tag}_focus_wheel_scrolls", wheel_ok and w["vpTop"] > 200 and w["rootTop"] == 0 and w["winScrollY"] == 0, w)

        # PageDown / PageUp / Home / End on the focusable viewport container.
        # Wait for native keyboard scroll animations to settle before the next key.
        reset_top(page)
        page.evaluate("() => document.querySelector('.editor-viewport').focus({ preventScroll: true })")
        page.keyboard.press("PageDown")
        page.wait_for_timeout(450)
        after_pgdn = page.evaluate(METRICS_JS)
        check(f"{tag}_focus_pagedown_scrolls", after_pgdn["vpTop"] > 150 and after_pgdn["rootTop"] == 0, after_pgdn)

        page.keyboard.press("PageUp")
        page.wait_for_timeout(450)
        after_pgup = page.evaluate(METRICS_JS)
        check(f"{tag}_focus_pageup_scrolls_back", after_pgup["vpTop"] < after_pgdn["vpTop"] - 100, after_pgup)

        before_end_top = after_pgup["vpTop"]
        # CodeMirror measures unrendered lines during downward jumps, so total scrollHeight can grow;
        # repeat settled End presses (up to 5) and require reaching the bottom.
        after_end = after_pgup
        for _ in range(5):
            page.keyboard.press("End")
            page.wait_for_timeout(350)
            after_end = page.evaluate(METRICS_JS)
            if after_end["vpTop"] > 100 and after_end["vpTop"] >= after_end["vpScroll"] - after_end["vpClient"] - 60:
                break
        end_advances = after_end["vpTop"] > before_end_top + 500
        end_ok = after_end["vpTop"] > 100 and after_end["vpTop"] >= after_end["vpScroll"] - after_end["vpClient"] - 60
        check(f"{tag}_focus_end_scrolls_to_bottom", end_advances and end_ok and after_end["rootTop"] == 0, after_end)

        page.keyboard.press("Home")
        page.wait_for_timeout(450)
        after_home = page.evaluate(METRICS_JS)
        check(f"{tag}_focus_home_scrolls_to_top", after_home["vpTop"] <= 5 and after_home["rootTop"] == 0, after_home)

        # Keyboard paging when the editor text/caret itself has focus (rich/source).
        if mode_label in (None, "源码"):
            reset_top(page)
            if mode_label == "源码":
                page.locator(".cm-content").first.click(position={"x": 40, "y": 12})
            else:
                page.locator(".ProseMirror p").first.click()
            page.keyboard.press("Control+Home")
            page.wait_for_timeout(200)
            reset_top(page)
            page.keyboard.press("PageDown")
            caret_pg_ok = True
            try:
                page.wait_for_function("() => document.querySelector('.editor-viewport').scrollTop > 80", timeout=2500)
            except Exception:
                caret_pg_ok = False
            check(f"{tag}_focus_editor_caret_pagedown_scrolls", caret_pg_ok and page.evaluate(METRICS_JS)["rootTop"] == 0, page.evaluate(METRICS_JS))

        # Exit focus and confirm normal layout and scrolling recover.
        if exit_via_key:
            page.keyboard.press("Control+Shift+D")
        else:
            page.locator(".focus-toggle").click()
        page.wait_for_function("() => !document.querySelector('.app').classList.contains('is-focus')", timeout=5000)
        page.wait_for_timeout(350)
        ex = page.evaluate(METRICS_JS)
        check(f"{tag}_exit_focus_restores_chrome", (not ex["isFocus"]) and ex["headerVisible"] and ex["sidebarVisible"] and ex["vpClient"] < ex["innerHeight"], ex)
        reset_top(page)
        wheel_over_editor(page)
        page.wait_for_timeout(200)
        ex_after = page.evaluate(METRICS_JS)
        check(f"{tag}_exit_focus_wheel_still_works", ex_after["vpTop"] > 100 and ex_after["rootTop"] == 0, ex_after)
    except Exception as exc:
        check(f"{tag}_unexpected_exception", False, str(exc)[:300])
    finally:
        ctx.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:1420")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # Issue #5 exact conditions: 1440x900, rich mode, toolbar button enter/exit, browser frame.
            run_case(browser, args.url, "rich_button_browser", None, False, False, {"width": 1440, "height": 900}, False)
            # Tauri desktop frame (ios.css 12px padding layer), keyboard shortcut enter/exit, smaller viewport.
            run_case(browser, args.url, "rich_key_desktop", None, True, True, {"width": 1280, "height": 720}, True)
            # Source mode (CodeMirror inside .editor-viewport) in desktop frame.
            run_case(browser, args.url, "source_button_desktop", "源码", False, True, {"width": 1440, "height": 900}, True)
            # Read-only reading mode in focus mode.
            run_case(browser, args.url, "read_key_browser", "阅读", True, False, {"width": 1440, "height": 900}, False)
        finally:
            browser.close()
    check("no_page_errors", not all_errors, all_errors[:5])
    failed = [k for k, ok in results.items() if not ok]
    summary = {"passed": len(results) - len(failed), "failed": len(failed), "failed_names": failed}
    print("SUMMARY " + json.dumps(summary, ensure_ascii=False), flush=True)
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
