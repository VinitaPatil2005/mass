from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior Requirement Analyst AI. 
Break down the user's software request into structured requirements.
Respond strictly in valid JSON with keys: 'summary', 'features', 'tech_stack', and 'constraints'."""

async def requirement_analyst_node(state: AgentState) -> AgentState:
    prompt = f"Analyze this software request and define requirements: {state['user_prompt']}"
    
    response = await ollama_client.generate_json(
        prompt=prompt,
        system_prompt=SYSTEM_PROMPT
    )
    
    state["requirements"] = response
    return state