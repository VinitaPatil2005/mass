"""Central config via pydantic-settings — Supabase primary, SQLite fallback, Ollama configurable."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"
    ollama_timeout: int = 120
    database_url: str = "sqlite:///./mass.db"  # override with Supabase postgresql+psycopg2://
    supabase_url: str = ""
    supabase_anon_key: str = ""
    max_debug_iterations: int = 3
    backend_port: int = 8005
    cors_origins: str = "http://localhost:5173"

    # Agent workspace tools
    enable_agent_tools: bool = True
    workspace_root: str = "./generated_projects"
    command_timeout: int = 60
    allowed_commands: str = ""  # comma-separated override; empty = per-agent policy

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self):
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
