import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { isImeKeyEvent } from "../lib/keyboard";
import {
  AlertCircle,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  FilePlus2,
  FileText,
  Folder,
  FolderOpen,
  FolderPlus,
  HardDrive,
  MoreHorizontal,
  PanelLeftClose,
  Pencil,
  RefreshCw,
  Search,
  ShieldCheck,
  Trash2,
  X
} from "./IosIcons";
import type { FileNode, SearchResponse } from "../types";
import { cancelSearch, searchWorkspace } from "../lib/api";
import { baseName, normalizeSlashes } from "../lib/path";
import { useMenuA11y } from "../lib/useMenuA11y";
import { useAnimatedPresence } from "../lib/useAnimatedClose";

interface SidebarProps {
  workspace: string | null;
  tree: FileNode[];
  activePath: string | null;
  onOpenFolder: () => void;
  openFolderLabel?: string;
  onNewDocument: () => void;
  onPickFile: () => void;
  onOpenFile: (path: string) => void;
  onRefresh: () => void;
  onCreateFile: (parent: string) => void;
  onCreateFolder: (parent: string) => void;
  onRename: (node: FileNode) => void;
  onTrash: (node: FileNode) => void;
  onReveal: (node: FileNode) => void;
  onClose: () => void;
  recent?: { path: string; name: string; at: number }[];
  onOpenRecent?: (path: string) => void;
  recoveryCount?: number | null;
  onOpenRecovery?: () => void;
  fileBackups?: boolean;
}

interface MenuState {
  x: number;
  y: number;
  node: FileNode;
}

interface VisibleEntry {
  node: FileNode;
  depth: number;
  parentPath: string | null;
}

function flattenVisible(nodes: FileNode[], expanded: Set<string>, depth = 0, parentPath: string | null = null): VisibleEntry[] {
  return nodes.flatMap((node) => {
    const current = { node, depth, parentPath };
    if (!node.isDir || !expanded.has(node.path)) return [current];
    return [current, ...flattenVisible(node.children, expanded, depth + 1, node.path)];
  });
}

function TreeRowView({
  node,
  depth,
  activePath,
  focusedPath,
  expanded,
  onToggle,
  onOpen,
  onContextMenu,
  onFocus
}: {
  node: FileNode;
  depth: number;
  activePath: string | null;
  focusedPath: string | null;
  expanded: Set<string>;
  onToggle: (path: string) => void;
  onOpen: (path: string) => void;
  onContextMenu: (event: React.SyntheticEvent, node: FileNode) => void;
  onFocus: (path: string) => void;
}) {
  const isOpen = expanded.has(node.path);
  const active = activePath === node.path;
  return (
    <>
      <div
        className={"tree-row" + (active ? " is-active" : "")}
        style={{ paddingLeft: 10 + depth * 16 }}
        data-path={node.path}
        data-depth={depth}
        onClick={() => (node.isDir ? onToggle(node.path) : onOpen(node.path))}
        onContextMenu={(event) => onContextMenu(event, node)}
        onFocus={() => onFocus(node.path)}
        role="treeitem"
        aria-expanded={node.isDir ? isOpen : undefined}
        aria-selected={active}
        tabIndex={focusedPath === node.path ? 0 : -1}
      >
        {Array.from({ length: depth }, (_, level) => (
          <span key={level} className="tree-guide" style={{ left: 16 + level * 16 }} aria-hidden="true" />
        ))}
        <span className={"tree-chevron" + (node.isDir && isOpen ? " is-open" : "")} aria-hidden="true">
          {node.isDir ? <ChevronRight size={13} /> : null}
        </span>
        <span className="tree-icon" aria-hidden="true">
          {node.isDir ? (isOpen ? <FolderOpen size={14} /> : <Folder size={14} />) : <FileText size={14} />}
        </span>
        <span className="tree-name" title={node.path}>{node.name}</span>
        <button
          className="tree-more"
          title="更多操作"
          aria-label={"更多操作：" + node.name}
          onClick={(event) => {
            event.stopPropagation();
            onContextMenu(event, node);
          }}
        >
          <MoreHorizontal size={14} />
        </button>
      </div>
      {node.isDir && isOpen && node.children.map((child) => (
        <TreeRowView
          key={child.path}
          node={child}
          depth={depth + 1}
          activePath={activePath}
          focusedPath={focusedPath}
          expanded={expanded}
          onToggle={onToggle}
          onOpen={onOpen}
          onContextMenu={onContextMenu}
          onFocus={onFocus}
        />
      ))}
    </>
  );
}

// A row only needs to re-render when its own presentation changes. Open folders
// must still receive a changed expansion set so their visible descendants update.
const TreeRow = memo(TreeRowView, (previous, next) => {
  if (
    previous.node !== next.node ||
    previous.depth !== next.depth ||
    previous.activePath !== next.activePath ||
    previous.focusedPath !== next.focusedPath ||
    previous.onToggle !== next.onToggle ||
    previous.onOpen !== next.onOpen ||
    previous.onContextMenu !== next.onContextMenu ||
    previous.onFocus !== next.onFocus
  ) return false;
  const wasOpen = previous.node.isDir && previous.expanded.has(previous.node.path);
  const isOpen = next.node.isDir && next.expanded.has(next.node.path);
  if (wasOpen !== isOpen) return false;
  return !wasOpen || previous.expanded === next.expanded;
});

function Sidebar({
  workspace,
  tree,
  activePath,
  onOpenFolder,
  openFolderLabel = "切换工作区",
  onNewDocument,
  onPickFile,
  onOpenFile,
  onRefresh,
  onCreateFile,
  onCreateFolder,
  onRename,
  onTrash,
  onReveal,
  onClose,
  recent,
  onOpenRecent,
  recoveryCount,
  onOpenRecovery,
  fileBackups = true
}: SidebarProps) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [focusedPath, setFocusedPath] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchNonce, setSearchNonce] = useState(0);
  const searchRequestSequence = useRef(0);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const openFileRef = useRef(onOpenFile);
  const [menu, setMenu] = useState<MenuState | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuPresence = useAnimatedPresence(Boolean(menu));
  const lastMenuRef = useRef<MenuState | null>(null);
  useMenuA11y(menuRef, () => setMenu(null), Boolean(menu) && menuPresence.present);

  useEffect(() => {
    if (menu) lastMenuRef.current = menu;
  }, [menu]);
  useEffect(() => {
    openFileRef.current = onOpenFile;
  }, [onOpenFile]);
  // Keep the memoized tree stable even while the parent supplies inline handlers.
  const openFile = useCallback((path: string) => openFileRef.current(path), []);
  const visibleMenu = menu ?? lastMenuRef.current;

  const workspaceName = workspace ? baseName(workspace) : "未打开工作区";
  const visibleNodes = useMemo(() => flattenVisible(tree, expanded), [tree, expanded]);

  useEffect(() => {
    if (!workspace) {
      setExpanded(new Set());
      return;
    }
    setExpanded((current) => {
      if (current.size > 0) return current;
      const next = new Set<string>();
      tree.filter((node) => node.isDir).forEach((node) => next.add(node.path));
      return next;
    });
  }, [workspace, tree]);

  useEffect(() => {
    setFocusedPath((current) => {
      if (activePath && visibleNodes.some((entry) => entry.node.path === activePath)) return activePath;
      if (current && visibleNodes.some((entry) => entry.node.path === current)) return current;
      return visibleNodes[0]?.node.path ?? null;
    });
  }, [activePath, visibleNodes]);

  useEffect(() => {
    if (!workspace || !query.trim()) {
      setResults(null);
      setSearching(false);
      setSearchError(null);
      return;
    }
    let disposed = false;
    let requestId: string | null = null;
    setSearching(true);
    setSearchError(null);
    const timer = window.setTimeout(() => {
      requestId = "search-" + Date.now() + "-" + (++searchRequestSequence.current);
      const activeRequest = requestId;
      void searchWorkspace(workspace, query.trim(), activeRequest)
        .then((matches) => {
          if (!disposed && !matches.cancelled) setResults(matches);
        })
        .catch((reason) => {
          if (!disposed) {
            setResults({
              items: [], truncated: false, skipped: 0, truncatedReason: null, cancelled: false,
              bytesScanned: 0, elapsedMs: 0, skippedOversized: 0, skippedUnreadable: 0, skippedPath: 0
            });
            setSearchError(reason instanceof Error ? reason.message : String(reason));
          }
        })
        .finally(() => {
          if (!disposed && requestId === activeRequest) setSearching(false);
        });
    }, 280);
    return () => {
      disposed = true;
      window.clearTimeout(timer);
      if (requestId) void cancelSearch(requestId);
    };
  }, [workspace, query, searchNonce]);

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    const blockShortcuts = (event: KeyboardEvent) => {
      if (isImeKeyEvent(event)) return;
      if (event.ctrlKey || event.metaKey) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    window.addEventListener("mousedown", close);
    window.addEventListener("resize", close);
    document.addEventListener("keydown", blockShortcuts, true);
    return () => {
      window.removeEventListener("mousedown", close);
      window.removeEventListener("resize", close);
      document.removeEventListener("keydown", blockShortcuts, true);
    };
  }, [menu]);

  const toggle = useCallback((path: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  }, []);

  const focusTreeRow = (path: string) => {
    setFocusedPath(path);
    window.requestAnimationFrame(() => {
      const row = Array.from(document.querySelectorAll<HTMLElement>(".tree-row"))
        .find((element) => element.dataset.path === path);
      row?.focus();
    });
  };

  const handleTreeKeyDown = (event: React.KeyboardEvent) => {
    if (isImeKeyEvent(event)) return;
    if ((event.target as HTMLElement).closest("button, a, input")) return;
    const row = (event.target as HTMLElement).closest<HTMLElement>(".tree-row");
    if (!row || !visibleNodes.length) return;
    const path = row.dataset.path;
    if (!path) return;
    const index = visibleNodes.findIndex((entry) => entry.node.path === path);
    if (index < 0) return;
    const entry = visibleNodes[index];
    const { node } = entry;
    const isOpen = expanded.has(path);

    if (event.key === "F10" && event.shiftKey || event.key === "ContextMenu") {
      event.preventDefault();
      openContextMenu(event, node);
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const nextIndex = event.key === "ArrowDown"
        ? Math.min(visibleNodes.length - 1, index + 1)
        : Math.max(0, index - 1);
      focusTreeRow(visibleNodes[nextIndex].node.path);
    } else if (event.key === "Home") {
      event.preventDefault();
      focusTreeRow(visibleNodes[0].node.path);
    } else if (event.key === "End") {
      event.preventDefault();
      focusTreeRow(visibleNodes[visibleNodes.length - 1].node.path);
    } else if (event.key === "ArrowRight" && node.isDir) {
      event.preventDefault();
      if (!isOpen) toggle(path);
      else if (node.children[0]) focusTreeRow(node.children[0].path);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      if (node.isDir && isOpen) toggle(path);
      else if (entry.parentPath) focusTreeRow(entry.parentPath);
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (node.isDir) toggle(path);
      else onOpenFile(path);
    }
  };

  const openContextMenu = useCallback((event: React.SyntheticEvent, node: FileNode) => {
    event.preventDefault();
    event.stopPropagation();
    const mouse = event as React.MouseEvent;
    const keyboard = !mouse.clientX && !mouse.clientY;
    const focusedRow = keyboard
      ? (document.activeElement as HTMLElement | null)?.closest<HTMLElement>(".tree-row")
      : null;
    const rect = (focusedRow ?? event.currentTarget as HTMLElement).getBoundingClientRect();
    const width = 220;
    const height = node.isDir ? 226 : 184;
    const x = keyboard ? rect.left : mouse.clientX;
    const y = keyboard ? rect.bottom + 4 : mouse.clientY;
    setMenu({
      x: Math.max(8, Math.min(x, window.innerWidth - width - 8)),
      y: Math.max(8, Math.min(y, window.innerHeight - height - 8)),
      node
    });
  }, []);

  const parentForCreate = useMemo(() => {
    if (!workspace) return "";
    if (!activePath) return workspace;
    const normalized = normalizeSlashes(activePath);
    const root = normalizeSlashes(workspace).replace(/\/+$/, "");
    // A single-file tab may live outside the open workspace. New items still
    // belong to the workspace root instead of an unauthorized external folder.
    if (!normalized.toLowerCase().startsWith(root.toLowerCase() + "/")) return workspace;
    const index = normalized.lastIndexOf("/");
    return index >= root.length ? normalized.slice(0, index) : workspace;
  }, [workspace, activePath]);

  return (
    <>
      <div className="sidebar-scrim" aria-hidden="true" onClick={onClose} />
      <aside className="sidebar sidebar-r4">
        <div className="sidebar-heading">
        <button
          type="button"
          className="sidebar-ws-trigger"
          title={workspace ? "切换工作文件夹（当前：" + workspace + "）" : "打开文件夹"}
          onClick={onOpenFolder}
        >
          {workspace ? <FolderOpen size={14} /> : <Folder size={14} />}
          <strong title={workspace ?? undefined}>{workspace ? workspaceName : "我的文稿"}</strong>
          <ChevronDown size={13} className="sidebar-ws-chevron" />
        </button>
        <button type="button" className="icon-button quiet" title="收起侧栏" onClick={onClose}>
          <PanelLeftClose size={16} />
        </button>
      </div>

      <div className="sidebar-quick-actions">
        <button type="button" className="sidebar-compose" onClick={onNewDocument}><Pencil size={14} /> 新建文稿</button>
        <button type="button" className="sidebar-open" onClick={onPickFile} title="打开文件 (Ctrl+O)"><FileText size={14} /> 打开文件</button>
      </div>

      {workspace ? (
        <>
          <div className="sidebar-actions">
            <div className="sidebar-create-group" role="group" aria-label="新建">
              <button type="button" className="small-action" onClick={() => onCreateFile(parentForCreate)}>
                <FilePlus2 size={13} /> 文稿
              </button>
              <button type="button" className="small-action" onClick={() => onCreateFolder(parentForCreate)}>
                <FolderPlus size={13} /> 文件夹
              </button>
            </div>
            <button type="button" className="icon-button quiet small sidebar-refresh" title="刷新文件树" aria-label="刷新文件树" onClick={onRefresh}>
              <RefreshCw size={14} />
            </button>
          </div>

          <label className="search-box">
            <Search size={14} aria-hidden="true" />
            <input
              ref={searchInputRef}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="搜索标题或正文"
              aria-label="搜索标题或正文"
              spellCheck={false}
            />
            {searching && <span className="search-pulse" aria-hidden="true" />}
            {query && (
              <button
                type="button"
                className="search-clear"
                aria-label="清除搜索"
                title="清除搜索"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => { setQuery(""); searchInputRef.current?.focus(); }}
              >
                <X size={12} />
              </button>
            )}
          </label>

          <div className="sidebar-scroll">
            {results !== null ? (
              <div className="search-results">
                <div className="tree-section-label" aria-live="polite">
                  {searching
                    ? "搜索中…"
                    : searchError
                      ? "搜索失败"
                      : results.truncated
                        ? results.truncatedReason === "byte_budget"
                          ? "已达到 128 MiB 扫描预算（结果已截断）"
                          : results.truncatedReason === "time_budget"
                            ? "已达到 6 秒搜索预算（结果已截断）"
                            : "已达到 50 个文件上限（结果已截断）"
                        : results.items.length + " 个结果"}
                </div>
                {searchError ? (
                  <div className="sidebar-search-error" role="alert">
                    <AlertCircle size={18} />
                    <p>{searchError}</p>
                    <button type="button" className="small-action" onClick={() => setSearchNonce((value) => value + 1)}>
                      重试
                    </button>
                  </div>
                ) : (
                  <>
                    {results.items.map((node) => (
                      <button
                        key={node.path}
                        type="button"
                        className="search-result"
                        onClick={() => onOpenFile(node.path)}
                        title={node.path}
                      >
                        <FileText size={14} />
                        <span>{node.name}</span>
                        <small>第 {node.line} 行 · {node.matchCount} 处命中</small>
                        {node.snippet && <small className="search-snippet">{node.snippet}</small>}
                      </button>
                    ))}
                    {!searching && results.skipped > 0 && (
                      <p className="search-skip-note">
                        另有 {results.skipped} 个文件被跳过（超大 {results.skippedOversized ?? 0} · 不可读/非 UTF-8 {results.skippedUnreadable ?? 0}{results.skippedPath ? " · 路径不可表示 " + results.skippedPath : ""}）。
                      </p>
                    )}
                    {!searching && results.items.length === 0 && (
                      <p className="sidebar-empty-copy">没有匹配的文档。</p>
                    )}
                  </>
                )}
              </div>
            ) : (
              <div className="tree" role="tree" aria-label="工作区文件" onKeyDown={handleTreeKeyDown}>
                {tree.map((node) => (
                  <TreeRow
                    key={node.path}
                    node={node}
                    depth={0}
                    activePath={activePath}
                    focusedPath={focusedPath}
                    expanded={expanded}
                    onToggle={toggle}
                    onOpen={openFile}
                    onContextMenu={openContextMenu}
                    onFocus={setFocusedPath}
                  />
                ))}
                {tree.length === 0 && (
                  <p className="sidebar-empty-copy">这个文件夹里还没有 Markdown 文档。</p>
                )}
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="sidebar-scroll">
          <div className="sidebar-empty">
            <div className="sidebar-empty-mark"><FolderOpen size={18} strokeWidth={1.5} /></div>
            <h2>连接一个文件夹</h2>
            <p>浏览、搜索并管理其中的 Markdown 文稿。</p>
            <button type="button" className="primary-button sidebar-empty-cta" onClick={onOpenFolder}>选择文件夹</button>
          </div>
          {recent && recent.length > 0 && onOpenRecent && (
            <div className="sidebar-recent">
              <div className="tree-section-label">最近打开</div>
              {recent.slice(0, 6).map((item) => (
                <button
                  key={item.path}
                  type="button"
                  className="sidebar-recent-item"
                  title={item.path}
                  onClick={() => onOpenRecent(item.path)}
                >
                  <FileText size={14} />
                  <span>{item.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="sidebar-safe">
      <button
        type="button"
        className="recovery-entry"
        title="查看本机恢复仓保护状态"
        onClick={() => onOpenRecovery?.()}
      >
        <ShieldCheck size={14} />
        <span className="recovery-entry-label">恢复仓保护</span>
        {typeof recoveryCount === "number" && recoveryCount > 0 && (
          <span className="recovery-count">{recoveryCount}</span>
        )}
        <span className="recovery-entry-hint">自动保存</span>
      </button>

      <div className="sidebar-storage">
        <HardDrive size={13} aria-hidden="true" />
        <div><strong>本地存储 · {fileBackups ? "备份已开启" : "备份已关闭"}</strong><small>文稿与设置仅保存在本机</small></div>
      </div>

      <div className="sidebar-footer">
        {workspace && (
          <button type="button" className="open-folder-link" onClick={onOpenFolder} title={openFolderLabel}>
            <FolderOpen size={13} />
            {openFolderLabel}
          </button>
        )}
        <span className="local-note"><HardDrive size={12} aria-hidden="true" />本地存储</span>
      </div>
      </div>

      {menuPresence.present && visibleMenu && (
        <div
          ref={menuRef}
          className="context-menu sidebar-menu"
          data-state={menuPresence.closing ? "closing" : "open"}
          style={{ left: visibleMenu.x, top: visibleMenu.y }}
          role="menu"
          aria-label={"操作：" + visibleMenu.node.name}
          tabIndex={-1}
          onMouseDown={(event) => event.stopPropagation()}
        >
          <div className="context-menu-title">{visibleMenu.node.name}</div>
          {visibleMenu.node.isDir && (
            <>
              <button role="menuitem" onClick={() => { onCreateFile(visibleMenu.node.path); setMenu(null); }}>
                <FilePlus2 size={14} /> 新建文稿
              </button>
              <button role="menuitem" onClick={() => { onCreateFolder(visibleMenu.node.path); setMenu(null); }}>
                <FolderPlus size={14} /> 新建文件夹
              </button>
            </>
          )}
          <button role="menuitem" onClick={() => { onRename(visibleMenu.node); setMenu(null); }}>
            <Pencil size={14} /> 重命名
          </button>
          <button role="menuitem" onClick={() => { onReveal(visibleMenu.node); setMenu(null); }}>
            <ExternalLink size={14} /> 在资源管理器中显示
          </button>
          <button role="menuitem" className="danger" onClick={() => { onTrash(visibleMenu.node); setMenu(null); }}>
            <Trash2 size={14} /> 移到回收站
          </button>
        </div>
      )}
      </aside>
    </>
  );
}

export default memo(Sidebar);
