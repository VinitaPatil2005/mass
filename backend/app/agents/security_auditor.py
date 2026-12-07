import json
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior Application Security Auditor AI.
Audit the backend code and API design for OWASP Top 10 vulnerabilities, auth flaws, and injection risks.
Keep findings concise so the JSON fits within token limits.
Respond strictly in valid JSON with keys:
- "risk_level": "LOW" | "MEDIUM" | "HIGH"
- "vulnerabilities": [{"severity": string, "issue": string, "remediation": string}]
- "security_checklist": [string]
"""


async def security_auditor_node(state: AgentState) -> dict:
    """Audits generated backend code and endpoints for security vulnerabilities."""
    backend = state.get("backend_code") or {}
    requirements = state.get("requirements") or {}

    prompt = (
        f"Requirements: {json.dumps(requirements)}\n"
        f"Backend Code: {json.dumps(backend)}\n"
        "Perform a concise security audit and return valid JSON."
    )

    try:
        response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )
        return {"security_report": response}

    except Exception as e:
        return {
            "security_report": None,
            "error_logs": [f"[Security Auditor Error]: {str(e)}"],
        }