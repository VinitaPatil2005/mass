import { useEffect, useRef } from "react";

export interface TerminalLine {
  id: number;
  kind: "log" | "tool" | "output" | "error" | "success";
  text: string;
}

const KIND_STYLES: Record<TerminalLine["kind"], { className: string; prefix: string }> = {
  log: { className: "text-muted", prefix: "·" },
  tool: { className: "text-accent", prefix: "⚙" },
  output: { className: "text-secondary", prefix: " " },
  error: { className: "text-danger", prefix: "✗" },
  success: { className: "text-success", prefix: "✓" },
};

interface TerminalPanelProps {
  lines: TerminalLine[];
  onClear: () => void;
  running?: boolean;
}

export default function TerminalPanel({ lines, onClear, running }: TerminalPanelProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [lines.length]);

  return (
    <div className="ide-panel h-full">
      <div className="ide-panel-header">
        <div className="flex items-center gap-2">
          <span>Terminal</span>
          {running && <span className="w-2 h-2 rounded-full bg-success animate-pulse" />}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-[10px] text-muted normal-case">{lines.length} lines</span>
          <button type="button" onClick={onClear} className="text-muted hover:text-ink normal-case" title="Clear terminal">
            Clear
          </button>
        </div>
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto ide-scroll bg-deeper px-3 py-2 font-mono text-[11.5px] leading-[18px]">
        {lines.length === 0 ? (
          <div className="text-muted">
            $ waiting for commands…
            <span className="inline-block w-1.5 h-3 bg-elevated ml-1 align-middle animate-pulse" />
          </div>
        ) : (
          lines.map((line) => {
            const style = KIND_STYLES[line.kind];
            return (
              <div key={line.id} className={`whitespace-pre-wrap break-words ${style.className}`}>
                <span className="text-muted select-none mr-1.5">{style.prefix}</span>
                {line.text}
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
