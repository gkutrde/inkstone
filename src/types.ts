export interface FileNode {
  name: string;
  path: string;
  isDir: boolean;
  children: FileNode[];
}

export interface SearchHit {
  name: string;
  path: string;
  snippet: string;
  line: number;
  matchCount: number;
}

export interface SearchResponse {
  items: SearchHit[];
  truncated: boolean;
  skipped: number;
  truncatedReason: "result_limit" | "byte_budget" | "time_budget" | null;
  cancelled: boolean;
  bytesScanned: number;
  elapsedMs: number;
  skippedOversized: number;
  skippedUnreadable: number;
  skippedPath: number;
}

export interface TextDocument {
  path: string;
  name: string;
  content: string;
  modifiedMs: number;
  size: number;
  /** SHA-256 of the UTF-8 bytes exactly as read from disk. */
  contentHash?: string;
}

export type EditorMode = "rich" | "read" | "source";
export type ThemeName = "paper" | "sepia" | "night";

export interface Tab {
  id: string;
  path: string | null;
  name: string;
  content: string;
  savedContent: string;
  mode: EditorMode;
  modifiedMs?: number;
  size?: number;
  contentHash?: string;
}

export interface OutlineItem {
  text: string;
  level: number;
  line: number;
}

export interface Settings {
  theme: ThemeName;
  fontSize: number;
  measure: number;
  showSidebar: boolean;
  showOutline: boolean;
  autoSave: boolean;
  reduceTransparency: boolean;
  fileBackups: boolean;
  backupRetention: number;
  pdfPageSize: "a4" | "letter" | "a5";
  pdfMarginMm: number;
  pdfWrapCode: boolean;
}

export interface SaveResult {
  modifiedMs: number;
  size: number;
  contentHash?: string;
}

export interface StorageInfo {
  recovery: { directory: string; count: number; bytes: number };
  backups: { directory: string; count: number; bytes: number };
  diagnostics: { directory: string; currentLog: string; rotatedLog: string; bytes: number };
}
