import pytest
from app.agents.requirement import RequirementAgent
from app.schemas.requirement import RequirementAgentOutput

def test_extract_json():
    from app.agents.base import BaseAgent
    raw = '```json\n{"project_name":"t","functional_requirements":["a"],"non_functional_requirements":[],"user_stories":["s"],"acceptance_criteria":["c"]}\n```'
    assert '"project_name"' in BaseAgent._extract_json(raw)

@pytest.mark.asyncio
async def test_requirement_fallback():
    agent = RequirementAgent()
    out = await agent.run({"project_id":"p1","user_requirement":"Build a blog with posts and comments, auth, search"})
    assert "requirements" in out
    RequirementAgentOutput.model_validate(out["requirements"])
    assert len(out["requirements"]["functional_requirements"]) >= 1

@pytest.mark.asyncio
async def test_requirement_long():
    agent = RequirementAgent()
    long_req = "Build a task management application with user registration, login, task creation, task assignment, task status, search, filtering, and an admin dashboard."
    out = await agent.run({"project_id":"p1","user_requirement": long_req})
    assert out["current_stage"] == "requirement_done"
    assert out["requirements"]["project_name"]
