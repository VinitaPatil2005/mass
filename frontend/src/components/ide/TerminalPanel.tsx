import { useEffect, useRef } from "react";

export interface TerminalLine {
  id: number;
  kind: "log" | "tool" | "output" | "error" | "success";
  text: string;
}

const KIND_STYLES: Record<TerminalLine["kind"], { className: string; prefix: string }> = {
  log: { className: "text-slate-400", prefix: "·" },
  tool: { className: "text-sky-300", prefix: "⚙" },
  output: { className: "text-slate-300", prefix: " " },
  error: { className: "text-rose-300", prefix: "✗" },
  success: { className: "text-emerald-300", prefix: "✓" },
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
          {running && <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-[10px] text-slate-600 normal-case">{lines.length} lines</span>
          <button type="button" onClick={onClear} className="text-slate-500 hover:text-slate-300 normal-case" title="Clear terminal">
            Clear
          </button>
        </div>
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto ide-scroll bg-[#070b13] px-3 py-2 font-mono text-[11.5px] leading-[18px]">
        {lines.length === 0 ? (
          <div className="text-slate-700">
            $ waiting for commands…
            <span className="inline-block w-1.5 h-3 bg-slate-600 ml-1 align-middle animate-pulse" />
          </div>
        ) : (
          lines.map((line) => {
            const style = KIND_STYLES[line.kind];
            return (
              <div key={line.id} className={`whitespace-pre-wrap break-words ${style.className}`}>
                <span className="text-slate-600 select-none mr-1.5">{style.prefix}</span>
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
