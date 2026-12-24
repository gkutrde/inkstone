import { invoke } from "@tauri-apps/api/core";
import type { Tab } from "../types";

const DRAFTS_KEY = "inkstone.drafts.v1";
const MAX_BROWSER_DRAFTS = 20;
const MAX_RECOVERY_SNAPSHOTS = 50;

interface RecoverySnapshot {
  schemaVersion: number;
  tabId: string;
  name: string;
  content: string;
  mode: "rich" | "source" | string;
  sourcePath: string | null;
  updatedAtMs: number;
  checksum: string;
}

interface RecoveryList {
  snapshots: RecoverySnapshot[];
  skipped: number;
  directory: string;
}

export interface RecoveryLoadResult {
  tabs: Tab[];
  skipped: number;
  directory: string;
}

export function isDesktopRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window && !("__PERF_FS" in window);
}

/** Browser/Vite fallback only. Desktop drafts come from the Rust recovery store. */
export function loadDrafts(): Tab[] {
  if (isDesktopRuntime()) return [];
  return loadLegacyLocalDrafts();
}

function loadLegacyLocalDrafts(): Tab[] {
  try {
    const raw = localStorage.getItem(DRAFTS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.slice(0, MAX_BROWSER_DRAFTS).flatMap((value): Tab[] => {
      if (!value || typeof value !== "object") return [];
      const item = value as Partial<Tab>;
      if (item.path !== null || typeof item.content !== "string" || !item.content) return [];
      if (typeof item.id !== "string" || !item.id) return [];
      return [{
        id: item.id,
        path: null,
        name: typeof item.name === "string" && item.name.trim() ? item.name : "未命名",
        content: item.content,
        savedContent: "\u0000",
        mode: item.mode === "source" ? "source" : "rich"
      }];
    });
  } catch {
    return [];
  }
}

function persistLegacyLocalDrafts(tabs: Tab[]): boolean {
  try {
    const drafts = tabs
      .filter((tab) => tab.path === null && tab.content.length > 0)
      .slice(0, MAX_BROWSER_DRAFTS)
      .map((tab) => ({ ...tab, savedContent: "\u0000" }));
    if (drafts.length) localStorage.setItem(DRAFTS_KEY, JSON.stringify(drafts));
    else localStorage.removeItem(DRAFTS_KEY);
    return true;
  } catch {
    return false;
  }
}

function snapshotToTab(snapshot: RecoverySnapshot): Tab | null {
  if (snapshot.sourcePath || !snapshot.content) return null;
  if (snapshot.mode !== "rich" && snapshot.mode !== "source") return null;
  return {
    id: snapshot.tabId,
    path: null,
    name: snapshot.name || "未命名",
    content: snapshot.content,
    savedContent: "\u0000",
    mode: snapshot.mode
  };
}

let desktopQueue: Promise<boolean> = Promise.resolve(true);
let desktopRecoveryLoaded = false;
const lastPersisted = new Map<string, string>();

function persistedRecoveryMode(mode: Tab["mode"]): "rich" | "source" {
  // Rust recovery accepts only rich/source and older builds skip unknown modes;
  // recovered unsaved notes reopen editable rather than failing the whole batch.
  return mode === "source" ? "source" : "rich";
}

function signatureOf(tab: Tab): string {
  return persistedRecoveryMode(tab.mode) + "\u0000" + tab.name + "\u0000" + tab.content;
}

async function writeDesktopSnapshots(tabs: Tab[]): Promise<boolean> {
  const drafts = tabs
    .filter((tab) => tab.path === null && tab.content.length > 0)
    .map((tab) => ({ ...tab }));
  if (drafts.length > MAX_RECOVERY_SNAPSHOTS) return false;
  try {
    for (const draft of drafts) {
      const signature = signatureOf(draft);
      if (lastPersisted.get(draft.id) === signature) continue;
      await invoke("save_recovery_snapshot", {
        snapshot: {
          tabId: draft.id,
          name: draft.name || "未命名",
          content: draft.content,
          mode: persistedRecoveryMode(draft.mode),
          sourcePath: null
        }
      });
      lastPersisted.set(draft.id, signature);
    }
    const activeTabIds = drafts.map((draft) => draft.id);
    await invoke("prune_recovery_snapshots", { activeTabIds });
    const active = new Set(activeTabIds);
    for (const id of [...lastPersisted.keys()]) {
      if (!active.has(id)) lastPersisted.delete(id);
    }
    return true;
  } catch (error) {
    console.error("无法写入本机恢复仓", error);
    return false;
  }
}

/**
 * Persist drafts. Desktop writes go through the serialized Rust recovery queue;
 * the synchronous local-storage path remains only for browser-based tests.
 */
export function persistDrafts(tabs: Tab[]): Promise<boolean> {
  if (!isDesktopRuntime()) return Promise.resolve(persistLegacyLocalDrafts(tabs));
  // Never let an early unload/new-draft timer prune snapshots before the
  // recovery index has been read successfully.
  if (!desktopRecoveryLoaded) return Promise.resolve(false);
  const snapshot = tabs
    .filter((tab) => tab.path === null && tab.content.length > 0)
    .map((tab) => ({ ...tab }));
  const run = () => writeDesktopSnapshots(snapshot);
  const next = desktopQueue.then(run, run);
  desktopQueue = next;
  return next;
}

/** Best-effort flush for browser beforeunload; desktop queues the async Rust write. */
export function persistDraftsBestEffortSync(tabs: Tab[]): boolean {
  if (isDesktopRuntime()) {
    if (!desktopRecoveryLoaded) return false;
    void persistDrafts(tabs);
    return true;
  }
  return persistLegacyLocalDrafts(tabs);
}

/** Load desktop drafts from Rust; migrate a legacy localStorage draft once. */
export async function loadRecoveryDrafts(): Promise<RecoveryLoadResult> {
  if (!isDesktopRuntime()) {
    const tabs = loadLegacyLocalDrafts();
    return { tabs, skipped: 0, directory: "" };
  }
  try {
    const listed = await invoke<RecoveryList>("list_recovery_snapshots");
    desktopRecoveryLoaded = true;
    if (listed.snapshots.length > 0 || listed.skipped > 0) {
      const tabs = listed.snapshots.flatMap((snapshot) => {
        const tab = snapshotToTab(snapshot);
        return tab ? [tab] : [];
      });
      for (const tab of tabs) lastPersisted.set(tab.id, signatureOf(tab));
      return { tabs, skipped: listed.skipped, directory: listed.directory };
    }
    const legacy = loadLegacyLocalDrafts();
    if (legacy.length > 0) {
      const migrated = await persistDrafts(legacy);
      if (migrated) {
        localStorage.removeItem(DRAFTS_KEY);
        return { tabs: legacy, skipped: 0, directory: listed.directory };
      }
    }
    return { tabs: [], skipped: 0, directory: listed.directory };
  } catch (error) {
    console.error("无法读取本机恢复仓", error);
    return { tabs: [], skipped: 0, directory: "" };
  }
}
