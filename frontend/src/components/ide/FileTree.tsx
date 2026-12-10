import { useMemo, useState } from "react";
import { fileIconSrc, folderIconSrc } from "./fileIcons";

interface FileTreeProps {
  files: string[];
  selected: string | null;
  onSelect: (path: string) => void;
  onRefresh?: () => void;
  refreshing?: boolean;
}

interface TreeNode {
  name: string;
  path: string;
  children: Map<string, TreeNode>;
  isFile: boolean;
}

function buildTree(files: string[]): TreeNode {
  const root: TreeNode = { name: "workspace", path: "", children: new Map(), isFile: false };
  for (const file of files) {
    const parts = file.split("/").filter(Boolean);
    let node = root;
    parts.forEach((part, i) => {
      const isFile = i === parts.length - 1;
      const path = parts.slice(0, i + 1).join("/");
      if (!node.children.has(part)) {
        node.children.set(part, { name: part, path, children: new Map(), isFile });
      }
      node = node.children.get(part)!;
    });
  }
  return root;
}

function sortedChildren(node: TreeNode): TreeNode[] {
  return [...node.children.values()].sort((a, b) => {
    if (a.isFile !== b.isFile) return a.isFile ? 1 : -1;
    return a.name.localeCompare(b.name);
  });
}

function TreeRow({
  node,
  depth,
  selected,
  onSelect,
  collapsed,
  toggle,
}: {
  node: TreeNode;
  depth: number;
  selected: string | null;
  onSelect: (path: string) => void;
  collapsed: Set<string>;
  toggle: (path: string) => void;
}) {
  const indent = { paddingLeft: `${depth * 12 + 8}px` };

  if (node.isFile) {
    const isSelected = selected === node.path;
    return (
      <button
        type="button"
        onClick={() => onSelect(node.path)}
        style={indent}
        className={`w-full text-left flex items-center gap-1.5 py-[3px] pr-2 text-xs font-mono truncate transition ${
          isSelected
            ? "bg-accent/10 text-accent border-r-2 border-accent"
            : "text-muted hover:bg-elevated hover:text-ink"
        }`}
      >
        <span className="w-3 shrink-0" />
        <img src={fileIconSrc(node.path)} alt="" aria-hidden className="w-4 h-4 shrink-0" />
        <span className="truncate">{node.name}</span>
      </button>
    );
  }

  const isOpen = !collapsed.has(node.path);
  return (
    <div>
      <button
        type="button"
        onClick={() => toggle(node.path)}
        style={indent}
        className="w-full text-left flex items-center gap-1.5 py-[3px] pr-2 text-xs font-medium text-secondary hover:bg-elevated hover:text-ink transition"
      >
        <span className="text-muted w-3 shrink-0">{isOpen ? "▾" : "▸"}</span>
        <img src={folderIconSrc(isOpen)} alt="" aria-hidden className="w-4 h-4 shrink-0" />
        <span className="truncate">{node.name}</span>
      </button>
      {isOpen &&
        sortedChildren(node).map((child) => (
          <TreeRow
            key={child.path}
            node={child}
            depth={depth + 1}
            selected={selected}
            onSelect={onSelect}
            collapsed={collapsed}
            toggle={toggle}
          />
        ))}
    </div>
  );
}

export default function FileTree({ files, selected, onSelect, onRefresh, refreshing }: FileTreeProps) {
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const tree = useMemo(() => buildTree(files), [files]);

  function toggle(path: string) {
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  }

  return (
    <div className="ide-panel h-full">
      <div className="ide-panel-header">
        <span>Explorer</span>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-muted normal-case">{files.length} files</span>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="text-muted hover:text-accent disabled:opacity-40 normal-case"
              title="Refresh file list"
            >
              ↻
            </button>
          )}
        </div>
      </div>
      <div className="flex-1 overflow-y-auto ide-scroll py-1">
        {files.length === 0 ? (
          <div className="px-3 py-6 text-xs text-muted leading-relaxed">
            No files yet.
            <br />
            Start a run to generate the project workspace.
          </div>
        ) : (
          sortedChildren(tree).map((child) => (
            <TreeRow
              key={child.path}
              node={child}
              depth={0}
              selected={selected}
              onSelect={onSelect}
              collapsed={collapsed}
              toggle={toggle}
            />
          ))
        )}
      </div>
    </div>
  );
}
