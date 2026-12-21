from __future__ import annotations
import base64, json, zipfile, io
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / "analysis" / "hardening-features"
OUT.mkdir(parents=True, exist_ok=True)
WORKSPACE = "C:/hardening-workspace"
VALID = "# Mermaid\n\n```mermaid\ngraph TD\n  A[开始] --> B[完成]\n```\n\n正文保持原样。"
INVALID = "```mermaid\ngraph TD\n  A -->\n```"
FORMULA = "行内公式 $E = mc^2$ 保持可读。\n\n$$\n\\frac{a}{b} + \\sqrt{x}\n$$\n\n```mermaid\ngraph LR\n  A --> B\n```"
FILES = {WORKSPACE + "/diagram.md": VALID, WORKSPACE + "/broken.md": INVALID, WORKSPACE + "/formula.md": FORMULA}
checks = {}

def check(name, passed, actual=None):
    checks[name] = {"passed": bool(passed), "actual": actual}

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1180, "height": 900})
    mock = (ROOT / "scripts" / "perf" / "tauri_mock.js").read_text(encoding="utf-8")
    prefs = {"autoSave": False, "showOutline": True, "showSidebar": True, "theme": "paper"}
    seed = ("window.__PERF_FS = " + json.dumps(FILES) + ";"
            "window.__PERF_WORKSPACE = " + json.dumps(WORKSPACE) + ";"
            "window.__PERF_DIALOG = null;"
            "localStorage.setItem('inkstone.workspace.v1', " + json.dumps(WORKSPACE) + ");"
            "localStorage.removeItem('inkstone.drafts.v1');"
            "localStorage.setItem('inkstone.settings.v1', " + json.dumps(json.dumps(prefs)) + ");")
    context.add_init_script(seed + "\n" + mock)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:1420", wait_until="networkidle")

    exported = page.evaluate("""async (md) => {
      const exporter = await import('/src/lib/export-html.ts');
      const warnings = [];
      const html = await exporter.standaloneHtmlWithMermaid('图表与公式', md, null, 'paper', warnings);
      return { html, warnings };
    }""", FORMULA)
    html = exported["html"]
    check("html_exports_mermaid_svg", "<svg" in html and "mermaid-diagram" in html, html[:180])
    check("html_exports_mathml", "<math" in html and "$E = mc^2$" not in html, "mathml" if "<math" in html else html[:300])
    check("html_export_has_no_warnings", exported["warnings"] == [], exported["warnings"])
    check("html_export_keeps_script_csp", "script-src &apos;none&apos;" in html and "<script" not in html, "csp")
    (OUT / "diagram-export.html").write_text(html, encoding="utf-8")

    docx = page.evaluate("""async (md) => {
      const mod = await import('/src/lib/docx-export.ts');
      const result = await mod.buildDocx({title:'formula.md', markdown: md, documentPath:null, workspace:null, theme:'paper'});
      return {bytes: result.bytes, warnings: result.warnings};
    }""", FORMULA)
    check("docx_builds_without_warnings", len(docx["warnings"]) == 0 and len(docx["bytes"]) > 1000, docx["warnings"])
    raw = bytes(docx["bytes"])
    (OUT / "formula.docx").write_bytes(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
        media = [name for name in z.namelist() if name.startswith("word/media/")]
    check("docx_contains_native_omml", "<m:oMath" in xml and "\\frac" not in xml, "m:oMath" if "<m:oMath" in xml else xml[:300])
    check("docx_embeds_mermaid_png", any(name.endswith(".png") for name in media), media)
    svg_bytes = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"><rect width="80" height="40" fill="#336699"/></svg>').decode("ascii")
    svg_docx = page.evaluate("""async (md) => {
      const mod = await import('/src/lib/docx-export.ts');
      const result = await mod.buildDocx({title:'svg.md', markdown: md, documentPath:null, workspace:null, theme:'paper'});
      return {bytes: result.bytes, warnings: result.warnings};
    }""", "![矢量](data:image/svg+xml;base64," + svg_bytes + ")")
    with zipfile.ZipFile(io.BytesIO(bytes(svg_docx["bytes"]))) as z:
        svg_media = [name for name in z.namelist() if name.startswith("word/media/") and not name.endswith("/")]
    check("docx_rasterizes_local_svg", not svg_docx["warnings"] and len(svg_media) == 1, {"warnings": svg_docx["warnings"], "media": svg_media})
    webp_data = page.evaluate("""() => { const c=document.createElement('canvas'); c.width=40; c.height=30; const x=c.getContext('2d'); x.fillStyle='#c33'; x.fillRect(0,0,40,30); return c.toDataURL('image/webp'); }""")
    webp_docx = page.evaluate("""async (md) => {
      const mod = await import('/src/lib/docx-export.ts');
      const result = await mod.buildDocx({title:'webp.md', markdown: md, documentPath:null, workspace:null, theme:'paper'});
      return {bytes: result.bytes, warnings: result.warnings};
    }""", "![位图](" + webp_data + ")")
    with zipfile.ZipFile(io.BytesIO(bytes(webp_docx["bytes"]))) as z:
        webp_media = [name for name in z.namelist() if name.startswith("word/media/") and not name.endswith("/")]
    check("docx_rasterizes_local_webp", not webp_docx["warnings"] and len(webp_media) == 1, {"warnings": webp_docx["warnings"], "media": webp_media})

    row = page.locator(".tree-row").filter(has_text="diagram.md").first
    row.click()
    page.wait_for_selector(".milkdown .ProseMirror", timeout=30000)
    page.wait_for_selector(".mermaid-preview[data-state='ready'] svg", timeout=40000)
    preview = page.locator(".mermaid-preview[data-state='ready']").first
    check("editor_renders_mermaid_preview", preview.locator("svg").count() == 1 and preview.locator(".mermaid-preview-label").text_content() == "Mermaid 预览" and "开始" in preview.inner_text() and "完成" in preview.inner_text(), preview.inner_text()[:120])
    check("editor_keeps_mermaid_source", "```mermaid" in page.evaluate("() => window.__inkTest.activeTab().content"), page.evaluate("() => window.__inkTest.activeTab().content")[:120])
    page.screenshot(path=str(OUT / "mermaid-preview.png"))

    page.locator(".tree-row").filter(has_text="broken.md").first.click()
    page.wait_for_selector(".milkdown .ProseMirror", timeout=30000)
    page.wait_for_selector(".mermaid-preview[data-state='error']", timeout=40000)
    error_text = page.locator(".mermaid-preview[data-state='error']").first.inner_text()
    check("invalid_mermaid_shows_inline_error", "无法渲染" in error_text and "源码会原样保存" in error_text, error_text[:180])

    page.locator("button[aria-controls='settings-popover']").click()
    page.wait_for_selector("#settings-popover")
    panel = page.locator("#settings-popover").inner_text()
    check("settings_expose_backup_and_pdf_controls", "保存前文件备份" in panel and "打印 / 另存 PDF" in panel and "代码块自动换行" in panel, panel[-240:])
    check("no_page_errors", not errors, errors)

    browser.close()

report = {"checks": checks, "passed": sum(1 for v in checks.values() if v["passed"]), "total": len(checks)}
(OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
for name, value in checks.items():
    print(("PASS" if value["passed"] else "FAIL"), name, "" if value["passed"] else str(value["actual"])[:300])
print("TOTAL", report["passed"], "/", report["total"])
raise SystemExit(0 if report["passed"] == report["total"] else 1)
