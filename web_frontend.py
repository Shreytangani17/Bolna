#!/usr/bin/env python3
"""
Web frontend for Bolna AI Agent Creator and Management
"""
import sys
import os
import asyncio
import json
import uuid
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import redis.asyncio as redis
from dotenv import load_dotenv
import uvicorn

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

load_dotenv("local_setup/.env")

app = FastAPI(title="Bolna AI Agent Manager")

# Create templates directory if it doesn't exist
os.makedirs("templates", exist_ok=True)
os.makedirs("static", exist_ok=True)

templates = Jinja2Templates(directory="templates")

class AgentManager:
    def __init__(self):
        self.redis_url = os.getenv('REDIS_URL', 'redis://127.0.0.1:6380')
        print(f"Redis URL: {self.redis_url}")
    
    async def get_redis_client(self):
        redis_pool = redis.ConnectionPool.from_url(self.redis_url, decode_responses=True)
        return redis.Redis.from_pool(redis_pool)
    
    async def create_agent(self, config):
        redis_client = await self.get_redis_client()
        agent_id = str(uuid.uuid4())
        
        agent_data = {
            "agent_name": config.get("agent_name", "Custom Agent"),
            "agent_type": "conversational",
            "llm_model": config.get("llm_model", "gpt-3.5-turbo"),
            "language": config.get("language", "english"),
            "voice_provider": config.get("voice_provider", "openai"),
            "voice_name": config.get("voice_name", "alloy"),
            "phone_number": config.get("phone_number"),
            "custom_prompt": config.get("prompt"),
            "assistant_status": "ready",
            "agent_welcome_message": f"Hello! I'm {config.get('agent_name', 'your assistant')}. How can I help you today?",
            "created_at": str(asyncio.get_event_loop().time()),
            "tasks": [{
                "task_type": "conversation",
                "tools_config": {
                    "llm_agent": {
                        "agent_flow_type": "streaming",
                        "model": config.get("llm_model", "gpt-3.5-turbo"),
                        "max_tokens": 150,
                        "temperature": 0.7,
                        "provider": "openai"
                    },
                    "transcriber": {
                        "provider": "deepgram",
                        "model": "nova-2",
                        "language": "en",
                        "stream": True
                    },
                    "synthesizer": {
                        "provider": "openai",
                        "provider_config": {
                            "voice": config.get("voice_name", "alloy"),
                            "model": "tts-1"
                        },
                        "stream": True
                    },
                    "input": {"provider": "default", "format": "wav"},
                    "output": {"provider": "default", "format": "wav"}
                },
                "toolchain": {
                    "execution": "parallel",
                    "pipelines": [["transcriber", "llm", "synthesizer"]]
                }
            }]
        }
        
        await redis_client.set(agent_id, json.dumps(agent_data))
        
        if config.get("phone_number"):
            await redis_client.set(f"phone:{config['phone_number']}", agent_id)
        
        return agent_id
    
    async def list_agents(self):
        redis_client = await self.get_redis_client()
        agent_keys = await redis_client.keys("*")
        agents = []
        
        for key in agent_keys:
            if not key.startswith("phone:"):
                try:
                    data = await redis_client.get(key)
                    if data:
                        agent_data = json.loads(data)
                        agents.append({
                            "agent_id": key,
                            "agent_name": agent_data.get("agent_name"),
                            "phone_number": agent_data.get("phone_number"),
                            "language": agent_data.get("language"),
                            "llm_model": agent_data.get("llm_model"),
                            "voice_name": agent_data.get("voice_name"),
                            "custom_prompt": agent_data.get("custom_prompt", "")[:100] + "..." if len(agent_data.get("custom_prompt", "")) > 100 else agent_data.get("custom_prompt", ""),
                            "status": agent_data.get("assistant_status")
                        })
                except:
                    continue
        
        return agents
    
    async def get_agent(self, agent_id):
        redis_client = await self.get_redis_client()
        data = await redis_client.get(agent_id)
        return json.loads(data) if data else None
    
    async def delete_agent(self, agent_id):
        redis_client = await self.get_redis_client()
        agent_data = await redis_client.get(agent_id)
        if agent_data:
            agent_config = json.loads(agent_data)
            phone_number = agent_config.get("phone_number")
            
            await redis_client.delete(agent_id)
            if phone_number:
                await redis_client.delete(f"phone:{phone_number}")
            return True
        return False

manager = AgentManager()

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    try:
        agents = await manager.list_agents()
        print(f"Found {len(agents)} agents")
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "agents": agents,
            "total_agents": len(agents)
        })
    except Exception as e:
        print(f"Dashboard error: {e}")
        return HTMLResponse(f"<h1>Error connecting to Redis: {e}</h1><p>Redis URL: {manager.redis_url}</p>")

@app.get("/create", response_class=HTMLResponse)
async def create_agent_form(request: Request):
    return templates.TemplateResponse("create_agent.html", {"request": request})

@app.post("/create")
async def create_agent(
    request: Request,
    agent_name: str = Form(...),
    llm_model: str = Form(...),
    language: str = Form(...),
    voice_name: str = Form(...),
    phone_number: str = Form(...),
    prompt: str = Form(...)
):
    config = {
        "agent_name": agent_name,
        "llm_model": llm_model,
        "language": language,
        "voice_provider": "openai",
        "voice_name": voice_name,
        "phone_number": phone_number,
        "prompt": prompt
    }
    
    try:
        agent_id = await manager.create_agent(config)
        return RedirectResponse(url=f"/agent/{agent_id}?created=true", status_code=303)
    except Exception as e:
        return templates.TemplateResponse("create_agent.html", {
            "request": request,
            "error": str(e)
        })

@app.get("/agent/{agent_id}", response_class=HTMLResponse)
async def view_agent(request: Request, agent_id: str, created: bool = False):
    agent = await manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return templates.TemplateResponse("agent_detail.html", {
        "request": request,
        "agent": agent,
        "agent_id": agent_id,
        "created": created
    })

@app.post("/agent/{agent_id}/delete")
async def delete_agent(agent_id: str):
    success = await manager.delete_agent(agent_id)
    if success:
        return RedirectResponse(url="/?deleted=true", status_code=303)
    else:
        raise HTTPException(status_code=404, detail="Agent not found")

@app.get("/test/{agent_id}", response_class=HTMLResponse)
async def test_agent(request: Request, agent_id: str):
    agent = await manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return templates.TemplateResponse("test_agent.html", {
        "request": request,
        "agent": agent,
        "agent_id": agent_id
    })

@app.get("/call/{agent_id}", response_class=HTMLResponse)
async def web_call(request: Request, agent_id: str):
    agent = await manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return templates.TemplateResponse("web_call.html", {
        "request": request,
        "agent": agent,
        "agent_id": agent_id
    })

async def test_redis():
    try:
        redis_client = await manager.get_redis_client()
        await redis_client.ping()
        keys = await redis_client.keys("*")
        print(f"Redis connected. Found {len(keys)} keys: {keys}")
        return True
    except Exception as e:
        print(f"Redis connection failed: {e}")
        return False

if __name__ == "__main__":
    print("Starting Bolna Web Frontend on http://localhost:8095")
    print(f"Redis URL: {manager.redis_url}")
    
    # Test Redis connection
    import asyncio
    asyncio.run(test_redis())
    
    uvicorn.run(app, host="0.0.0.0", port=8095)