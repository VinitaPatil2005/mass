import operator
from typing import TypedDict, List, Dict, Any, Optional, Annotated


class AgentState(TypedDict):
    task_id: str
    user_prompt: str
    requirements: Optional[Dict[str, Any]]
    architecture_plan: Optional[Dict[str, Any]]
    database_schema: Optional[Dict[str, Any]]
    ui_ux_spec: Optional[Dict[str, Any]]
    backend_code: Optional[Dict[str, Any]]
    test_suite: Optional[Dict[str, Any]]
    security_report: Optional[Dict[str, Any]]
    documentation: Optional[Dict[str, Any]]
    human_feedback: Optional[str]
    review_approved: Optional[bool]
    generated_code: Optional[str]
    execution_result: Optional[Dict[str, Any]]
    debug_attempts: int
    error_logs: Annotated[List[str], operator.add]
    is_complete: bool
    # Agent workspace tools
    workspace_path: Optional[str]
    generated_files: Annotated[List[Dict[str, Any]], operator.add]
    tool_results: Annotated[List[Dict[str, Any]], operator.add]
    bug_report: Optional[Dict[str, Any]]
