from typing import Optional
from langchain_core.runnables import RunnableConfig
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

PLANNER_SYSTEM_PROMPT = """You are a Lead Software Architect AI.
Analyze the user request and generate both requirements and architecture plan in ONE JSON response.

Strict JSON Output Format:
{
  "requirements": {
    "summary": "Brief summary",
    "features": ["feature 1", "feature 2"]
  },
  "architecture_plan": {
    "main_module": "script.py",
    "components": ["Component/Function list"],
    "design_notes": ["Key implementation note"]
  }
}"""

async def planner_node(state: AgentState, config: Optional[RunnableConfig] = None) -> AgentState:
    prompt = f"Create technical plan for: {state['user_prompt']}"
    
    response = await ollama_client.generate_json(
        prompt=prompt,
        system_prompt=PLANNER_SYSTEM_PROMPT
    )
    
    reqs = {}
    arch = {}
    if isinstance(response, dict):
        reqs = response.get("requirements", {})
        arch = response.get("architecture_plan", {})
    
    return {
        **state,
        "requirements": reqs,
        "architecture_plan": arch,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False
    }