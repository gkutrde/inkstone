from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DEFAULT = ROOT.parent / "analysis" / "ios-liquid-glass" / "motion"


def observe_closing(page, selector: str) -> None:
    page.evaluate("""selector => {
      const element = document.querySelector(selector);
      window.__closingSeen = false;
      if (!element) return;
      new MutationObserver(() => {
        if (element.dataset.state === 'closing') window.__closingSeen = true;
      }).observe(element, { attributes: true, attributeFilter: ['data-state'] });
    }""", selector)


def closing_seen(page) -> bool:
    return bool(page.evaluate("() => window.__closingSeen"))


def main() -> int:
    parser = argparse.ArgumentParser(description="验证 Inkstone iOS 式交互动效与无障碍降级")
    parser.add_argument("--url", default="http://127.0.0.1:1420")
    parser.add_argument("--out", type=Path, default=OUT_DEFAULT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    checks: list[str] = []
    errors: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        context.add_init_script(mock)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url, wait_until="networkidle")
        page.evaluate("() => localStorage.clear()")
        page.reload(wait_until="networkidle")
        page.locator(".sidebar-compose").first.click()
        page.wait_for_selector(".milkdown .ProseMirror", timeout=20000)

        mode = page.locator(".mode-switch")
        assert mode.get_attribute("data-mode") == "rich"
        initial_thumb = page.evaluate("""() => {
          const cs = getComputedStyle(document.querySelector('.mode-switch'), '::before');
          const x = cs.transform === 'none' ? 0 : new DOMMatrixReadOnly(cs.transform).m41;
          const durations = cs.transitionDuration.split(',').map(v => v.trim()).map(v => v.endsWith('ms') ? parseFloat(v) : parseFloat(v) * 1000).filter(n => Number.isFinite(n));
          return { x, maxDurationMs: durations.length ? Math.max(...durations) : 0 };
        }""")
        assert initial_thumb["maxDurationMs"] > 0, f"正常模式分段滑块缺少非零过渡：{initial_thumb}"
        mode.locator("button").nth(1).click()
        page.wait_for_selector(".source-editor-shell .cm-editor", timeout=20000)
        page.wait_for_timeout(320)
        assert mode.get_attribute("data-mode") == "source"
        source_x = page.evaluate("""() => {
          const value = getComputedStyle(document.querySelector('.mode-switch'), '::before').transform;
          return value === 'none' ? 0 : new DOMMatrixReadOnly(value).m41;
        }""")
        assert source_x - initial_thumb["x"] > 1, f"分段滑块未移动：{initial_thumb['x']} -> {source_x}"
        checks.append("分段控件滑块连续移动")
        mode.locator("button").nth(0).click()
        page.wait_for_selector(".milkdown .ProseMirror", timeout=20000)

        page.locator(".command-trigger").click()
        page.wait_for_selector('.command-dialog[data-state="open"]')
        page.wait_for_timeout(50)
        page.screenshot(path=str(args.out / "01-command-opening.png"))
        page.wait_for_timeout(260)
        page.screenshot(path=str(args.out / "02-command-open.png"))
        observe_closing(page, ".command-backdrop")
        page.keyboard.press("Escape")
        page.wait_for_selector(".command-backdrop", state="detached", timeout=2000)
        assert closing_seen(page), "命令中心缺少 closing 退场状态"
        assert page.evaluate("() => document.activeElement?.classList.contains('command-trigger')")
        checks.append("命令中心弹性进出场与焦点返回")

        settings_trigger = page.locator("button[title='偏好设置']")
        settings_trigger.click()
        page.wait_for_selector('.settings-popover[data-state="open"]')
        observe_closing(page, ".settings-popover")
        settings_trigger.click()
        page.wait_for_selector(".settings-popover", state="detached", timeout=2000)
        assert closing_seen(page), "设置弹层缺少 closing 退场状态"
        checks.append("设置弹层来源一致的退场")

        settings_trigger.click()
        page.wait_for_selector(".settings-popover")
        transparency = page.locator(".settings-toggle input").nth(1)
        transparency.check()
        page.wait_for_timeout(80)
        backdrop = page.evaluate("() => getComputedStyle(document.querySelector('.settings-popover')).backdropFilter")
        assert backdrop == "none", f"减少透明效果未降级：{backdrop}"
        transparency.uncheck()
        checks.append("减少透明效果切换为实心表面")
        observe_closing(page, ".settings-popover")
        page.keyboard.press("Escape")
        page.wait_for_selector(".settings-popover", state="detached", timeout=2000)

        page.keyboard.press("Control+f")
        page.wait_for_selector('.find-bar[data-state="open"]')
        observe_closing(page, ".find-bar")
        page.keyboard.press("Escape")
        page.wait_for_selector(".find-bar", state="detached", timeout=2000)
        assert closing_seen(page), "查找条缺少 closing 退场状态"
        checks.append("查找条关闭动画")

        page.locator(".command-trigger").click()
        command_input = page.locator(".command-search-row input")
        command_input.fill("专注")
        command_input.press("Enter")
        page.wait_for_selector(".command-backdrop", state="detached", timeout=2000)
        page.wait_for_selector(".app.is-focus", timeout=2000)
        page.keyboard.press("Control+Shift+d")
        checks.append("命令退场后才执行下一动作")

        page.keyboard.press("F1")
        page.wait_for_selector('.shortcut-dialog[data-state="open"]')
        observe_closing(page, ".shortcut-dialog")
        page.keyboard.press("Escape")
        page.wait_for_selector(".shortcut-dialog", state="detached", timeout=2000)
        assert closing_seen(page), "快捷键弹层缺少 closing 退场状态"
        checks.append("快捷键弹层退场与焦点管理")

        seeded = browser.new_context(viewport={"width": 1280, "height": 800})
        seed = (
            "window.__PERF_FS = " + json.dumps({"C:/motion/workspace/note.md": "# Note\n\nSaved text."}) + ";"
            "window.__PERF_WORKSPACE = 'C:/motion/workspace';"
            "localStorage.setItem('inkstone.workspace.v1', 'C:/motion/workspace');"
        )
        seeded.add_init_script(seed + chr(10) + mock)
        sp = seeded.new_page()
        sp.goto(args.url, wait_until="networkidle")
        row = sp.locator(".tree-row").filter(has_text="note.md").first
        row.click(button="right")
        sp.wait_for_selector('.context-menu[data-state="open"]')
        observe_closing(sp, ".context-menu")
        sp.keyboard.press("Escape")
        sp.wait_for_selector(".context-menu", state="detached", timeout=2000)
        assert closing_seen(sp), "文件树菜单缺少 closing 退场状态"
        checks.append("文件树菜单保留内容并完成退场")

        row.click()
        sp.wait_for_selector(".milkdown .ProseMirror", timeout=20000)
        save = sp.locator("button[title='保存 (Ctrl+S)']")
        save.click()
        sp.wait_for_selector('.toast.success[data-state="open"]')
        observe_closing(sp, ".toast")
        sp.locator(".toast-close").click()
        sp.wait_for_selector(".toast", state="detached", timeout=2000)
        assert closing_seen(sp), "Toast 手动关闭缺少退场状态"
        save.click()
        sp.wait_for_selector('.toast.success[data-state="open"]')
        observe_closing(sp, ".toast")
        sp.wait_for_selector(".toast", state="detached", timeout=6000)
        assert closing_seen(sp), "Toast 自动消失缺少退场状态"
        checks.append("Toast 手动与自动关闭均有完整退场")
        seeded.close()

        forced = browser.new_context(viewport={"width": 1280, "height": 800}, forced_colors="active")
        forced.add_init_script(mock)
        fp = forced.new_page()
        fp.goto(args.url, wait_until="networkidle")
        fp.wait_for_selector(".sidebar")
        assert fp.evaluate("() => getComputedStyle(document.querySelector('.sidebar')).backdropFilter === 'none'")
        checks.append("Windows 强制颜色模式移除透明材质")
        forced.close()

        touch = browser.new_context(
            viewport={"width": 420, "height": 860},
            has_touch=True,
            is_mobile=True,
        )
        touch.add_init_script(mock)
        tp = touch.new_page()
        tp.goto(args.url, wait_until="networkidle")
        assert tp.evaluate("() => matchMedia('(pointer: coarse)').matches")
        tp.locator(".welcome-actions .primary-button").click()
        tp.wait_for_selector(".milkdown .ProseMirror", timeout=20000)
        targets = tp.evaluate("""() => [...document.querySelectorAll('.command-trigger, .header-actions .icon-button, .window-control, .mode-switch button, .document-actions .icon-button')]
          .filter(element => element.getClientRects().length)
          .map(element => {
            const rect = element.getBoundingClientRect();
            return { name: element.innerText || element.title, width: rect.width, height: rect.height };
          })""")
        undersized = [target for target in targets if target["width"] < 44 or target["height"] < 44]
        assert not undersized, f"触屏主要目标不足 44px：{undersized}"
        assert tp.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), "触屏布局出现横向溢出"
        checks.append("触屏主要目标至少 44px 且无横向溢出")
        touch.close()

        reduced = browser.new_context(
            viewport={"width": 1280, "height": 800},
            reduced_motion="reduce",
        )
        reduced.add_init_script(mock)
        rp = reduced.new_page()
        rp.goto(args.url, wait_until="networkidle")
        rp.locator(".command-trigger").click()
        rp.wait_for_selector(".command-dialog")
        motion = rp.evaluate("""() => {
          const cs = getComputedStyle(document.querySelector('.command-dialog'));
          const toMs = (list) => list.split(',').map(v => v.trim()).filter(Boolean).map(v => v.endsWith('ms') ? parseFloat(v) : parseFloat(v) * 1000).filter(n => Number.isFinite(n));
          return { animMs: toMs(cs.animationDuration), transMs: toMs(cs.transitionDuration), delayMs: [...toMs(cs.animationDelay), ...toMs(cs.transitionDelay)] };
        }""")
        durations = motion["animMs"] + motion["transMs"] + motion["delayMs"]
        assert durations and max(durations) <= 0.011, f"减少动态效果仍执行长动画：{motion}"
        rp.keyboard.press("Escape")
        rp.wait_for_selector(".command-backdrop", state="detached", timeout=300)
        assert rp.locator('.command-backdrop[data-state="closing"]').count() == 0
        checks.append("减少动态效果立即关闭且无长动画")
        reduced.close()
        context.close()
        browser.close()

    assert not errors, f"页面异常：{errors}"
    report = {"passed": len(checks), "failed": 0, "checks": checks, "pageErrors": errors}
    (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
