from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List
import yaml
from pathlib import Path

from src.models.base import Agent, AgentStatus
from src.models.schemas import AgentCreate, AgentResponse
from src.api.main import get_db
from src.core.agent_manager import AgentManager
from config.settings import settings

router = APIRouter()

agent_manager = AgentManager()


@router.on_event("startup")
async def startup():
    config_path = Path("config/agents.yaml")
    if config_path.exists():
        agent_manager.load_from_yaml(str(config_path))
    await agent_manager.initialize_all_agents()


@router.get("/", response_model=List[AgentResponse])
async def list_agents(db: Session = Depends(get_db)):
    agents = db.query(Agent).all()
    return agents


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.post("/", response_model=AgentResponse)
async def create_agent(agent: AgentCreate, db: Session = Depends(get_db)):
    try:
        agent_id = agent_manager.register_agent_from_config(agent.model_dump())
        
        db_agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not db_agent:
            raise HTTPException(status_code=500, detail="Failed to create agent")
        
        return db_agent
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: str,
    agent_update: AgentCreate,
    db: Session = Depends(get_db)
):
    db_agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not db_agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    for key, value in agent_update.model_dump(exclude_unset=True).items():
        setattr(db_agent, key, value)
    
    db.commit()
    db.refresh(db_agent)
    
    return db_agent


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str, db: Session = Depends(get_db)):
    db_agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not db_agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    db.delete(db_agent)
    db.commit()
    
    agent_manager.remove_agent(agent_id)
    
    return {"message": "Agent deleted successfully"}


@router.post("/{agent_id}/health-check")
async def health_check_agent(agent_id: str):
    is_healthy = await agent_manager.health_check_agent(agent_id)
    return {
        "agent_id": agent_id,
        "healthy": is_healthy
    }


@router.get("/{agent_id}/stats")
async def get_agent_stats(agent_id: str):
    agent = agent_manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return agent.get_stats()
