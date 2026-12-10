"""Per-agent tool capability registry and policy tiers.

Tiers:
- "read_only": file reads, greps, and read-only analyzers only
- "workspace_write": full filesystem tools + allowed commands
"""

from typing import Dict, FrozenSet, List, Tuple

# tier -> allowed tools
TIERS: Dict[str, FrozenSet[str]] = {
    "read_only": frozenset({"read_file", "grep_files", "list_files", "run_command"}),
    "workspace_write": frozenset(
        {"read_file", "write_file", "edit_file", "list_files", "grep_files", "run_command"}
    ),
}

# agent -> (tier, tools)
AGENT_CAPABILITIES: Dict[str, Tuple[str, FrozenSet[str]]] = {
    "requirement_analyst": ("read_only", frozenset()),
    "uiux_designer": ("workspace_write", frozenset({"read_file", "write_file", "list_files"})),
    "database_designer": ("workspace_write", frozenset({"read_file", "write_file", "list_files"})),
    "backend_developer": ("workspace_write", frozenset(
        {"read_file", "write_file", "edit_file", "list_files", "grep_files", "run_command"}
    )),
    "tester": ("workspace_write", frozenset(
        {"read_file", "write_file", "list_files", "grep_files", "run_command"}
    )),
    "security_auditor": ("read_only", frozenset(
        {"read_file", "grep_files", "list_files", "run_command"}
    )),
    "documentation": ("workspace_write", frozenset({"read_file", "write_file", "list_files"})),
}


def can_use_tool(agent: str, tool: str) -> bool:
    tier, tools = AGENT_CAPABILITIES.get(agent, ("read_only", frozenset()))
    if tool not in tools:
        return False
    if tier == "read_only" and tool not in TIERS["read_only"]:
        return False
    return True


def tools_for(agent: str) -> List[str]:
    _, tools = AGENT_CAPABILITIES.get(agent, ("read_only", frozenset()))
    return sorted(tools)
