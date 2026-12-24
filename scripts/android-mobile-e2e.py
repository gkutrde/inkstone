from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / "android-release-local"
OUT.mkdir(parents=True, exist_ok=True)

LIBRARY = "C:/android-library"
STUDY = LIBRARY + "/学习资料.md"
OTHER = LIBRARY + "/另一篇笔记.md"
IMPORTED = LIBRARY + "/新导入资料.md"
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
IMPORT_MARKER = "这是从系统文件选择器导入的新资料正文。"

results: dict[str, bool] = {}
details: dict[str, object] = {}
errors: list[str] = []
screenshots: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    results[name] = bool(ok)
    if detail != "":
        details[name] = detail
    print(("PASS " if ok else "FAIL ") + name + (f" :: {str(detail)[:360]}" if not ok and detail != "" else ""), flush=True)


def rect(box):
    return {key: round(box[key], 2) for key in ("x", "y", "width", "height")} if box else None


def boot(browser, width: int, height: int, empty_library: bool = False, touch: bool = False):
    options = {"viewport": {"width": width, "height": height}, "user_agent": UA}
    if touch:
        options.update({"has_touch": True, "is_mobile": True})
    context = browser.new_context(**options)
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    prefs = {"autoSave": False, "showOutline": False, "showSidebar": True, "theme": "paper"}
    if empty_library:
        # The non-Markdown fixture creates the private directory without listing any document.
        prefs["showSidebar"] = False
    seeded = {
        STUDY: "# 学习资料\n\n这是安卓资料库中的第一篇文稿，用来验证自动加载、阅读模式与导出。\n\n## 重点段落\n\n文字留在设备上，思路可以走得很远。\n",
        OTHER: "# 另一篇笔记\n\n资料库应当同时发现第二篇 Markdown 文稿。\n",
        IMPORTED: "# 新导入资料\n\n" + IMPORT_MARKER + "\n\n导入后应自动打开，并收起手机侧栏。\n",
    }
    if empty_library:
        seeded = {LIBRARY + "/.keep": ""}
    seed = (
        "window.__FORCE_ANDROID_PLATFORM = true;"
        "window.__ANDROID_LIBRARY_DIR = " + json.dumps(LIBRARY) + ";"
        "window.__PERF_FS = " + json.dumps(seeded, ensure_ascii=False) + ";"
        "window.__PERF_WORKSPACE = \"C:/perf/workspace\";"
        "window.__PERF_DIALOG = null;"
        "localStorage.removeItem('inkstone.workspace.v1');"
        "localStorage.removeItem('inkstone.workspaces.v1');"
        "localStorage.removeItem('inkstone.recent.v1');"
        "localStorage.removeItem('inkstone.drafts.v1');"
        "localStorage.setItem('inkstone.settings.v1', " + json.dumps(json.dumps(prefs, ensure_ascii=False), ensure_ascii=False) + ");"
    )
    context.add_init_script(seed + "\n" + mock)
    page = context.new_page()
    page.set_default_timeout(10000)
    page.on("pageerror", lambda exc: errors.append(str(exc)[:500]))
    page.goto(URL, wait_until="networkidle")
    return context, page


def wait_rich(page) -> None:
    page.wait_for_selector(".milkdown .ProseMirror", state="attached", timeout=30000)
    page.wait_for_function("() => !document.querySelector('.editor-paper .editor-loading')", timeout=20000)
    page.wait_for_timeout(350)


def click_mode(page, label: str, mode: str) -> None:
    page.get_by_role("button", name=label, exact=True).click()
    page.wait_for_function("(m) => document.querySelector('.mode-switch')?.getAttribute('data-mode') === m", arg=mode, timeout=10000)
    if mode == "source":
        page.wait_for_selector(".source-editor-shell .cm-content .cm-line", state="attached", timeout=20000)
        page.wait_for_timeout(250)
    else:
        wait_rich(page)


def save_shot(page, name: str) -> None:
    path = OUT / name
    page.screenshot(path=str(path))
    screenshots.append(str(path))


def dismiss_toast(page) -> None:
    close = page.locator(".toast .toast-close")
    if close.count() > 0 and close.first.is_visible():
        close.first.click()
        page.wait_for_selector(".toast", state="detached", timeout=5000)


def toolbar_geometry(page, label: str) -> None:
    geo = page.evaluate("""() => {
      const sw = document.querySelector('.mode-switch');
      const actions = document.querySelector('.document-actions');
      const toolbar = document.querySelector('.document-toolbar');
      if (!sw || !actions || !toolbar) return null;
      const r = (el) => { const b = el.getBoundingClientRect(); return {left:b.left,right:b.right,top:b.top,bottom:b.bottom,width:b.width,height:b.height}; };
      const buttons = Array.from(sw.querySelectorAll('button'));
      const hit = buttons.map((button, index) => {
        const b = button.getBoundingClientRect();
        const found = document.elementFromPoint((b.left+b.right)/2, (b.top+b.bottom)/2);
        return found && found.closest('.mode-switch button') === button;
      });
      const app = document.querySelector('.app');
      return {vw:window.innerWidth,vh:window.innerHeight,sw:r(sw),actions:r(actions),toolbar:r(toolbar),buttons:buttons.map(r),hit,
        scrollWidth:toolbar.scrollWidth,clientWidth:toolbar.clientWidth,labels:buttons.map(b=>b.textContent.trim()),
        appScrollLeft:app ? app.scrollLeft : 0,appScrollWidth:app ? app.scrollWidth : 0,appClientWidth:app ? app.clientWidth : 0};
    }""")
    check(label + "_geometry_present", bool(geo), geo)
    if not geo:
        return
    vw = geo["vw"]
    buttons = geo["buttons"]
    within = all(b["left"] >= -0.5 and b["right"] <= vw + 0.5 and b["top"] >= -0.5 and b["bottom"] <= geo["vh"] + 0.5 for b in buttons)
    separate = all(buttons[i]["right"] <= buttons[i + 1]["left"] + 0.5 for i in range(len(buttons) - 1))
    check(label + "_three_buttons_visible_in_viewport", len(buttons) == 3 and within and geo["labels"] == ["编辑", "源码", "阅读"], geo)
    check(label + "_mode_buttons_do_not_overlap", separate and geo["sw"]["right"] <= geo["actions"]["left"] + 0.5, geo)
    check(label + "_each_mode_segment_receives_hit", all(geo["hit"]), geo["hit"])
    app_contained = geo["appScrollWidth"] <= geo["appClientWidth"] + 1 and abs(geo["appScrollLeft"]) <= 0.5
    check(label + "_toolbar_not_overflowed", geo["scrollWidth"] <= geo["clientWidth"] + 1 and geo["actions"]["right"] <= vw + 0.5 and app_contained, geo)
    check(label + "_touch_height_36_to_40", all(36 <= b["height"] <= 40.5 for b in buttons), [b["height"] for b in buttons])


def write_results() -> bool:
    ok = bool(results) and all(results.values()) and len(errors) == 0
    payload = {
        "ok": ok,
        "results": results,
        "details": details,
        "pageerrors": errors,
        "screenshots": screenshots,
    }
    (OUT / "android-ui-results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return ok


def run(browser) -> None:
    context, page = boot(browser, 412, 915)
    try:
        # a) Android identity, no desktop window controls, automatic private library.
        page.wait_for_selector(".tree-row", timeout=15000)
        identity = page.evaluate("() => ({platform:document.documentElement.dataset.platform, hasDesktopFrame:document.documentElement.hasAttribute('data-desktop-frame'), desktopFrameUndefined:document.documentElement.dataset.desktopFrame === undefined})")
        check("a_platform_android_without_desktop_frame", identity.get("platform") == "android" and not identity.get("hasDesktopFrame") and identity.get("desktopFrameUndefined") is True, identity)
        visible_controls = page.locator(".window-control:visible").count()
        check("a_no_visible_window_controls", visible_controls == 0 and page.locator(".window-control").count() == 0, visible_controls)
        tree_text = page.locator(".tree").inner_text()
        check("a_auto_library_lists_study_document", "学习资料.md" in tree_text and "另一篇笔记.md" in tree_text, tree_text[:200])
        check("a_sidebar_can_be_switched_via_import_mapping", page.locator(".sidebar-open").count() == 1)
        backdrop = page.locator(".android-drawer-backdrop")
        check("a_drawer_backdrop_present", backdrop.count() == 1 and backdrop.is_visible())
        backdrop.click(position={"x": 382, "y": 520})
        page.wait_for_selector(".sidebar", state="detached", timeout=5000)
        check("a_backdrop_click_closes_drawer", page.locator(".android-drawer-backdrop").count() == 0)
        page.locator("button[title='显示文件树']").click()
        page.wait_for_selector(".sidebar .tree-row")
        page.locator(".tree-row").filter(has_text="学习资料.md").click()
        page.wait_for_selector(".sidebar", state="detached", timeout=5000)
        wait_rich(page)
        check("a_opening_regular_file_opens_editor_and_closes_drawer", "学习资料" in page.locator(".milkdown .ProseMirror").inner_text() and page.locator(".tree-row:visible").count() == 0)

        # b) Import returns a staged absolute path; the preseeded mock file opens as a tab.
        page.locator("button[title='显示文件树']").click()
        page.wait_for_selector(".sidebar-open:visible")
        page.evaluate("(p) => { window.__ANDROID_IMPORT_PATHS = [p]; }", IMPORTED)
        page.locator(".sidebar-open").click()
        page.wait_for_function("() => document.querySelector('.tab-item.is-active')?.textContent.includes('新导入资料.md')", timeout=10000)
        wait_rich(page)
        page.wait_for_function("(marker) => document.querySelector('.milkdown .ProseMirror')?.innerText.includes(marker)", arg=IMPORT_MARKER, timeout=15000)
        active_text = page.locator(".milkdown .ProseMirror").inner_text()
        check("b_imported_markdown_is_open_and_visible", IMPORT_MARKER in active_text and "新导入资料.md" in page.locator(".tab-item.is-active").inner_text(), active_text[:220])
        check("b_import_collapses_mobile_sidebar", page.locator(".sidebar").count() == 0)

        # c) Reading mode is genuinely read-only.
        click_mode(page, "阅读", "read")
        readonly = page.evaluate("() => { const e=document.querySelector('.milkdown .ProseMirror'); return {mode:document.querySelector('.mode-switch')?.dataset.mode, editable:e?.getAttribute('contenteditable'), text:e?.innerText}; }")
        check("c_read_mode_flag", readonly.get("mode") == "read", readonly.get("mode"))
        check("c_prosemirror_not_editable", readonly.get("editable") == "false", readonly.get("editable"))
        status_text = page.locator(".statusbar").inner_text()
        check("c_statusbar_read_only_label", "阅读模式（只读）" in status_text, status_text)
        undo = page.locator('.document-actions button[aria-label="撤销"]')
        check("c_undo_disabled_and_reachable", undo.is_visible() and undo.is_disabled())
        before = readonly.get("text", "")
        page.locator(".milkdown .ProseMirror p").first.click()
        page.keyboard.type("XYZSHOULD_NOT_EDIT")
        page.wait_for_timeout(350)
        after = page.locator(".milkdown .ProseMirror").inner_text()
        check("c_keyboard_cannot_modify_reading_document", before == after and "XYZSHOULD_NOT_EDIT" not in after, {"before": before[:100], "after": after[:100]})
        save_shot(page, "mobile-read.png")

        # d) Android export menu only offers SAF formats; cancellation stays quiet.
        page.locator(".header-actions button.share-button").click()
        page.wait_for_selector("#export-menu")
        menu_text = page.locator("#export-menu").inner_text()
        check("d_export_menu_visible", "导出当前文稿" in menu_text, menu_text[:160])
        check("d_print_pdf_menu_item_hidden", "打印 / 另存 PDF" not in menu_text and page.locator("#export-menu").get_by_text("打印 / 另存 PDF", exact=False).count() == 0, menu_text)
        page.locator("#export-menu button[role=menuitem]").filter(has_text="Markdown 副本").click()
        page.wait_for_function("() => Array.isArray(window.__ANDROID_EXPORTS) && window.__ANDROID_EXPORTS.length >= 1", timeout=10000)
        first_export = page.evaluate("() => window.__ANDROID_EXPORTS[window.__ANDROID_EXPORTS.length-1]")
        check("d_markdown_uses_saf_export_with_utf8_payload", first_export.get("mimeType") == "text/markdown" and str(first_export.get("defaultName", "")).endswith(".md") and first_export.get("byteLength", 0) > 0, first_export)
        check("d_success_toast_after_non_null_uri", "已导出到所选位置" in page.locator(".toast").inner_text(), page.locator(".toast").inner_text())
        dismiss_toast(page)
        page.evaluate("() => { window.__ANDROID_EXPORT_URI = null; }")
        page.locator(".header-actions button.share-button").click()
        page.wait_for_selector("#export-menu")
        page.locator("#export-menu button[role=menuitem]").filter(has_text="Markdown 副本").click()
        page.wait_for_function("() => window.__ANDROID_EXPORTS.length >= 2", timeout=10000)
        page.wait_for_function("() => !document.querySelector('.header-actions button.share-button').disabled", timeout=10000)
        page.wait_for_timeout(250)
        check("d_cancel_returns_silently_without_error_or_success_toast", page.locator(".toast").count() == 0, page.locator(".toast").all_inner_texts())
        page.evaluate("() => { window.__ANDROID_EXPORT_URI = 'content://mock.downloads/custom'; }")
        for label, suffix, mime in [("HTML 网页", ".html", "text/html"), ("Word 文档", ".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")]:
            page.locator(".header-actions button.share-button").click()
            page.wait_for_selector("#export-menu")
            page.locator("#export-menu button[role=menuitem]").filter(has_text=label).click()
            # Generation (standalone HTML / DOCX) is async; wait for the matching new SAF record.
            try:
                page.wait_for_function("([suffix, mime]) => window.__ANDROID_EXPORTS.some(e => String(e.defaultName).endsWith(suffix) && e.mimeType === mime)", arg=[suffix, mime], timeout=30000)
            except Exception as exc:
                check("d_extra_export_" + suffix[1:] + "_completed", False, str(exc)[:300])
            last = page.evaluate("() => window.__ANDROID_EXPORTS[window.__ANDROID_EXPORTS.length - 1]")
            check("d_extra_export_" + suffix[1:] + "_uses_saf", str(last.get("defaultName", "")).endswith(suffix) and last.get("mimeType") == mime and last.get("byteLength", 0) > 0, last)
            dismiss_toast(page)
        page.locator('.header-actions button[title="偏好设置"]').click()
        page.wait_for_selector("#settings-popover")
        settings_text = page.locator("#settings-popover").inner_text()
        check("d_pdf_settings_section_hidden_on_android", page.locator("#settings-popover .pdf-settings").count() == 0 and "打印 / 另存 PDF" not in settings_text and "代码块自动换行" not in settings_text, settings_text[:220])
        page.locator("#settings-popover .settings-close").click()
        page.wait_for_selector("#settings-popover", state="detached", timeout=5000)

        # e) Phone toolbar geometry and real switching in both directions.
        toolbar_geometry(page, "e_412")
        click_mode(page, "编辑", "rich")
        check("e_edit_mode_switches", page.locator(".mode-switch").get_attribute("data-mode") == "rich")
        click_mode(page, "源码", "source")
        check("e_source_mode_switches", page.locator(".mode-switch").get_attribute("data-mode") == "source" and page.locator(".source-editor-shell .cm-content").count() == 1)
        click_mode(page, "阅读", "read")
        check("e_read_mode_switches_from_source", page.locator(".mode-switch").get_attribute("data-mode") == "read")
        click_mode(page, "编辑", "rich")
        toolbar_geometry(page, "e_412_after_roundtrip")
        save_shot(page, "mobile-edit.png")

        # f) Drawer and night/read screenshots.
        page.locator("button[title='显示文件树']").click()
        page.wait_for_selector(".sidebar .tree-row")
        page.wait_for_timeout(450)
        check("f_drawer_visible_with_backdrop", page.locator(".sidebar").is_visible() and page.locator(".android-drawer-backdrop").is_visible())
        save_shot(page, "mobile-drawer.png")
        page.locator(".android-drawer-backdrop").click(position={"x": 382, "y": 520})
        page.wait_for_selector(".sidebar", state="detached", timeout=5000)
        theme_button = page.locator('.header-actions button[title^="切换主题"]')
        theme_button.click()
        page.wait_for_function("() => document.documentElement.dataset.theme === 'night'", timeout=5000)
        click_mode(page, "阅读", "read")
        page.wait_for_timeout(500)
        check("f_night_reading_screenshot_ready", page.locator(".mode-switch").get_attribute("data-mode") == "read" and page.locator(".milkdown .ProseMirror").get_attribute("contenteditable") == "false")
        save_shot(page, "mobile-night-read.png")
    finally:
        context.close()

    # g) Small 360×780 phone: the same toolbar contract, no squeezed reading button.
    small_context, small = boot(browser, 360, 780)
    try:
        small.wait_for_selector(".sidebar .tree-row", timeout=15000)
        small.locator(".android-drawer-backdrop").click(position={"x": 338, "y": 460})
        small.wait_for_selector(".sidebar", state="detached", timeout=5000)
        small.locator("button[title='显示文件树']").click()
        small.wait_for_selector(".sidebar .tree-row")
        small.locator(".tree-row").filter(has_text="学习资料.md").click()
        small.wait_for_selector(".sidebar", state="detached", timeout=5000)
        wait_rich(small)
        toolbar_geometry(small, "g_360")
        click_mode(small, "阅读", "read")
        toolbar_geometry(small, "g_360_read")
        save_shot(small, "mobile-360-read.png")
        check("g_360_can_enter_read_mode", small.locator(".milkdown .ProseMirror").get_attribute("contenteditable") == "false")
    finally:
        small_context.close()

    # Empty private library: welcome offers a prominent import and a secondary note action.
    empty_context, empty = boot(browser, 412, 915, empty_library=True)
    try:
        empty.wait_for_selector(".welcome .android-import-button", timeout=15000)
        empty.wait_for_function("(lib) => localStorage.getItem('inkstone.workspace.v1') === lib", arg=LIBRARY, timeout=10000)
        import_button = empty.locator(".welcome .android-import-button")
        note_button = empty.locator(".welcome .android-new-note")
        check("h_empty_library_auto_registers_private_workspace", empty.evaluate("() => localStorage.getItem('inkstone.workspace.v1')") == LIBRARY)
        check("h_welcome_android_actions_visible", import_button.is_visible() and note_button.is_visible() and "导入 Markdown 学习资料" in import_button.inner_text() and "新建笔记" in note_button.inner_text(), empty.locator(".welcome-actions").inner_text())
        check("h_welcome_import_is_primary_action", "primary-button" in (import_button.get_attribute("class") or "") and import_button.bounding_box()["height"] >= 46, rect(import_button.bounding_box()))
        note_button.click()
        wait_rich(empty)
        check("h_new_note_opens_editable_draft", "未命名" in (empty.locator(".tab-item.is-active").text_content() or "") and empty.locator(".mode-switch").get_attribute("data-mode") == "rich", empty.locator(".tab-item.is-active").text_content())
    finally:
        empty_context.close()

    # Real-device media queries (pointer: coarse + hover: none) must keep the phone geometry.
    touch_context, touch = boot(browser, 412, 915, touch=True)
    try:
        touch.wait_for_selector(".tree-row", timeout=15000)
        touch.locator(".android-drawer-backdrop").click(position={"x": 382, "y": 520})
        touch.wait_for_selector(".sidebar", state="detached", timeout=5000)
        touch.locator("button[title='显示文件树']").click()
        touch.wait_for_selector(".sidebar .tree-row")
        touch.locator(".tree-row").filter(has_text="学习资料.md").click()
        touch.wait_for_selector(".sidebar", state="detached", timeout=5000)
        wait_rich(touch)
        coarse = touch.evaluate("() => ({coarse:matchMedia('(pointer: coarse)').matches,mobile:matchMedia('(hover: none)').matches})")
        check("i_touch_media_queries_active", coarse.get("coarse") is True and coarse.get("mobile") is True, coarse)
        toolbar_geometry(touch, "i_coarse_412")
        header_geometry = touch.evaluate("""() => {
          const header=document.querySelector('.app-header');
          const buttons=Array.from(header.querySelectorAll('.header-actions button, .command-trigger')).filter(el=>getComputedStyle(el).display !== 'none');
          return {vw:innerWidth,buttons:buttons.map(el=>{const b=el.getBoundingClientRect();return {title:el.title||el.className,left:b.left,right:b.right,width:b.width,height:b.height};})};
        }""")
        header_ok = all(b["left"] >= -0.5 and b["right"] <= header_geometry["vw"] + 0.5 and b["width"] >= 36 and b["height"] >= 36 for b in header_geometry["buttons"])
        check("i_coarse_header_actions_reachable", len(header_geometry["buttons"]) == 4 and header_ok, header_geometry)
    finally:
        touch_context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inkstone Android phone frontend E2E against the inert Tauri mock")
    parser.add_argument("--url", default="http://127.0.0.1:1421")
    args = parser.parse_args()
    URL = args.url.rstrip("/")
    try:
        with sync_playwright() as playwright:
            chromium = playwright.chromium.launch(headless=True)
            try:
                run(chromium)
            finally:
                chromium.close()
    except Exception as exc:  # keep partial evidence and a non-zero exit code
        errors.append(type(exc).__name__ + ": " + str(exc)[:1000])
        check("suite_completed_without_uncaught_exception", False, errors[-1])
    check("no_uncaught_page_errors", len(errors) == 0, errors[:5])
    passed = sum(1 for value in results.values() if value)
    ok = write_results()
    print(f"Android mobile E2E: {passed}/{len(results)} checks passed; results -> {OUT / 'android-ui-results.json'}", flush=True)
    sys.exit(0 if ok else 1)
