from langgraph.graph import StateGraph, END
from app.graph.state import AgentState
from app.agents.planner import planner_node
from app.agents.code_generator import code_generator_node
from app.agents.executor import executor_node


MAX_DEBUG_ITERATIONS = 1


def should_debug(state: AgentState) -> str:
    """Routing logic: Checks if code execution failed and needs debugging."""
    execution = state.get("execution_result") or {}
    exit_code = execution.get("exit_code", 0)
    debug_attempts = state.get("debug_attempts", 0)


    if exit_code != 0 and debug_attempts < MAX_DEBUG_ITERATIONS:
        return "recode"
    
    
    return "end"


def build_mass_graph():
    """Assembles and compiles the optimized MASS Multi-Agent LangGraph Workflow."""
    workflow = StateGraph(AgentState)

  
    workflow.add_node("planner", planner_node)
    workflow.add_node("code_generator", code_generator_node)
    workflow.add_node("executor", executor_node)


    workflow.set_entry_point("planner")
    workflow.add_edge("planner", "code_generator")
    workflow.add_edge("code_generator", "executor")


    workflow.add_conditional_edges(
        "executor",
        should_debug,
        {
            "recode": "code_generator", 
            "end": END                   
        }
    )

  
    return workflow.compile()



mass_orchestrator = build_mass_graph()