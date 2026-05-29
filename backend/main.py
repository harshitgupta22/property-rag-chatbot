import os
import sys
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

# Ensure current directory is in system path for local imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db_manager import DatabaseManager
from faq_indexer import FAQIndexer
from agent import AgentOrchestrator

# Initialize core modules
db_manager = DatabaseManager()
faq_indexer = FAQIndexer()
agent_orchestrator = AgentOrchestrator(db_manager, faq_indexer)

app = FastAPI(title="BidBot Property RAG API", version="1.0.0")

# Enable CORS for local client development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API schemas
class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage]

class ConfigData(BaseModel):
    gemini_api_key: Optional[str] = ""
    use_mysql: bool = False
    mysql_host: Optional[str] = "localhost"
    mysql_user: Optional[str] = ""
    mysql_password: Optional[str] = ""
    mysql_database: Optional[str] = ""
    mysql_port: Optional[int] = 3306

@app.get("/api/status")
async def get_status():
    """
    Returns connection statuses of properties database, FAQ spreadsheet index, and Gemini API key.
    """
    db_status = db_manager.get_status()
    faq_status = faq_indexer.get_status()
    api_key_set = bool(os.getenv("GEMINI_API_KEY"))
    
    return {
        "database": db_status,
        "faq_index": faq_status,
        "gemini_api": {
            "key_configured": api_key_set,
            "status": "Ready" if api_key_set else "Missing (Running in offline fallback mode)"
        }
    }

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Exposes chat capabilities. Translates natural queries into SQL searches or FAQ retrievals.
    """
    # Format message history to dict list
    history_dicts = [{"role": m.role, "content": m.content} for m in request.history]
    
    try:
        response = agent_orchestrator.chat(request.message, history_dicts)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/index-faqs")
async def index_faqs():
    """
    Triggers re-indexing of the FAQ Excel sheet. Re-computes embeddings.
    """
    try:
        success = faq_indexer.build_index()
        # Reload FAQ data in orchestrator
        agent_orchestrator.faq = faq_indexer
        
        return {
            "success": success,
            "status": faq_indexer.get_status()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to index FAQs: {str(e)}")

@app.post("/api/save-config")
async def save_config(config: ConfigData):
    """
    Saves system configurations to the local .env file and re-initializes databases and agent connections.
    """
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    
    env_lines = [
        f"GEMINI_API_KEY={config.gemini_api_key or ''}",
        f"USE_MYSQL={'true' if config.use_mysql else 'false'}",
        f"MYSQL_HOST={config.mysql_host or 'localhost'}",
        f"MYSQL_USER={config.mysql_user or ''}",
        f"MYSQL_PASSWORD={config.mysql_password or ''}",
        f"MYSQL_DATABASE={config.mysql_database or ''}",
        f"MYSQL_PORT={config.mysql_port or 3306}"
    ]
    
    try:
        with open(env_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(env_lines) + "\n")
            
        # Reload OS environment variables
        os.environ["GEMINI_API_KEY"] = config.gemini_api_key or ""
        os.environ["USE_MYSQL"] = "true" if config.use_mysql else "false"
        os.environ["MYSQL_HOST"] = config.mysql_host or "localhost"
        os.environ["MYSQL_USER"] = config.mysql_user or ""
        os.environ["MYSQL_PASSWORD"] = config.mysql_password or ""
        os.environ["MYSQL_DATABASE"] = config.mysql_database or ""
        os.environ["MYSQL_PORT"] = str(config.mysql_port or 3306)
        
        # Re-initialize modules
        db_manager.use_mysql = config.use_mysql
        db_manager.mysql_host = config.mysql_host
        db_manager.mysql_user = config.mysql_user
        db_manager.mysql_password = config.mysql_password
        db_manager.mysql_database = config.mysql_database
        db_manager.mysql_port = config.mysql_port or 3306
        
        db_manager.test_connection()
        faq_indexer.load_data()
        
        # Build index if key is present and we haven't indexed yet
        if config.gemini_api_key:
            faq_indexer.build_index(config.gemini_api_key)
            
        agent_orchestrator.initialize_client()
        
        return {
            "success": True,
            "message": "Configuration saved and engines re-initialized successfully!",
            "status": {
                "database": db_manager.get_status(),
                "faq_index": faq_indexer.get_status(),
                "gemini_api": {
                    "key_configured": bool(config.gemini_api_key),
                    "status": "Ready" if config.gemini_api_key else "Missing API Key"
                }
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save configuration: {str(e)}")

# Mount the static frontend directory.
# If frontend directory exists, serve it directly at '/'
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    print(f"WARNING: Frontend directory not found at: {frontend_dir}. API will run without serving GUI files.")
