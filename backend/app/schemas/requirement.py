from typing import List, Optional
from pydantic import BaseModel, Field

class RequirementAgentOutput(BaseModel):
    """LLM must return this JSON — also used for DB + API."""
    project_name: str = Field(..., description="slug like task-manager")
    functional_requirements: List[str]
    non_functional_requirements: List[str] = Field(default_factory=list)
    user_stories: List[str]
    acceptance_criteria: List[str]
    constraints: List[str] = Field(default_factory=list)
    ambiguities: List[str] = Field(default_factory=list)

class RequirementsOut(RequirementAgentOutput):
    id: str
    project_id: str
    raw_output: Optional[str] = None
    model_config = {"from_attributes": True}
