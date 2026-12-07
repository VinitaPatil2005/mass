from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Lead Software Architect AI.
Analyze the provided software requirements and design a technical architecture plan.
Respond strictly in valid JSON with the following keys:
- 'file_structure': List of target files/modules
- 'main_module': The primary entry file
- 'components': List of key classes/functions with signatures
- 'design_notes': Strategic architectural considerations"""

async def architect_node(state: AgentState) -> AgentState:
    requirements = state.get("requirements", {})
    prompt = (
        f"Design a modular architecture for this task based on the requirements:\n"
        f"Task: {state['user_prompt']}\n"
        f"Requirements: {requirements}"
    )
    
    response = await ollama_client.generate_json(
        prompt=prompt,
        system_prompt=SYSTEM_PROMPT
    )
    
    state["architecture_plan"] = response
    return state