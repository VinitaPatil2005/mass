"""Requirement Analyst Agent — first agent (frontend-owned)."""
import logging, time
from app.agents.base import BaseAgent
from app.core.llm import get_llm
from app.schemas.requirement import RequirementAgentOutput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Requirement Analyst for MASS.
Parse user requirement into JSON with:
project_name (slug), functional_requirements[], non_functional_requirements[], user_stories[] (As a ... I want ... So that ...), acceptance_criteria[], constraints[], ambiguities[].
Return ONLY valid JSON, no markdown.
"""

class RequirementAgent(BaseAgent):
    name = "requirement_analyst"
    system_prompt = SYSTEM_PROMPT

    async def run(self, state: dict) -> dict:
        start = time.time()
        user_req = state.get("user_requirement", "")
        logger.info("RequirementAgent project=%s len=%s", state.get("project_id"), len(user_req))
        try:
            llm = get_llm()
            from langchain_core.messages import HumanMessage, SystemMessage
            resp = await llm.ainvoke([SystemMessage(content=self.system_prompt), HumanMessage(content=user_req)])
            raw = getattr(resp, "content", str(resp))
            parsed = self.parse_structured(raw, RequirementAgentOutput)
            logger.info("RequirementAgent success %.0fms", (time.time()-start)*1000)
            return {"requirements": parsed.model_dump(), "current_stage": "requirement_done", "messages": [{"role":"ai","content":raw}]}
        except Exception as e:
            logger.warning("RequirementAgent fallback: %s", e)
            fallback = RequirementAgentOutput(
                project_name="generated-project",
                functional_requirements=[s.strip() for s in user_req.split(",") if s.strip()][:8] or [user_req[:120]],
                non_functional_requirements=["Responsive UI","Secure auth","Scalable"],
                user_stories=[f"As a user, I want {user_req[:80]} so that I can achieve my goal"],
                acceptance_criteria=["All stated features implemented and tested"],
                constraints=[],
                ambiguities=["No explicit ambiguities — confirm scope"]
            )
            return {"requirements": fallback.model_dump(), "current_stage": "requirement_done", "messages": [{"role":"ai","content":fallback.model_dump_json()}]}
