import os
import httpx
from typing import Optional
from langchain_core.runnables import RunnableConfig
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

CODE_SYSTEM_PROMPT = """You are an Expert Python Developer.
Output STRICTLY executable Python code.
Rules:
- Do NOT output markdown formatting, ``` code blocks, or post-script markdown text.
- Do NOT wait for interactive user input via input(). Use hardcoded test parameters inside `if __name__ == '__main__':`.
- Ensure clean code imports and executable script structure."""

async def code_generator_node(state: AgentState, config: Optional[RunnableConfig] = None) -> AgentState:
    error_logs = state.get("error_logs", []) or []
    current_attempts = state.get("debug_attempts", 0)

 
    if error_logs:
        latest_error = error_logs[-1]
        prompt = (
            f"FIX THIS PYTHON CODE:\n"
            f"```python\n{state.get('generated_code', '')}\n```\n\n"
            f"ERROR:\n{latest_error}\n\n"
            f"Return ONLY the corrected, fully working Python code:"
        )
        current_attempts += 1
    else:
        prompt = (
            f"Write Python code for: {state['user_prompt']}\n"
            f"Architecture Plan: {state.get('architecture_plan', {})}"
        )

    url = f"{ollama_client.base_url}/api/generate"
    payload = {
        "model": ollama_client.model,
        "prompt": prompt,
        "system": CODE_SYSTEM_PROMPT,
        "stream": False,
        "keep_alive": -1,
        "options": {
            "num_ctx": 2048,
            "num_predict": 768,
            "temperature": 0.1,
            "num_thread": ollama_client.physical_cores
        }
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        res = await client.post(url, json=payload)
        res.raise_for_status()
        raw_code = res.json().get("response", "").strip()

    if raw_code.startswith("```"):
        lines = raw_code.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw_code = "\n".join(lines).strip()

    return {
        **state,
        "generated_code": raw_code,
        "debug_attempts": current_attempts
    }