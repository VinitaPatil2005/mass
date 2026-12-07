import httpx
import os
import json
import re
import psutil
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

class OllamaClient:
    def __init__(self):
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
  
        self.physical_cores = psutil.cpu_count(logical=False) or 4

    def refresh_config(self):
        """Reload environment settings dynamically without restarting app."""
        load_dotenv(override=True)
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
        self.physical_cores = psutil.cpu_count(logical=False) or 4

    async def generate_json(self, prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        url = f"{self.base_url}/api/generate"
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "keep_alive": -1,  
            "options": {
                "num_ctx": 2048,                
                "num_thread": self.physical_cores, 
                "num_predict": 768,             
                "temperature": 0.1,            
                "top_p": 0.95
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=300.0) as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
                raw_response = data.get("response", "{}")
                
               
                try:
                    return json.loads(raw_response)
                except json.JSONDecodeError:
                   
                    match = re.search(r'\{.*\}', raw_response, re.DOTALL)
                    if match:
                        return json.loads(match.group(0))
                    raise ValueError(f"Could not parse valid JSON from response: {raw_response}")

            except Exception as e:
                raise RuntimeError(f"Ollama generation failed ({self.model}): {str(e)}")

    async def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": -1,
            "options": {
                "num_ctx": 2048,
                "num_thread": self.physical_cores,
                "num_predict": 768,
                "temperature": 0.1,
                "top_p": 0.95,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()

    async def check_health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                return res.status_code == 200
        except Exception:
            return False

ollama_client = OllamaClient()