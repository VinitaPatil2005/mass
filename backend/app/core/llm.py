"""Pluggable LLM — Ollama local default, fallback dummy for tests."""
import logging
import httpx
from app.core.config import get_settings

logger = logging.getLogger(__name__)

def get_llm(model: str | None = None, temperature: float = 0.2):
    settings = get_settings()
    _model = model or settings.ollama_model
    _base = settings.ollama_base_url
    try:
        from langchain_ollama import ChatOllama
        return ChatOllama(model=_model, base_url=_base, temperature=temperature, timeout=settings.ollama_timeout)
    except ImportError:
        logger.warning("langchain-ollama not installed — dummy LLM")
        class Dummy:
            async def ainvoke(self, msgs):
                return type("M", (), {"content": '{"error":"dummy — ollama not configured"}'})()
        return Dummy()

async def check_ollama_health() -> dict:
    s = get_settings()
    url = f"{s.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(url)
            r.raise_for_status()
            models = [m.get("name") for m in r.json().get("models", [])]
            return {"status": "up", "base_url": s.ollama_base_url, "configured_model": s.ollama_model, "models": models, "configured_model_available": s.ollama_model in models}
    except Exception as e:
        return {"status": "down", "base_url": s.ollama_base_url, "configured_model": s.ollama_model, "error": str(e), "models": []}
