import { useState } from "react";
import { Maximize2, ShieldCheck, X } from "./IosIcons";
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

export default function Outline({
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
  const [tab, setTab] = useState<"toc" | "info">("toc");
  const [localActive, setLocalActive] = useState(0);
  const currentIndex = activeIndex ?? localActive;

  return (
    <aside className="outline-panel">
      <div className="outline-heading">
        <div className="outline-tabs" role="tablist" aria-label="页边索引面板">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "toc"}
            className={"outline-tab" + (tab === "toc" ? " is-active" : "")}
            onClick={() => setTab("toc")}
          >
            大纲
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "info"}
            className={"outline-tab" + (tab === "info" ? " is-active" : "")}
            onClick={() => setTab("info")}
          >
            统计
          </button>
        </div>
        <button className="icon-button quiet" title="收起大纲" onClick={onClose}>
          <X size={15} />
        </button>
      </div>

      <div className="outline-scroll" role="tabpanel" aria-label="大纲列表" hidden={tab !== "toc"}>
        {items.length ? (
          items.map((item, index) => (
            <button
              key={item.line + "-" + index}
              type="button"
              className={"outline-item level-" + item.level + (index === currentIndex ? " is-current" : "")}
              style={{ paddingLeft: 10 + Math.max(0, item.level - 1) * 13 }}
              onClick={() => { setLocalActive(index); onJump(item, index); }}
              title={item.text}
            >
              <span className="outline-rule" />
              <span>{item.text}</span>
            </button>
          ))
        ) : (
          <p className="outline-empty">用 # 写一个标题，大纲会在这里展开。</p>
        )}
      </div>

      <div className="outline-info" role="tabpanel" aria-label="文稿统计" hidden={tab !== "info"}>
        <div className="outline-metrics">
          <div className="outline-metric-primary">
            <strong>{wordCount.toLocaleString()}</strong>
            <span>字词</span>
          </div>
          <div className="outline-metric-sub">
            {typeof characters === "number" && (
              <div><strong>{characters.toLocaleString()}</strong><span>字符</span></div>
            )}
            <div><strong>{minutes}</strong><span>分钟阅读</span></div>
          </div>
        </div>

        {filePath && (
          <div className="outline-info-section">
            <div className="outline-info-label">文件位置</div>
            <p className="outline-file-path" title={filePath}>{filePath}</p>
          </div>
        )}

        <div className="outline-info-section">
          <div className="outline-info-label">本机安全</div>
          <div className="outline-safety-row"><ShieldCheck size={13} /><span>自动保存与磁盘冲突保护</span></div>
          <div className="outline-safety-row"><ShieldCheck size={13} /><span>覆盖前可保留版本备份</span></div>
        </div>
      </div>

      {onFocusMode && (
        <button type="button" className="outline-focus-entry" onClick={onFocusMode} title="进入专注写作 (Ctrl+Shift+D)">
          <Maximize2 size={14} />
          <span>专注写作</span>
          <kbd>Ctrl Shift D</kbd>
        </button>
      )}
    </aside>
  );
}
