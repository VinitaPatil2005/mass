"""BaseAgent — JSON extraction + Pydantic validation + fallback."""
import json, logging, re, time
from typing import Type
from pydantic import BaseModel, ValidationError
from app.core.llm import get_llm

logger = logging.getLogger(__name__)

class BaseAgent:
    name: str = "base"
    system_prompt: str = ""

    def _get_llm(self):
        return get_llm()

    @staticmethod
    def _extract_json(text: str) -> str:
        text = re.sub(r"```(?:json)?\s*", "", text)
        text = re.sub(r"```\s*", "", text)
        m = re.search(r"\{.*\}", text, re.DOTALL)
        return m.group(0) if m else text

    def parse_structured(self, raw: str, schema: Type[BaseModel]) -> BaseModel:
        j = self._extract_json(raw)
        try:
            return schema.model_validate(json.loads(j))
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning("%s parse failed: %s | raw=%.300s", self.name, e, raw)
            raise ValueError(f"parse {self.name} as {schema.__name__}: {e}") from e
