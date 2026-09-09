from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from pydantic import BaseModel
from typing import Optional, Dict, Any

from app.database.session import get_db, engine, Base
from app.database.models import GenerationLog
from app.core.ollama_client import ollama_client

app = FastAPI(
    title="MASS — Multi-Agent Software Engineering System API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PromptRequest(BaseModel):
    prompt: str
    system_prompt: Optional[str] = None

@app.on_event("startup")
async def startup():
  
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

@app.get("/")
async def root():
    return {"message": "MASS API is running"}

@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
   
    db_ok = False
    try:
        res = await db.execute(text("SELECT 1"))
        db_ok = res.scalar() == 1
    except Exception:
        db_ok = False

    
    ollama_ok = await ollama_client.check_health()

    return {
        "status": "healthy" if (db_ok and ollama_ok) else "degraded",
        "services": {
            "database_supabase": "connected" if db_ok else "disconnected",
            "ollama_runtime": "connected" if ollama_ok else "disconnected"
        }
    }

@app.post("/api/generate")
async def generate_code(
    request: PromptRequest, 
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    try:
    
        result = await ollama_client.generate_json(
            prompt=request.prompt, 
            system_prompt=request.system_prompt
        )
        
        extracted_code = result.get("code", "") if isinstance(result, dict) else str(result)

      
        log_entry = GenerationLog(
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            generated_code=extracted_code,
            execution_status="generated"
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)

        return {
            "status": "success", 
            "log_id": str(log_entry.id),
            "data": result
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))