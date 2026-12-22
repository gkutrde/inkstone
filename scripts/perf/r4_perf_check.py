"""R4 bundle split + SourceEditor lazy-load/typing smoke test.

Build an isolated frontend first (never write the shared dist/):
  npx vite build --outDir ../analysis/r4-artifacts/w4-perf/dist
Then run:
  python scripts/perf/r4_perf_check.py --label after --compare-baseline ../analysis/r4-artifacts/w4-perf/perf-before.json

The script starts its own Vite preview (default port 1436), injects the inert
Tauri IPC mock, and records results in the sibling analysis/r4-artifacts/w4-perf.
--baseline is only for A/B timing measurements on a build made before the split.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = ROOT / "dist"
ARTIFACTS = ROOT.parent / "analysis" / "r4-artifacts" / "w4-perf"
MOCK = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
WORKSPACE = "C:/r4-perf/workspace"
DOC = WORKSPACE + "/r4-roundtrip.md"
BODY = "# 纸墨之间\n\n这是一份用于 R4 性能检查的文稿。\n\n## 第二节\n\n温润的纸面，清晰的墨色。\n"
STATIC_IMPORT = re.compile(r"\bfrom\s*[\"']\./([^\"']+\.js)[\"']")

PROBE = r"""
(() => {
  const probe = window.__r4Perf = { inputToFrame: [], longTasks: [], seenSourceFallback: false };
  let lastMark = 0;
  const mark = (event) => {
    if (event && (event.isComposing || event.keyCode === 229)) return;
    const at = performance.now();
    if (at - lastMark < 5) return;
    lastMark = at;
    requestAnimationFrame(() => probe.inputToFrame.push(performance.now() - at));
  };
  window.addEventListener("keydown", mark, true);
  window.addEventListener("beforeinput", mark, true);
  try {
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) probe.longTasks.push(entry.duration);
    }).observe({ entryTypes: ["longtask"] });
  } catch (_) {}
  let scans = 0;
  const watchFallback = () => {
    if (document.querySelector(".source-editor-loading")) { probe.seenSourceFallback = true; return; }
    if (document.querySelector(".source-editor-shell .cm-content")) return;
    if (++scans < 600) requestAnimationFrame(watchFallback);
  };
  requestAnimationFrame(watchFallback);
})();
"""


def gzip_bytes(data: bytes) -> int:
    # Level 6 matches the gzip figure reported by Vite on this toolchain.
    return len(gzip.compress(data, compresslevel=6, mtime=0))


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    rank = (len(values) - 1) * pct
    low, high = math.floor(rank), math.ceil(rank)
    value = values[low] if low == high else values[low] + (values[high] - values[low]) * (rank - low)
    return round(value, 3)


def latency_summary(values: list[float]) -> dict:
    return {"samples": len(values), "p50_ms": percentile(values, 0.5), "p95_ms": percentile(values, 0.95), "max_ms": max(values, default=None)}


def inspect_bundle(dist: Path) -> dict:
    html = (dist / "index.html").read_text(encoding="utf-8")
    entry_match = re.search(r'<script[^>]*type="module"[^>]*src="([^"]+)"', html)
    if not entry_match:
        raise RuntimeError("No module entry found in dist/index.html")
    entry_rel = entry_match.group(1).lstrip("/")
    entry_path = dist / entry_rel
    assets = dist / "assets"

    def closure(path: Path, seen: set[Path]) -> list[str]:
        if path in seen:
            return []
        seen.add(path)
        text = path.read_text(encoding="utf-8")
        found = [path.name]
        for relative in STATIC_IMPORT.findall(text):
            child = path.parent / relative
            if child.exists():
                found.extend(closure(child, seen))
        return found

    static_closure = closure(entry_path, set())
    preloads = re.findall(r'<link[^>]*rel="modulepreload"[^>]*href="([^"]+)"', html)
    source_chunks = sorted(p.name for p in assets.glob("SourceEditor-*.js"))
    rich_chunks = sorted(p.name for p in assets.glob("RichEditor-*.js"))
    css_chunks = sorted(assets.glob("*.css"), key=lambda p: p.stat().st_size, reverse=True)
    data = entry_path.read_bytes()
    closure_paths = [assets / name for name in static_closure]
    closure_raw = sum(path.stat().st_size for path in closure_paths)
    closure_gzip = sum(gzip_bytes(path.read_bytes()) for path in closure_paths)
    split_ok = (
        bool(source_chunks)
        and not any(name.startswith(("SourceEditor-", "RichEditor-")) for name in static_closure)
        and not any("SourceEditor-" in name or "RichEditor-" in name for name in preloads)
    )
    return {
        "entry": entry_rel,
        "entry_raw_bytes": len(data),
        "entry_raw_kb": round(len(data) / 1000, 2),
        "entry_gzip_bytes": gzip_bytes(data),
        "entry_gzip_kb": round(gzip_bytes(data) / 1000, 2),
        "entry_static_closure": static_closure,
        "static_closure_raw_bytes": closure_raw,
        "static_closure_gzip_bytes": closure_gzip,
        "html_modulepreloads": preloads,
        "source_editor_chunks": [{"name": name, "raw_bytes": (assets / name).stat().st_size} for name in source_chunks],
        "rich_editor_chunks": [{"name": name, "raw_bytes": (assets / name).stat().st_size} for name in rich_chunks],
        "entry_css": [{"name": p.name, "raw_bytes": p.stat().st_size, "gzip_bytes": gzip_bytes(p.read_bytes())} for p in css_chunks if p.name.startswith("index-")],
        "split_verified": split_ok,
        "entry_has_dynamic_source_reference": "SourceEditor-" in data.decode("utf-8", "ignore"),
        "entry_contains_wordprocessor_runtime": "function patchDocument" in data.decode("utf-8", "ignore"),
    }


def start_preview(dist: Path, port: int, log_path: Path) -> tuple[subprocess.Popen, object]:
    node = shutil.which("node")
    vite = ROOT / "node_modules" / "vite" / "bin" / "vite.js"
    if not node or not vite.exists():
        raise RuntimeError("node or the local Vite CLI is unavailable")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [node, str(vite), "preview", "--outDir", str(dist), "--host", "127.0.0.1", "--port", str(port), "--strictPort", "--clearScreen", "false"],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}/"
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            log.flush()
            raise RuntimeError("vite preview exited before becoming ready; see " + str(log_path))
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return proc, log
        except Exception:
            time.sleep(0.15)
    raise RuntimeError("vite preview did not become ready on " + url)


def stop_preview(proc: subprocess.Popen, log) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    log.close()


def add_mocks(context, page=None) -> None:
    seed = (
        "window.__PERF_FS = " + json.dumps({DOC: BODY}, ensure_ascii=False) + ";"
        "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE) + ";"
        "if (!localStorage.getItem('__r4_perf_seeded')) {"
        " localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE) + ");"
        " localStorage.removeItem('inkstone.drafts.v1');"
        " localStorage.setItem('inkstone.settings.v1', JSON.stringify({autoSave:false,showOutline:true,showSidebar:true,theme:'paper'}));"
        " localStorage.setItem('__r4_perf_seeded','1'); }"
    )
    context.add_init_script(seed + "\n" + MOCK + "\n" + PROBE)


def verify_idle_prewarm(browser, url: str) -> dict:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    add_mocks(context)
    page = context.new_page()
    requests: list[str] = []
    errors: list[str] = []
    page.on("request", lambda request: requests.append(request.url))
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".app", timeout=30000)
    at_dcl = [item for item in requests if "SourceEditor-" in item]
    page.wait_for_timeout(2600)
    later = [item for item in requests if "SourceEditor-" in item]
    timings = page.evaluate("""() => performance.getEntriesByType('resource')
      .filter(entry => entry.name.includes('SourceEditor-'))
      .map(entry => ({name: entry.name.split('/').pop(), startTime: entry.startTime, duration: entry.duration}))""")
    warm = {
        "source_requests_at_domcontentloaded": at_dcl,
        "source_requests_after_idle_wait": len(later),
        "source_resource_timings": timings,
        "no_editor_mounted_during_idle_warmup": page.locator(".cm-content, .milkdown .ProseMirror").count() == 0,
        "page_errors": errors,
    }
    context.close()
    return warm


def run(browser, url: str, strict_split: bool, label: str) -> dict:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    add_mocks(context)
    page = context.new_page()
    requests: list[str] = []
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("request", lambda request: requests.append(request.url))
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
    checks: list[dict] = []

    def check(name: str, ok: bool, detail=None) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".app", timeout=30000)
    initial_source_requests = [item for item in requests if "SourceEditor-" in item]
    check("SourceEditor is not requested synchronously by the entry", not initial_source_requests, initial_source_requests)

    page.locator(".tree-row").filter(has_text="r4-roundtrip.md").first.click(timeout=30000)
    page.wait_for_selector(".milkdown .ProseMirror", state="visible", timeout=45000)
    page.wait_for_timeout(180)
    before_toggle = [item for item in requests if "SourceEditor-" in item]
    cold_switch = not before_toggle
    page.locator(".milkdown .ProseMirror").click()
    started = time.monotonic()
    page.keyboard.press("Control+e")
    page.wait_for_selector(".source-editor-shell .cm-content", state="visible", timeout=20000)
    first_source_ms = round((time.monotonic() - started) * 1000, 1)
    page.wait_for_timeout(350)
    fallback_seen = bool(page.evaluate("() => window.__r4Perf.seenSourceFallback"))
    check("Ctrl+E resolves the lazy SourceEditor without hanging", page.locator(".source-editor-shell .cm-content").count() == 1, {"first_switch_ms": first_source_ms})
    check("SourceEditor has no visible initialization error", page.locator(".editor-error").count() == 0)
    if strict_split:
        check("SourceEditor chunk is actually fetched by the lazy switch/warmup", any("SourceEditor-" in u for u in requests), [u for u in requests if "SourceEditor-" in u])

    accumulated: list[str] = []
    all_samples: list[float] = []
    all_long_tasks: list[float] = []
    rounds: list[dict] = []
    source = page.locator(".source-editor-shell .cm-content")
    source.click()
    page.keyboard.press("Control+End")
    page.wait_for_timeout(120)
    cdp = context.new_cdp_session(page)
    for index in range(1, 4):
        if index > 1:
            page.locator(".milkdown .ProseMirror").click()
            page.keyboard.press("Control+e")
            page.wait_for_selector(".source-editor-shell .cm-content", state="visible", timeout=15000)
            page.wait_for_timeout(200)
            source = page.locator(".source-editor-shell .cm-content")
            source.click()
            page.keyboard.press("Control+End")
            page.wait_for_timeout(100)
        page.evaluate("() => { window.__r4Perf.inputToFrame = []; window.__r4Perf.longTasks = []; }")
        ascii_marker = f"R4A{index}ASCIIpass"
        cjk_marker = f"中文输入第{index}轮"
        pinyin = "r4shurucand"
        ime_marker = f"输入法提交{index}"
        page.keyboard.type(ascii_marker, delay=12)
        page.keyboard.insert_text(cjk_marker)
        cdp.send("Input.imeSetComposition", {"text": pinyin, "selectionStart": len(pinyin), "selectionEnd": len(pinyin)})
        page.wait_for_timeout(140)
        cdp.send("Input.insertText", {"text": ime_marker})
        page.wait_for_timeout(180)
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        probe = page.evaluate("() => ({ samples: window.__r4Perf.inputToFrame.slice(), longTasks: window.__r4Perf.longTasks.slice() })")
        source_text = page.locator(".source-editor-shell .cm-content").inner_text()
        accumulated.extend([ascii_marker, cjk_marker, ime_marker])
        all_samples.extend(probe["samples"])
        all_long_tasks.extend(probe["longTasks"])
        typed_ok = all(marker in source_text for marker in accumulated)
        ime_clean = pinyin not in source_text
        check(f"round {index}: source contains ASCII, Chinese and committed IME text", typed_ok, {"tail": source_text[-160:]})
        check(f"round {index}: IME candidate buffer leaves no duplicate pinyin", ime_clean, {"tail": source_text[-160:]})

        started = time.monotonic()
        page.keyboard.press("Control+e")
        page.wait_for_selector(".milkdown .ProseMirror", state="visible", timeout=20000)
        back_ms = round((time.monotonic() - started) * 1000, 1)
        rich_ok = False
        try:
            page.wait_for_function(
                "(needles) => { const el = document.querySelector('.milkdown .ProseMirror'); return !!el && needles.every(n => (el.innerText || '').includes(n)); }",
                arg=accumulated, timeout=6000,
            )
            rich_ok = True
        except Exception:
            rich_ok = False
        rich_text = page.locator(".milkdown .ProseMirror").inner_text()
        check(f"round {index}: rich editor returns with all content intact", rich_ok and all(marker in rich_text for marker in accumulated), {"rich_tail": rich_text[-200:]})
        page.wait_for_timeout(180)
        rounds.append({
            "round": index,
            "source_to_rich_ms": back_ms,
            "markers": [ascii_marker, cjk_marker, ime_marker],
            "input_samples": len(probe["samples"]),
            "long_tasks": len(probe["longTasks"]),
        })

    page.keyboard.press("Control+s")
    disk_ok = False
    try:
        page.wait_for_function(
            "({ path, needles }) => { const text = String((window.__perfFs && window.__perfFs.files[path]) || ''); return needles.every(n => text.includes(n)); }",
            arg={"path": DOC, "needles": accumulated}, timeout=6000,
        )
        disk_ok = True
    except Exception:
        disk_ok = False
    disk_tail = page.evaluate("(path) => String((window.__perfFs && window.__perfFs.files[path]) || '').slice(-260)", DOC)
    check("saved mock document retains every round marker", disk_ok, disk_tail)
    check("no pageerror during load, IME and three source round-trips", not page_errors, page_errors[:3])
    typing = latency_summary(all_samples)
    typing["long_tasks_over_50ms"] = len(all_long_tasks)
    typing["long_task_max_ms"] = round(max(all_long_tasks), 3) if all_long_tasks else None
    check("input-to-next-frame probe collected samples", typing["samples"] > 0, typing)
    report = {
        "label": label,
        "url": url,
        "cold_source_switch_before_timer": cold_switch,
        "source_requests_before_ctrl_e": before_toggle,
        "initial_source_requests_at_domcontentloaded": initial_source_requests,
        "first_source_switch_ms": first_source_ms,
        "source_loading_fallback_seen": fallback_seen,
        "rounds": rounds,
        "typing": typing,
        "page_errors": page_errors,
        "console_errors": console_errors,
        "checks": checks,
        "ok": all(item["ok"] for item in checks),
    }
    context.close()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="R4 isolated bundle and SourceEditor performance smoke")
    parser.add_argument("--dist", type=Path, default=DEFAULT_DIST)
    parser.add_argument("--port", type=int, default=1436)
    parser.add_argument("--label", default="optimized")
    parser.add_argument("--output", type=Path, default=None, help="output JSON (default: <dist>/r4-perf-report.json)")
    parser.add_argument("--baseline", action="store_true", help="A/B mode for an unsplit before-build; split assertions are informative only")
    parser.add_argument("--compare-baseline", type=Path, help="prior result JSON; >30%% p95 regression is reported as a failure")
    args = parser.parse_args()
    dist = args.dist.resolve()
    if not (dist / "index.html").exists():
        raise SystemExit("dist/index.html not found: " + str(dist))
    output = args.output.resolve() if args.output else (dist / "r4-perf-report.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    bundle = inspect_bundle(dist)
    strict_split = not args.baseline
    proc = log = None
    report: dict = {"label": args.label, "dist": str(dist), "bundle": bundle, "strict_split": strict_split}
    try:
        proc, log = start_preview(dist, args.port, output.parent / f"preview-{args.label}.log")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                ui = run(browser, f"http://127.0.0.1:{args.port}/", strict_split, args.label)
                if strict_split:
                    warm = verify_idle_prewarm(browser, f"http://127.0.0.1:{args.port}/")
                    warm_ok = (
                        not warm["source_requests_at_domcontentloaded"]
                        and warm["source_requests_after_idle_wait"] >= 1
                        and warm["no_editor_mounted_during_idle_warmup"]
                        and not warm["page_errors"]
                    )
                    warm["ok"] = warm_ok
                    if warm["source_resource_timings"]:
                        warm["first_source_resource_start_ms"] = round(warm["source_resource_timings"][0]["startTime"], 2)
                    report["idle_prewarm"] = warm
                else:
                    report["idle_prewarm"] = {"skipped": "baseline build has no separately addressable lazy SourceEditor"}
            finally:
                browser.close()
        report["ui"] = ui
        split_ok = bundle["split_verified"] or not strict_split
        report["bundle"]["split_expectation_met"] = bundle["split_verified"] if strict_split else None
        report["ok"] = bool(ui["ok"] and split_ok and report.get("idle_prewarm", {}).get("ok", True))
        if args.compare_baseline:
            baseline = json.loads(args.compare_baseline.read_text(encoding="utf-8"))
            before = baseline["ui"]["typing"]["p95_ms"]
            after = ui["typing"]["p95_ms"]
            change = round((after / before - 1) * 100, 2) if before and after is not None else None
            regression = bool(change is not None and change > 30)
            report["comparison"] = {
                "baseline_file": str(args.compare_baseline.resolve()),
                "baseline_p95_ms": before,
                "after_p95_ms": after,
                "p95_change_pct": change,
                "regression_over_30_pct": regression,
                "entry_raw_reduction_pct": round((1 - bundle["entry_raw_bytes"] / baseline["bundle"]["entry_raw_bytes"]) * 100, 2),
                "entry_gzip_reduction_pct": round((1 - bundle["entry_gzip_bytes"] / baseline["bundle"]["entry_gzip_bytes"]) * 100, 2),
                "static_closure_raw_reduction_pct": round((1 - bundle["static_closure_raw_bytes"] / baseline["bundle"].get("static_closure_raw_bytes", baseline["bundle"]["entry_raw_bytes"])) * 100, 2),
            }
            report["ok"] = bool(report["ok"] and not regression)
    except Exception as error:
        report["ok"] = False
        report["fatal_error"] = repr(error)
    finally:
        if proc is not None:
            stop_preview(proc, log)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "ok": report.get("ok"), "label": args.label, "bundle": report["bundle"],
        "typing": report.get("ui", {}).get("typing"), "comparison": report.get("comparison"),
        "cold_source_switch_before_timer": report.get("ui", {}).get("cold_source_switch_before_timer"),
        "source_loading_fallback_seen": report.get("ui", {}).get("source_loading_fallback_seen"),
        "rounds": report.get("ui", {}).get("rounds"), "idle_prewarm": report.get("idle_prewarm"),
        "fatal_error": report.get("fatal_error"),
        "failed_checks": [c["name"] for c in report.get("ui", {}).get("checks", []) if not c["ok"]],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
