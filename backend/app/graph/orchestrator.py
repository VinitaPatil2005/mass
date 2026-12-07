from langgraph.graph import StateGraph, END
from app.graph.state import AgentState
from app.agents.requirement_analyst import requirement_analyst_node
from app.agents.uiux_designer import uiux_designer_node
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
    return "backend_developer"


def build_mass_graph():
    """Assembles and compiles the MASS Multi-Agent LangGraph Workflow."""
    workflow = StateGraph(AgentState)

    # Register the 6 active worker agents
    workflow.add_node("requirement_analyst", requirement_analyst_node)
    workflow.add_node("uiux_designer", uiux_designer_node)
    workflow.add_node("backend_developer", backend_developer_node)
    workflow.add_node("tester", tester_node)
    workflow.add_node("security_auditor", security_auditor_node)
    workflow.add_node("documentation", documentation_node)

    # Entry point -> Conditional UI/UX -> Backend -> Tester -> Security -> Docs
    workflow.set_entry_point("requirement_analyst")

    workflow.add_conditional_edges(
        "requirement_analyst",
        needs_ui_ux,
        {
            "uiux_designer": "uiux_designer",
            "backend_developer": "backend_developer",
        },
    )

    workflow.add_edge("uiux_designer", "backend_developer")
    workflow.add_edge("backend_developer", "tester")
    workflow.add_edge("tester", "security_auditor")
    workflow.add_edge("security_auditor", "documentation")
    workflow.add_edge("documentation", END)

    return workflow.compile()


mass_orchestrator = build_mass_graph()