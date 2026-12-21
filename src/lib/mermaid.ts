import DOMPurify from "dompurify";
import type { ThemeName } from "../types";

type MermaidApi = typeof import("mermaid")["default"];

let loader: Promise<MermaidApi> | null = null;
let sequence = 0;

async function getMermaid(theme: ThemeName): Promise<MermaidApi> {
  if (!loader) loader = import("mermaid").then((module) => module.default);
  const mermaid = await loader;
  const dark = theme === "night";
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    suppressErrorRendering: true,
    htmlLabels: false,
    theme: dark ? "dark" : "default",
    fontFamily: '"Segoe UI Variable", "Microsoft YaHei UI", sans-serif',
    themeVariables: dark
      ? { background: "#1c1c1e", primaryColor: "#2c2c2e", primaryTextColor: "#f2f2f7", primaryBorderColor: "#636366", lineColor: "#aeaeb2", secondaryColor: "#3a3a3c", tertiaryColor: "#242426" }
      : { background: "#ffffff", primaryColor: "#e9f0ff", primaryTextColor: "#1c1c1e", primaryBorderColor: "#8fa8de", lineColor: "#55565b", secondaryColor: "#f2f2f7", tertiaryColor: "#f7f7fa" },
    flowchart: { htmlLabels: false, useMaxWidth: true, curve: "basis" },
    sequence: { useMaxWidth: true },
    gantt: { useMaxWidth: true },
    class: { htmlLabels: false }
  });
  return mermaid;
}

export function sanitizeMermaidSvg(svg: string): string {
  return DOMPurify.sanitize(svg, {
    USE_PROFILES: { svg: true, svgFilters: true },
    // Mermaid 11 renders node labels inside foreignObject even with htmlLabels:false.
    // DOMPurify sanitizes the HTML inside it; active-content tags/attributes stay blocked.
    FORBID_TAGS: ["script", "iframe", "object", "embed", "form"],
    FORBID_ATTR: ["onclick", "onerror", "onload", "onmouseover", "onfocus"]
  });
}

async function renderMermaidRaw(source: string, theme: ThemeName): Promise<string> {
  const text = source.trim();
  if (!text) throw new Error("Mermaid 图表内容为空");
  if (text.length > 100_000) throw new Error("Mermaid 图表超过 100 KB 上限");
  const mermaid = await getMermaid(theme);
  const id = "inkstone-mermaid-" + (++sequence);
  const result = await mermaid.render(id, text);
  return result.svg;
}

/** Render Mermaid through the application's lazy chunk. Input stays source text. */
export async function renderMermaidSvg(source: string, theme: ThemeName): Promise<string> {
  return sanitizeMermaidSvg(await renderMermaidRaw(source, theme));
}

export interface RasterDiagram {
  bytes: Uint8Array;
  width: number;
  height: number;
}

/** Rasterize a sanitized SVG locally for DOCX embedding; no network is used. */
export async function renderMermaidPng(source: string, theme: ThemeName): Promise<RasterDiagram> {
  const svg = await renderMermaidSvg(source, theme);
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const element = new Image();
      const timer = window.setTimeout(() => reject(new Error("图表光栅化超时")), 8000);
      element.onload = () => {
        window.clearTimeout(timer);
        resolve(element);
      };
      element.onerror = () => {
        window.clearTimeout(timer);
        reject(new Error("图表 SVG 无法光栅化"));
      };
      element.src = url;
    });
    const naturalWidth = Math.max(1, image.naturalWidth || 1200);
    const naturalHeight = Math.max(1, image.naturalHeight || 800);
    const scale = Math.min(2, 1800 / naturalWidth);
    const width = Math.max(1, Math.round(naturalWidth * scale));
    const height = Math.max(1, Math.round(naturalHeight * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("当前 WebView 不支持图表光栅化");
    context.fillStyle = theme === "night" ? "#1c1c1e" : "#ffffff";
    context.fillRect(0, 0, width, height);
    context.drawImage(image, 0, 0, width, height);
    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob((value) => value ? resolve(value) : reject(new Error("图表 PNG 编码失败")), "image/png");
    });
    return { bytes: new Uint8Array(await blob.arrayBuffer()), width, height };
  } finally {
    URL.revokeObjectURL(url);
  }
}
