import { useRef } from "react";

interface CodeEditorProps {
  path: string | null;
  content: string;
  dirty: boolean;
  saving?: boolean;
  onChange: (value: string) => void;
  onSave: () => void;
  onReset: () => void;
  readOnlyReason?: string;
}

export default function CodeEditor({
  path,
  content,
  dirty,
  saving,
  onChange,
  onSave,
  onReset,
  readOnlyReason,
}: CodeEditorProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const gutterRef = useRef<HTMLDivElement>(null);
  const lines = content.split("\n");

  function syncScroll() {
    if (textareaRef.current && gutterRef.current) {
      gutterRef.current.scrollTop = textareaRef.current.scrollTop;
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      if (dirty && !saving) onSave();
      return;
    }
    if (e.key === "Tab") {
      e.preventDefault();
      const el = e.currentTarget;
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const next = `${content.slice(0, start)}  ${content.slice(end)}`;
      onChange(next);
      requestAnimationFrame(() => {
        el.selectionStart = el.selectionEnd = start + 2;
      });
    }
  }

  if (!path) {
    return (
      <div className="ide-panel h-full">
        <div className="ide-panel-header">
          <span>Editor</span>
        </div>
        <div className="flex-1 flex flex-col items-center justify-center gap-3 text-slate-600">
          <div className="text-4xl font-black text-slate-800">MASS</div>
          <p className="text-xs">Select a file from the explorer to view or edit its code.</p>
          <p className="text-[11px] text-slate-700">
            Files appear here as the agents write them into the workspace.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="ide-panel h-full">
      <div className="ide-panel-header">
        <div className="flex items-center gap-2 min-w-0 normal-case">
          <span className="truncate font-mono text-xs text-slate-300">{path}</span>
          {dirty && <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0" title="Unsaved changes" />}
        </div>
        <div className="flex items-center gap-2">
          {readOnlyReason && <span className="text-[10px] text-slate-600 normal-case">{readOnlyReason}</span>}
          <button type="button" className="ide-btn" onClick={onReset} disabled={!dirty || saving}>
            Reset
          </button>
          <button
            type="button"
            className="ide-btn-primary"
            onClick={onSave}
            disabled={!dirty || saving || Boolean(readOnlyReason)}
          >
            {saving ? "Saving…" : "Save"}
          </button>
        </div>
      </div>

      <div className="flex-1 flex min-h-0 bg-[#0b1120]">
        <div
          ref={gutterRef}
          className="w-12 shrink-0 overflow-hidden select-none border-r border-[#1e2638] bg-[#0d1322] text-right"
        >
          {lines.map((_, i) => (
            <div key={i} className="pr-2 font-mono text-[12.5px] leading-[20px] text-slate-700">
              {i + 1}
            </div>
          ))}
        </div>
        <textarea
          ref={textareaRef}
          value={content}
          onChange={(e) => onChange(e.target.value)}
          onScroll={syncScroll}
          onKeyDown={handleKeyDown}
          spellCheck={false}
          wrap="off"
          className="flex-1 resize-none bg-transparent px-3 py-0 font-mono text-[12.5px] leading-[20px] text-slate-200 outline-none ide-scroll whitespace-pre"
        />
      </div>

      <div className="flex items-center justify-between px-3 py-1.5 border-t border-[#1e2638] bg-[#0d1322] text-[10px] text-slate-600 shrink-0">
        <span>
          {lines.length} lines · {content.length} chars
        </span>
        <span>⌘S to save · Tab inserts spaces</span>
      </div>
    </div>
  );
}
