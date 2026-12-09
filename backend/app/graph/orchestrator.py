from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from app.core.config import get_settings
from app.graph.state import AgentState
from app.agents.requirement_analyst import requirement_analyst_node
from app.agents.uiux_designer import uiux_designer_node
from app.agents.database_designer import database_designer_node
from app.agents.backend_developer import backend_developer_node
from app.agents.tester import tester_node
from app.agents.security_auditor import security_auditor_node
from app.agents.documentation import documentation_node


UI_KEYWORDS = {
    "ui", "ux", "frontend", "web", "app", "website", "dashboard",
    "react", "html", "css", "flutter", "android", "mobile", "screen", "page"
}


def needs_ui_ux(state: AgentState) -> str:
    """Routes to UI/UX Designer agent only if the project involves a user interface."""
    requirements = state.get("requirements") or {}
    tech_stack = " ".join(str(t) for t in requirements.get("tech_stack", [])).lower()
    features = " ".join(str(f) for f in requirements.get("features", [])).lower()
    summary = str(requirements.get("summary", "")).lower()
    prompt = str(state.get("user_prompt", "")).lower()

    combined_text = f"{prompt} {summary} {tech_stack} {features}"

    if any(keyword in combined_text for keyword in UI_KEYWORDS):
        return "uiux_designer"
    return "database_designer"


def orchestrator_router_node(state: AgentState) -> AgentState:
    """Central Orchestrator node invoked when a human rejects a stage."""
    feedback = state.get("human_feedback") or ""
    updated_prompt = state.get("user_prompt", "")
    if feedback:
        updated_prompt = f"{updated_prompt}\n\n[Human Review Revision]: {feedback}"
    return {
        **state,
        "user_prompt": updated_prompt,
        "review_approved": None,
    }


def route_or_reject(next_node: str):
    """Returns a conditional router: proceeds to next_node if approved, else orchestrator_router."""
    def _router(state: AgentState) -> str:
        if state.get("review_approved") is False:
            return "orchestrator_router"
        return next_node
    return _router


def route_after_tester(state: AgentState) -> str:
    """Routes to orchestrator_router on rejection, backend_developer while a failed
    test run can still be retried, or security_auditor when done/exhausted."""
    if state.get("review_approved") is False:
        return "orchestrator_router"
    exec_result = state.get("execution_result") or {}
    exit_code = exec_result.get("exit_code")
    max_iterations = get_settings().max_debug_iterations
    if exit_code not in (None, 0) and state.get("debug_attempts", 0) < max_iterations:
        return "backend_developer"
    return "security_auditor"


def build_mass_graph():
    """Assembles and compiles the MASS Multi-Agent LangGraph Workflow with HITL."""
    workflow = StateGraph(AgentState)

    # Register the Orchestrator router + 7 worker agents
    workflow.add_node("orchestrator_router", orchestrator_router_node)
    workflow.add_node("requirement_analyst", requirement_analyst_node)
    workflow.add_node("uiux_designer", uiux_designer_node)
    workflow.add_node("database_designer", database_designer_node)
    workflow.add_node("backend_developer", backend_developer_node)
    workflow.add_node("tester", tester_node)
    workflow.add_node("security_auditor", security_auditor_node)
    workflow.add_node("documentation", documentation_node)

    # Entry point -> Conditional UI/UX -> Database -> Backend -> Tester -> Security -> Docs
    workflow.set_entry_point("requirement_analyst")
    workflow.add_edge("orchestrator_router", "requirement_analyst")

    workflow.add_conditional_edges(
        "requirement_analyst",
        lambda s: "orchestrator_router" if s.get("review_approved") is False else needs_ui_ux(s),
        {
            "orchestrator_router": "orchestrator_router",
            "uiux_designer": "uiux_designer",
            "database_designer": "database_designer",
        },
    )

    workflow.add_conditional_edges(
        "uiux_designer",
        route_or_reject("database_designer"),
        {"orchestrator_router": "orchestrator_router", "database_designer": "database_designer"},
    )
    workflow.add_conditional_edges(
        "database_designer",
        route_or_reject("backend_developer"),
        {"orchestrator_router": "orchestrator_router", "backend_developer": "backend_developer"},
    )
    workflow.add_conditional_edges(
        "backend_developer",
        route_or_reject("tester"),
        {"orchestrator_router": "orchestrator_router", "tester": "tester"},
    )
    workflow.add_conditional_edges(
        "tester",
        route_after_tester,
        {
            "orchestrator_router": "orchestrator_router",
            "backend_developer": "backend_developer",
            "security_auditor": "security_auditor",
        },
    )
    workflow.add_conditional_edges(
        "security_auditor",
        route_or_reject("documentation"),
        {"orchestrator_router": "orchestrator_router", "documentation": "documentation"},
    )
    workflow.add_conditional_edges(
        "documentation",
        route_or_reject(END),
        {"orchestrator_router": "orchestrator_router", END: END},
    )

    checkpointer = MemorySaver()
    return workflow.compile(
        checkpointer=checkpointer,
        interrupt_after=[
            "requirement_analyst",
            "uiux_designer",
            "database_designer",
            "backend_developer",
            "tester",
            "security_auditor",
            "documentation",
        ],
    )


mass_orchestrator = build_mass_graph()