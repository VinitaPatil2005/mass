import { useEffect, useRef } from "react";

export type SplitOrientation = "vertical" | "horizontal";

interface SplitHandleProps {
  orientation: SplitOrientation;
  label: string;
  onResize: (delta: number) => void;
  onReset?: () => void;
  className?: string;
}

/**
 * A 8px hit-area separator. "vertical" divides left/right panes and drags
 * horizontally; "horizontal" divides stacked panes and drags vertically.
 */
export default function SplitHandle({
  orientation,
  label,
  onResize,
  onReset,
  className = "",
}: SplitHandleProps) {
  const lastPos = useRef<number | null>(null);
  const vertical = orientation === "vertical";

  function finishDrag() {
    lastPos.current = null;
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
  }

  useEffect(() => () => finishDrag(), []);

  function handlePointerDown(event: React.PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    lastPos.current = vertical ? event.clientX : event.clientY;
    document.body.style.cursor = vertical ? "col-resize" : "row-resize";
    document.body.style.userSelect = "none";
  }

  function handlePointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (lastPos.current === null) return;
    const pos = vertical ? event.clientX : event.clientY;
    const delta = pos - lastPos.current;
    if (delta === 0) return;
    lastPos.current = pos;
    onResize(delta);
  }

  function handlePointerUp(event: React.PointerEvent<HTMLDivElement>) {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    finishDrag();
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    const step = event.shiftKey ? 48 : 16;
    const nudge = (amount: number) => {
      event.preventDefault();
      onResize(amount);
    };

    if (vertical && event.key === "ArrowLeft") nudge(-step);
    else if (vertical && event.key === "ArrowRight") nudge(step);
    else if (!vertical && event.key === "ArrowUp") nudge(-step);
    else if (!vertical && event.key === "ArrowDown") nudge(step);
    else if (event.key === "Enter" && onReset) {
      event.preventDefault();
      onReset();
    }
  }

  return (
    <div
      role="separator"
      aria-orientation={vertical ? "vertical" : "horizontal"}
      aria-label={label}
      title={`${label} — drag to resize, double-click to reset`}
      tabIndex={0}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={finishDrag}
      onLostPointerCapture={finishDrag}
      onDoubleClick={() => onReset?.()}
      onKeyDown={handleKeyDown}
      className={`group hidden lg:flex shrink-0 items-center justify-center focus:outline-none focus-visible:bg-accent/10 ${
        vertical ? "w-2 cursor-col-resize" : "h-2 w-full cursor-row-resize"
      } ${className}`}
    >
      <span
        className={`bg-line/80 transition-colors group-hover:bg-accent/70 group-focus-visible:bg-accent/70 ${
          vertical ? "h-full w-px" : "h-px w-full"
        }`}
      />
    </div>
  );
}
