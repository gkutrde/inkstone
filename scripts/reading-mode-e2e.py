from __future__ import annotations

import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / "analysis" / "reading-mode"
OUT.mkdir(parents=True, exist_ok=True)

WORKSPACE = "C:/reading-e2e"
DOC = WORKSPACE + "/study.md"
DOC2 = WORKSPACE + "/other.md"

SENTENCE = "【阅读前未保存的句子】"
BAD_TEXT = "XYZ不可修改"
FENCE = chr(96) * 3

MARKDOWN = """---
title: 复习资料
---
# 第一章 学习笔记

这是需要复习的重点段落，包含 **粗体重点** 与 [Inkstone](https://example.com) 链接。

| 概念 | 说明 |
| --- | --- |
| 甲 | 内容一 |
| 乙 | 内容二 |

""" + FENCE + "js\nconst answer = 42;\n" + FENCE + "\n" + """

## 1.1 重点概念

信道利用率绝不是越高越好。当利用率超过百分之五十后，时延会迅速上升。

""" + "\n".join(f"第 {i} 行复习笔记：排队论公式与网络时延关系需要反复阅读和记忆。" for i in range(1, 45)) + """

## 1.2 公式与图表

排队论公式 D = D0 / (1 - U) 描述利用率与时延的关系。
"""

results: dict[str, bool] = {}
details: dict[str, object] = {}
all_errors: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    results[name] = bool(ok)
    if detail != "":
        details[name] = detail
    print(("PASS " if ok else "FAIL ") + name + (f" :: {str(detail)[:240]}" if not ok and detail != "" else ""), flush=True)


def boot(browser, url: str):
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    prefs = {"autoSave": False, "showOutline": True, "showSidebar": True, "theme": "paper"}
    seed = (
        "window.__PERF_FS = " + json.dumps({DOC: MARKDOWN, DOC2: "# 第二篇资料\n\n另一篇笔记。\n"}, ensure_ascii=False) + ";"
        "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE) + ";"
        "window.__PERF_DIALOG = null;"
        "localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE) + ");"
        "localStorage.removeItem('inkstone.drafts.v1');"
        "localStorage.setItem('inkstone.settings.v1', " + json.dumps(json.dumps(prefs, ensure_ascii=False), ensure_ascii=False) + ");"
    )
    ctx.add_init_script(seed + "\n" + mock)
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on("pageerror", lambda e: all_errors.append(str(e)[:300]))
    page.goto(url, wait_until="networkidle")
    page.locator(".tree-row").filter(has_text="study.md").click()
    page.wait_for_selector(".milkdown .ProseMirror p", state="attached", timeout=30000)
    page.wait_for_function("() => !document.querySelector('.editor-paper .editor-loading')", timeout=20000)
    page.wait_for_timeout(600)
    return ctx, page


def mode(page) -> str:
    return page.locator(".mode-switch").get_attribute("data-mode") or ""


def switch_mode(page, target: str, label: str) -> None:
    page.get_by_role("button", name=label, exact=True).click()
    page.wait_for_function("(m) => document.querySelector('.mode-switch')?.getAttribute('data-mode') === m", arg=target, timeout=8000)
    if target == "source":
        page.wait_for_selector(".source-editor-shell .cm-content .cm-line", state="attached", timeout=15000)
    else:
        page.wait_for_selector(".milkdown .ProseMirror p", state="attached", timeout=15000)
        page.wait_for_function("() => !document.querySelector('.editor-paper .editor-loading')", timeout=15000)
    page.wait_for_timeout(300)


def saved_content(page) -> str:
    return page.evaluate("(p) => window.__TAURI_INTERNALS__.invoke('read_text_file', { path: p }).then((r) => r.content)", DOC)


def thumb_x(page) -> float:
    return page.evaluate("() => { const t = getComputedStyle(document.querySelector('.mode-switch'), '::before').transform; return t === 'none' ? 0 : new DOMMatrixReadOnly(t).m41; }")


def run_group(name: str, fn) -> None:
    try:
        fn()
    except Exception as exc:
        check(name + "_unexpected_exception", False, str(exc)[:300])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:1420")
    args = parser.parse_args()
    url = args.url

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            def group_a():
                ctx, page = boot(browser, url)
                try:
                    labels = [t.strip() for t in page.locator(".mode-switch button").all_inner_texts()]
                    check("mode_buttons_order_rich_source_read", labels == ["编辑", "源码", "阅读"], labels)
                    x_rich = thumb_x(page)
                    page.evaluate("() => { window.__pmA = document.querySelector('.ProseMirror'); const v = document.querySelector('.editor-viewport'); v.scrollTop = 180; }")
                    scroll_before = page.evaluate("() => document.querySelector('.editor-viewport').scrollTop")
                    switch_mode(page, "read", "阅读")
                    x_read = thumb_x(page)
                    scroll_after = page.evaluate("() => document.querySelector('.editor-viewport').scrollTop")
                    check("rich_to_read_same_instance_and_scroll", page.evaluate("() => window.__pmA === document.querySelector('.ProseMirror')") is True and abs(scroll_after - scroll_before) <= 2, {"before": scroll_before, "after": scroll_after})

                    pm_cs = page.evaluate("""() => {
                      const pm = document.querySelector('.ProseMirror');
                      const p = pm.querySelector('p');
                      const a = pm.querySelector('a[href]');
                      return {
                        editable: pm.getAttribute('contenteditable'),
                        caret: getComputedStyle(pm).caretColor,
                        pCursor: getComputedStyle(p).cursor,
                        aCursor: getComputedStyle(a).cursor,
                        shell: Boolean(pm.closest('.rich-editor-shell.is-readonly')),
                      };
                    }""")
                    check("read_only_and_webpage_cursors", pm_cs["editable"] == "false" and pm_cs["shell"] and pm_cs["pCursor"] == "text" and pm_cs["aCursor"] == "pointer", pm_cs)
                    check("caret_transparent_in_read", pm_cs["caret"] in ("rgba(0, 0, 0, 0)", "transparent"), pm_cs["caret"])
                    check("statusbar_and_undo_redo_read", "阅读模式（只读）" in page.locator(".statusbar").inner_text() and page.get_by_role("button", name="撤销", exact=True).is_disabled() and page.get_by_role("button", name="重做", exact=True).is_disabled())
                    check("frontmatter_view_source_label", page.get_by_role("button", name="在源码中查看", exact=True).is_visible())

                    # Slider source position is middle
                    switch_mode(page, "source", "源码")
                    x_source = thumb_x(page)
                    check("slider_three_positions", x_rich < x_source < x_read and abs((x_source - x_rich) - (x_read - x_source)) <= 2.5, [x_rich, x_source, x_read])

                    # Read-only mutation gauntlet from clean state
                    switch_mode(page, "read", "阅读")
                    before_md = saved_content(page)
                    page.locator(".ProseMirror h1").first.click()
                    page.keyboard.press("End")
                    page.keyboard.type(BAD_TEXT)
                    page.keyboard.press("Enter")
                    page.keyboard.press("Backspace")
                    page.locator(".ProseMirror h1").first.click()
                    page.keyboard.press("Control+a")
                    page.evaluate("() => navigator.clipboard.writeText('剪贴板替换文本')")
                    page.keyboard.press("Control+v")
                    page.keyboard.press("Control+z")
                    page.keyboard.press("Control+Shift+z")
                    page.keyboard.press("Control+y")
                    page.locator(".milkdown-code-block .cm-content").first.click()
                    page.keyboard.type("999")
                    page.get_by_text("内容一", exact=True).first.click()
                    page.keyboard.press("Enter")
                    page.keyboard.press("Shift+F10")
                    page.locator(".statusbar").click()
                    page.wait_for_timeout(300)

                    pm_txt = page.locator(".ProseMirror").inner_text()
                    cm_txt = page.locator(".milkdown-code-block .cm-content").first.inner_text()
                    check("typing_paste_history_blocked", BAD_TEXT not in pm_txt and "剪贴板替换文本" not in pm_txt, pm_txt[:100])
                    check("code_and_table_blocked_no_quickbar", "999" not in cm_txt and "const answer = 42;" in cm_txt and page.locator(".table-quickbar").count() == 0 and page.locator(".milkdown-table-block tr").count() == 3, {"rows": page.locator(".milkdown-table-block tr").count()})
                    check("mode_and_clean_preserved_after_gauntlet", mode(page) == "read" and page.locator(".save-state").inner_text().strip() == "已保存" and saved_content(page) == before_md, {"mode": mode(page), "save": page.locator(".save-state").inner_text()})

                    # Webpage selection + copy without format toolbar
                    page.evaluate("() => document.querySelector('.editor-viewport').scrollTop = 0")
                    page.wait_for_timeout(150)
                    pb = page.locator(".ProseMirror p").filter(has_text="信道利用率绝不是越高越好").first.bounding_box()
                    page.mouse.move(pb["x"] + 5, pb["y"] + pb["height"] / 2)
                    page.mouse.down()
                    page.mouse.move(pb["x"] + min(pb["width"] - 10, 240), pb["y"] + pb["height"] / 2, steps=12)
                    page.mouse.up()
                    page.wait_for_timeout(200)
                    sel = page.evaluate("() => window.getSelection().toString()")
                    page.keyboard.press("Control+c")
                    page.wait_for_timeout(120)
                    clip = page.evaluate("() => navigator.clipboard.readText()")
                    check("webpage_drag_select_and_copy_no_toolbar", len(sel.strip()) >= 4 and clip.strip() == sel.strip() and not page.locator(".milkdown-toolbar").is_visible() and not page.locator(".milkdown-block-handle").is_visible(), {"sel": sel, "clip": clip})
                finally:
                    ctx.close()
            run_group("group_a", group_a)

            def group_b():
                ctx, page = boot(browser, url)
                try:
                    page.evaluate("() => { window.__pmB = document.querySelector('.ProseMirror'); }")
                    page.locator(".ProseMirror h1").first.click()
                    page.keyboard.press("End")
                    page.keyboard.type(SENTENCE)
                    page.wait_for_timeout(400)
                    check("dirty_before_read", page.locator(".save-state").inner_text().strip() != "已保存", page.locator(".save-state").inner_text())
                    switch_mode(page, "read", "阅读")
                    check("dirty_text_visible_in_read", SENTENCE in page.locator(".ProseMirror").inner_text())
                    page.keyboard.press("Control+s")
                    page.wait_for_function("() => document.querySelector('.save-state')?.textContent?.trim() === '已保存'", timeout=8000)
                    check("save_inside_read_persists_to_disk", SENTENCE in saved_content(page))
                    switch_mode(page, "rich", "编辑")
                    same_pm = page.evaluate("() => window.__pmB === document.querySelector('.ProseMirror')")
                    check("rich_read_roundtrip_same_instance", same_pm is True)
                    check("clean_after_save_and_roundtrip", SENTENCE in page.locator(".ProseMirror").inner_text() and page.locator(".save-state").inner_text().strip() == "已保存", page.locator(".save-state").inner_text())
                finally:
                    ctx.close()
            run_group("group_b", group_b)

            def group_c():
                ctx, page = boot(browser, url)
                try:
                    page.keyboard.press("Control+Alt+r")
                    page.wait_for_timeout(350)
                    m1 = mode(page)
                    page.keyboard.press("Control+Alt+r")
                    page.wait_for_timeout(350)
                    m2 = mode(page)
                    check("ctrl_alt_r_toggles_read_rich", m1 == "read" and m2 == "rich", [m1, m2])

                    page.keyboard.press("Control+Alt+r")
                    page.wait_for_timeout(350)
                    page.keyboard.press("Control+f")
                    page.wait_for_selector(".find-bar[data-state='open']")
                    page.get_by_label("查找内容").fill("信道利用率")
                    page.wait_for_timeout(250)
                    count_txt = page.locator(".find-count").inner_text().strip()
                    page.get_by_label("查找内容").press("Enter")
                    page.wait_for_timeout(300)
                    check("find_no_replace_clean", page.locator(".replace-row").count() == 0 and page.get_by_label("替换为").count() == 0 and int(count_txt.split(" ")[0]) >= 1 and page.locator(".save-state").inner_text().strip() == "已保存", count_txt)

                    pb = page.locator(".ProseMirror p").filter(has_text="信道利用率绝不是越高越好").first.bounding_box()
                    page.mouse.move(pb["x"] + 5, pb["y"] + pb["height"] / 2)
                    page.mouse.down()
                    page.mouse.move(pb["x"] + min(pb["width"] - 10, 320), pb["y"] + pb["height"] / 2, steps=10)
                    page.mouse.up()
                    page.wait_for_timeout(150)
                    page.screenshot(path=str(OUT / "after-reading-find.png"))
                    page.screenshot(path=str(OUT / "after-reading.png"))

                    page.get_by_label("查找内容").press("Escape")
                    page.wait_for_timeout(450)
                    stay_read = mode(page) == "read" and page.locator(".find-bar").count() == 0
                    page.keyboard.press("Escape")
                    page.wait_for_function("() => document.querySelector('.mode-switch')?.getAttribute('data-mode') === 'rich'", timeout=5000)
                    check("esc_closes_find_then_exits_read", stay_read and mode(page) == "rich")

                    # Ctrl+E from read -> rich -> source -> rich
                    switch_mode(page, "read", "阅读")
                    page.keyboard.press("Control+e")
                    page.wait_for_function("() => document.querySelector('.mode-switch')?.getAttribute('data-mode') === 'rich'")
                    c1 = mode(page)
                    page.keyboard.press("Control+e")
                    page.wait_for_selector(".source-editor-shell .cm-content .cm-line", state="attached")
                    c2 = mode(page)
                    page.keyboard.press("Control+e")
                    page.wait_for_selector(".milkdown .ProseMirror p", state="attached")
                    page.wait_for_timeout(300)
                    check("ctrl_e_rich_source_preserved", c1 == "rich" and c2 == "source" and mode(page) == "rich", [c1, c2, mode(page)])

                    switch_mode(page, "read", "阅读")
                    page.keyboard.press("Control+k")
                    page.wait_for_selector(".command-dialog[data-state='open']")
                    page.locator(".command-dialog input").first.fill("退出阅读模式")
                    page.wait_for_timeout(250)
                    opt = page.locator("#command-option-toggle-reading-mode")
                    cnt = opt.count()
                    if cnt:
                        opt.first.click()
                    page.wait_for_timeout(800)
                    check("command_center_toggle_read", cnt == 1 and mode(page) == "rich", {"cnt": cnt, "mode": mode(page)})

                    page.keyboard.press("F1")
                    page.wait_for_selector(".shortcut-dialog[data-state='open']")
                    sct = page.locator(".shortcut-dialog").inner_text()
                    check("shortcut_help_has_ctrl_alt_r", "Ctrl Alt R" in sct and "阅读模式" in sct)
                    page.locator(".shortcut-dialog button[title='关闭']").click()
                    page.wait_for_timeout(350)
                finally:
                    ctx.close()
            run_group("group_c", group_c)

            def group_d():
                ctx, page = boot(browser, url)
                try:
                    switch_mode(page, "read", "阅读")
                    page.evaluate("() => { window.__PERF_OPENED_URLS = []; }")
                    page.locator(".ProseMirror p a[href]").first.click()
                    page.wait_for_timeout(400)
                    opened = page.evaluate("() => window.__PERF_OPENED_URLS || []")
                    check("link_opens_external_never_main_window", page.url.startswith(url) and mode(page) == "read" and "https://example.com" in opened and len(ctx.pages) == 1, {"url": page.url, "opened": opened})

                    # Multi-tab isolation (before outline)
                    page.locator(".tree-row").filter(has_text="other.md").click()
                    page.wait_for_selector(".milkdown .ProseMirror p", state="attached")
                    page.wait_for_timeout(500)
                    other_m = mode(page)
                    page.locator(".tab-item").filter(has_text="study.md").click()
                    page.wait_for_selector(".milkdown .ProseMirror p", state="attached")
                    page.wait_for_timeout(500)
                    check("per_tab_mode_isolation_clean", other_m == "rich" and mode(page) == "read" and page.locator(".save-state").inner_text().strip() == "已保存", {"other": other_m, "mode": mode(page), "save": page.locator(".save-state").inner_text().strip()})

                    # Outline jump in read
                    save_before_outline = page.locator(".save-state").inner_text().strip()
                    page.locator(".outline-panel").get_by_text("1.2 公式与图表", exact=False).first.click()
                    page.wait_for_timeout(500)
                    check("outline_jump_in_read_clean", mode(page) == "read" and page.locator(".save-state").inner_text().strip() == "已保存", {"before": save_before_outline, "after": page.locator(".save-state").inner_text().strip()})

                    # Link buttons hidden, frontmatter view source -> read
                    lbtn = page.evaluate("""() => {
                      const e = document.querySelector('.milkdown-link-preview .link-edit-button');
                      const r = document.querySelector('.milkdown-link-preview .link-remove-button');
                      return [e ? getComputedStyle(e).display : 'missing', r ? getComputedStyle(r).display : 'missing'];
                    }""")
                    check("link_edit_remove_buttons_hidden", lbtn == ["none", "none"], lbtn)
                    page.get_by_role("button", name="在源码中查看", exact=True).click()
                    page.wait_for_selector(".source-editor-shell .cm-content .cm-line", state="attached")
                    page.wait_for_timeout(300)
                    src_ok = mode(page) == "source" and "title: 复习资料" in page.locator(".cm-content").inner_text()
                    switch_mode(page, "read", "阅读")
                    check("frontmatter_source_view_and_back_to_read", src_ok and "信道利用率" in page.locator(".ProseMirror").inner_text() and page.locator(".ProseMirror").get_attribute("contenteditable") == "false")

                    # Print directly from read
                    page.evaluate("() => { window.__printed = 0; window.print = () => { window.__printed += 1; }; }")
                    page.keyboard.press("Control+p")
                    page.wait_for_timeout(250)
                    check("print_from_read_direct", page.evaluate("() => window.__printed") == 1 and mode(page) == "read")

                    for _ in range(4):
                        if page.evaluate("() => document.documentElement.dataset.theme") == "night":
                            break
                        page.locator("button[title*='切换主题']").first.click()
                        page.wait_for_timeout(200)
                    page.evaluate("() => { document.querySelector('.editor-viewport').scrollTop = 0; }")
                    page.wait_for_timeout(250)
                    page.screenshot(path=str(OUT / "after-reading-night.png"))

                    page.set_viewport_size({"width": 1024, "height": 768})
                    page.wait_for_timeout(300)
                    fit = page.evaluate("""() => {
                      const ms = document.querySelector('.mode-switch').getBoundingClientRect();
                      const ac = document.querySelector('.document-actions').getBoundingClientRect();
                      return { msRight: ms.right, acLeft: ac.left, vw: window.innerWidth };
                    }""")
                    check("mode_switch_fits_1024", fit["msRight"] <= fit["acLeft"] + 1 and fit["msRight"] <= fit["vw"], fit)
                    page.screenshot(path=str(OUT / "after-reading-1024.png"))
                finally:
                    ctx.close()
            run_group("group_d", group_d)
        finally:
            browser.close()

    check("no_page_errors", len(all_errors) == 0, all_errors[:5])
    failed = [k for k, v in results.items() if not v]
    summary = {"passed": len(results) - len(failed), "total": len(results), "failed": failed, "details": details, "results": results}
    (OUT / "reading-mode-results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps({"passed": summary["passed"], "total": summary["total"], "failed": failed}, ensure_ascii=False), flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
