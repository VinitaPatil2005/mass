import { useMemo, useState } from "react";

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

function fileColor(name: string): string {
  const ext = name.split(".").pop()?.toLowerCase() || "";
  if (["py"].includes(ext)) return "text-emerald-400";
  if (["ts", "tsx", "js", "jsx"].includes(ext)) return "text-sky-400";
  if (["json", "yml", "yaml", "toml"].includes(ext)) return "text-amber-400";
  if (["sql"].includes(ext)) return "text-violet-400";
  if (["md"].includes(ext)) return "text-slate-400";
  if (["css"].includes(ext)) return "text-pink-400";
  if (["html"].includes(ext)) return "text-orange-400";
  return "text-slate-500";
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
            ? "bg-indigo-500/15 text-indigo-200 border-r-2 border-indigo-400"
            : "text-slate-400 hover:bg-[#161e30] hover:text-slate-200"
        }`}
      >
        <span className={`${fileColor(node.name)} shrink-0`}>◆</span>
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
        className="w-full text-left flex items-center gap-1.5 py-[3px] pr-2 text-xs font-medium text-slate-300 hover:bg-[#161e30] transition"
      >
        <span className="text-slate-500 w-3 shrink-0">{isOpen ? "▾" : "▸"}</span>
        <span className="truncate">{node.name}/</span>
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
          <span className="text-[10px] text-slate-600 normal-case">{files.length} files</span>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="text-slate-500 hover:text-indigo-300 disabled:opacity-40 normal-case"
              title="Refresh file list"
            >
              ↻
            </button>
          )}
        </div>
      </div>
      <div className="flex-1 overflow-y-auto ide-scroll py-1">
        {files.length === 0 ? (
          <div className="px-3 py-6 text-xs text-slate-600 leading-relaxed">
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
