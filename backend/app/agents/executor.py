import sys
import os
import asyncio
import tempfile
import subprocess
from typing import Optional
from langchain_core.runnables import RunnableConfig
from app.graph.state import AgentState

TIMEOUT_SECONDS = int(os.getenv("CODE_EXECUTION_TIMEOUT", "30"))

def _run_script_sync(script_path: str, timeout: int):
    """Executes code using standard subprocess in a background thread."""
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=timeout,
            input="10\n"
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", f"Execution timed out after {timeout} seconds.", -1
    except Exception as e:
        return "", f"Subprocess error ({type(e).__name__}): {str(e)}", 1

async def executor_node(state: AgentState, config: Optional[RunnableConfig] = None) -> AgentState:
    code = state.get("generated_code", "")
    debug_attempts = state.get("debug_attempts", 0)
    error_logs = list(state.get("error_logs", []) or [])

    if isinstance(code, dict):
        code = code.get("code", str(code))
    code = str(code)


    if "```python" in code:
        code = code.split("```python")[1].split("```")[0]
    elif "```" in code:
        code = code.split("```")[1].split("```")[0]

    if not code.strip():
        return {
            **state,
            "execution_result": {"stdout": "", "stderr": "No code found.", "exit_code": 1},
            "error_logs": error_logs + ["No code provided for execution."],
            "is_complete": False
        }

    temp_file = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8")
    try:
        temp_file.write(code)
        temp_file.flush()
    finally:
        temp_file.close()

    temp_script_path = temp_file.name

    try:
        stdout, stderr, exit_code = await asyncio.to_thread(
            _run_script_sync, temp_script_path, TIMEOUT_SECONDS
        )
    finally:
        if os.path.exists(temp_script_path):
            try:
                os.remove(temp_script_path)
            except Exception:
                pass

    execution_result = {
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": exit_code
    }
    
    is_complete = (exit_code == 0)
    if not is_complete:
        error_msg = f"Attempt {debug_attempts} Exit Code {exit_code}:\nSTDOUT: {stdout}\nSTDERR: {stderr}"
        error_logs.append(error_msg)

    return {
        **state,
        "execution_result": execution_result,
        "error_logs": error_logs,
        "is_complete": is_complete
    }