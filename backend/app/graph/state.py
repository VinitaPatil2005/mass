import operator
from typing import TypedDict, List, Dict, Any, Optional, Annotated


class AgentState(TypedDict):
    task_id: str
    user_prompt: str
    requirements: Optional[Dict[str, Any]]
    ui_ux_spec: Optional[Dict[str, Any]]
    backend_code: Optional[Dict[str, Any]]
    test_suite: Optional[Dict[str, Any]]
    security_report: Optional[Dict[str, Any]]
    documentation: Optional[Dict[str, Any]]
    error_logs: Annotated[List[str], operator.add]
    is_complete: bool