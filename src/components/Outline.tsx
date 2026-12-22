import { memo, useCallback, useEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import { HardDrive, LockKeyhole, Maximize2, X } from "./IosIcons";
import type { OutlineItem } from "../types";

interface OutlineProps {
  items: OutlineItem[];
  onJump: (item: OutlineItem, index: number) => void;
  onClose: () => void;
  wordCount: number;
  minutes: number;
  characters?: number;
  filePath?: string | null;
  activeIndex?: number;
  onFocusMode?: () => void;
}

type OutlineTab = "toc" | "info";

const MAX_INDENT_DEPTH = 6;

function indentDepth(level: number): number {
  if (!Number.isFinite(level)) return 0;
  return Math.min(Math.max(Math.trunc(level) - 1, 0), MAX_INDENT_DEPTH);
}

interface OutlineTreeProps {
  items: OutlineItem[];
  currentIndex: number;
  onSelect: (item: OutlineItem, index: number) => void;
}

/** Memoized heading rows: typing-driven wordCount/minutes updates never re-render the tree. */
const OutlineTree = memo(function OutlineTree({ items, currentIndex, onSelect }: OutlineTreeProps) {
  if (!items.length) {
    return (
      <div className="outline-empty">
        <p className="outline-empty-title">暂无大纲</p>
        <p className="outline-empty-hint">用 # 写一个标题，大纲会在这里展开。</p>
      </div>
    );
  }

  return (
    <>
      {items.map((item, index) => (
        <button
          key={item.line + "-" + index}
          type="button"
          className={"outline-item level-" + item.level + (index === currentIndex ? " is-current" : "")}
          style={{ "--outline-depth": String(indentDepth(item.level)) } as CSSProperties}
          onClick={() => onSelect(item, index)}
          title={item.text}
          aria-current={index === currentIndex ? "location" : undefined}
        >
          <span className="outline-item-text">{item.text}</span>
        </button>
      ))}
    </>
  );
});

function Outline({
  items,
  onJump,
  onClose,
  wordCount,
  minutes,
  characters,
  filePath,
  activeIndex,
  onFocusMode
}: OutlineProps) {
  const [tab, setTab] = useState<OutlineTab>("toc");
  const [localActive, setLocalActive] = useState(0);
  const currentIndex = activeIndex ?? localActive;

  // Keep jump handler identity stable for OutlineTree without capturing stale props.
  const onJumpRef = useRef(onJump);
  useEffect(() => {
    onJumpRef.current = onJump;
  }, [onJump]);

  const handleSelect = useCallback((item: OutlineItem, index: number) => {
    setLocalActive(index);
    onJumpRef.current(item, index);
  }, []);

  const handleTabKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.nativeEvent.isComposing) return;
    const key = event.key;
    if (key !== "ArrowLeft" && key !== "ArrowRight" && key !== "Home" && key !== "End") return;
    event.preventDefault();
    const next: OutlineTab = key === "Home" ? "toc" : key === "End" ? "info" : tab === "toc" ? "info" : "toc";
    setTab(next);
    const nextButton = event.currentTarget.querySelector<HTMLButtonElement>(next === "toc" ? "#outline-tab-toc" : "#outline-tab-info");
    nextButton?.focus();
  };

  return (
    <aside className="outline-panel" aria-label="大纲与统计">
      <div className="outline-heading">
        <div className="outline-tabs" role="tablist" aria-label="页边索引面板" onKeyDown={handleTabKeyDown}>
          <button
            type="button"
            id="outline-tab-toc"
            role="tab"
            aria-selected={tab === "toc"}
            aria-controls="outline-panel-toc"
            tabIndex={tab === "toc" ? 0 : -1}
            className={"outline-tab" + (tab === "toc" ? " is-active" : "")}
            onClick={() => setTab("toc")}
          >
            大纲
          </button>
          <button
            type="button"
            id="outline-tab-info"
            role="tab"
            aria-selected={tab === "info"}
            aria-controls="outline-panel-info"
            tabIndex={tab === "info" ? 0 : -1}
            className={"outline-tab" + (tab === "info" ? " is-active" : "")}
            onClick={() => setTab("info")}
          >
            统计
          </button>
        </div>
        <button type="button" className="icon-button quiet outline-close" title="收起大纲" aria-label="收起大纲" onClick={onClose}>
          <X size={15} strokeWidth={1.6} />
        </button>
      </div>

      <div
        className="outline-scroll"
        id="outline-panel-toc"
        role="tabpanel"
        aria-label="大纲列表"
        hidden={tab !== "toc"}
      >
        <OutlineTree items={items} currentIndex={currentIndex} onSelect={handleSelect} />
      </div>

      <div
        className="outline-info"
        id="outline-panel-info"
        role="tabpanel"
        aria-label="文稿统计"
        hidden={tab !== "info"}
      >
        <div className="outline-metrics">
          <div className="outline-metric-primary">
            <strong>{wordCount.toLocaleString()}</strong>
            <span className="outline-metric-unit">字词</span>
          </div>
          <div className="outline-metric-sub">
            {typeof characters === "number" && (
              <div className="outline-metric-cell">
                <strong>{characters.toLocaleString()}</strong>
                <span>字符</span>
              </div>
            )}
            <div className="outline-metric-cell">
              <strong>{minutes}</strong>
              <span>分钟阅读</span>
            </div>
          </div>
        </div>

        {filePath && (
          <div className="outline-info-section outline-file-section">
            <div className="outline-info-label">文件位置</div>
            <p className="outline-file-path" title={filePath}>{filePath}</p>
          </div>
        )}

        <div className="outline-info-section outline-safety-section">
          <div className="outline-info-label">本机安全</div>
          <ul className="outline-safety-list">
            <li className="outline-safety-row"><HardDrive size={13} strokeWidth={1.6} /><span>自动保存与磁盘冲突保护</span></li>
            <li className="outline-safety-row"><LockKeyhole size={13} strokeWidth={1.6} /><span>覆盖前可保留版本备份</span></li>
          </ul>
        </div>
      </div>

      {onFocusMode && (
        <button type="button" className="outline-focus-entry" onClick={onFocusMode} title="进入专注写作 (Ctrl+Shift+D)">
          <Maximize2 size={14} strokeWidth={1.6} />
          <span>专注写作</span>
          <kbd>Ctrl Shift D</kbd>
        </button>
      )}
    </aside>
  );
}

export default memo(Outline);
