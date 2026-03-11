from typing import Dict, List, Optional, Any
import yaml
import asyncio
from pathlib import Path
import structlog

from config.settings import settings
from src.agents import BaseAgent, OpenAIAgent, AnthropicAgent, CustomAgent, RateLimitConfig
from src.models.base import Agent as AgentModel, AgentStatus
from src.models.schemas import AgentConfig, AgentCreate
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

logger = structlog.get_logger()


class AgentManager:
    def __init__(self, db_session: Optional[Session] = None):
        self.agents: Dict[str, BaseAgent] = {}
        self.agent_configs: Dict[str, AgentConfig] = {}
        self.db_session = db_session
        self.logger = logger.bind(component="agent_manager")
    
    def load_from_yaml(self, config_path: str = "config/agents.yaml") -> None:
        path = Path(config_path)
        if not path.exists():
            self.logger.warning("config_file_not_found", path=config_path)
            return
        
        with open(path, 'r') as f:
            config = yaml.safe_load(f)
        
        for agent_config in config.get('agents', []):
            if agent_config.get('enabled', True):
                try:
                    self.register_agent_from_config(agent_config)
                except Exception as e:
                    self.logger.error(
                        "failed_to_register_agent",
                        agent_name=agent_config.get('name'),
                        error=str(e)
                    )
    
    def register_agent_from_config(self, config: Dict[str, Any]) -> str:
        agent_config = AgentConfig(**config)
        return self.register_agent(agent_config)
    
    def register_agent(self, config: AgentConfig) -> str:
        agent_id = config.name.lower().replace('-', '_')
        
        if agent_id in self.agents:
            self.logger.warning("agent_already_exists", agent_id=agent_id)
            return agent_id
        
        rate_limit = RateLimitConfig(
            requests_per_minute=config.rate_limit.get('requests_per_minute', 60),
            tokens_per_minute=config.rate_limit.get('tokens_per_minute', 90000)
        )
        
        agent: BaseAgent
        
        if config.provider == "openai":
            api_key = settings.openai_api_key
            if not api_key:
                raise ValueError("OpenAI API key not configured")
            
            agent = OpenAIAgent(
                agent_id=agent_id,
                name=config.name,
                model=config.model,
                api_key=api_key,
                parameters=config.parameters,
                rate_limit=rate_limit
            )
        
        elif config.provider == "anthropic":
            api_key = settings.anthropic_api_key
            if not api_key:
                raise ValueError("Anthropic API key not configured")
            
            agent = AnthropicAgent(
                agent_id=agent_id,
                name=config.name,
                model=config.model,
                api_key=api_key,
                parameters=config.parameters,
                rate_limit=rate_limit
            )
        
        else:
            raise ValueError(f"Unsupported provider: {config.provider}")
        
        self.agents[agent_id] = agent
        self.agent_configs[agent_id] = config
        
        if self.db_session:
            self._save_to_db(agent_id, config)
        
        self.logger.info(
            "agent_registered",
            agent_id=agent_id,
            name=config.name,
            provider=config.provider
        )
        
        return agent_id
    
    def register_custom_agent(
        self,
        name: str,
        execute_func,
        initialize_func=None,
        close_func=None,
        health_check_func=None,
        parameters: Optional[Dict[str, Any]] = None,
        rate_limit: Optional[Dict[str, int]] = None
    ) -> str:
        agent_id = name.lower().replace('-', '_')
        
        if agent_id in self.agents:
            self.logger.warning("agent_already_exists", agent_id=agent_id)
            return agent_id
        
        rate_limit_config = RateLimitConfig(**rate_limit) if rate_limit else RateLimitConfig()
        
        agent = CustomAgent(
            agent_id=agent_id,
            name=name,
            model="custom",
            execute_func=execute_func,
            initialize_func=initialize_func,
            close_func=close_func,
            health_check_func=health_check_func,
            parameters=parameters or {},
            rate_limit=rate_limit_config
        )
        
        self.agents[agent_id] = agent
        
        self.logger.info("custom_agent_registered", agent_id=agent_id, name=name)
        
        return agent_id
    
    def _save_to_db(self, agent_id: str, config: AgentConfig) -> None:
        if not self.db_session:
            return
        
        existing = self.db_session.query(AgentModel).filter_by(id=agent_id).first()
        
        if existing:
            existing.name = config.name
            existing.type = config.type
            existing.provider = config.provider
            existing.model = config.model
            existing.parameters = config.parameters
            existing.rate_limit = config.rate_limit
            existing.metadata = config.metadata
            existing.status = AgentStatus.ACTIVE if config.enabled else AgentStatus.INACTIVE
        else:
            agent_model = AgentModel(
                id=agent_id,
                name=config.name,
                type=config.type,
                provider=config.provider,
                model=config.model,
                parameters=config.parameters,
                rate_limit=config.rate_limit,
                metadata=config.metadata,
                status=AgentStatus.ACTIVE if config.enabled else AgentStatus.INACTIVE,
                enabled=config.enabled
            )
            self.db_session.add(agent_model)
        
        self.db_session.commit()
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        return self.agents.get(agent_id)
    
    def get_all_agents(self) -> Dict[str, BaseAgent]:
        return self.agents
    
    def get_agent_config(self, agent_id: str) -> Optional[AgentConfig]:
        return self.agent_configs.get(agent_id)
    
    async def initialize_agent(self, agent_id: str) -> bool:
        agent = self.get_agent(agent_id)
        if not agent:
            self.logger.error("agent_not_found", agent_id=agent_id)
            return False
        
        try:
            await agent.initialize()
            return True
        except Exception as e:
            self.logger.error("initialization_failed", agent_id=agent_id, error=str(e))
            return False
    
    async def initialize_all_agents(self) -> Dict[str, bool]:
        results = {}
        
        tasks = []
        for agent_id in self.agents:
            tasks.append(self.initialize_agent(agent_id))
        
        init_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for agent_id, result in zip(self.agents.keys(), init_results):
            if isinstance(result, Exception):
                results[agent_id] = False
                self.logger.error("initialization_error", agent_id=agent_id, error=str(result))
            else:
                results[agent_id] = result
        
        return results
    
    async def health_check_agent(self, agent_id: str) -> bool:
        agent = self.get_agent(agent_id)
        if not agent:
            return False
        
        try:
            return await agent.health_check()
        except Exception as e:
            self.logger.error("health_check_failed", agent_id=agent_id, error=str(e))
            return False
    
    async def health_check_all(self) -> Dict[str, bool]:
        results = {}
        
        tasks = [self.health_check_agent(aid) for aid in self.agents]
        check_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for agent_id, result in zip(self.agents.keys(), check_results):
            results[agent_id] = result if isinstance(result, bool) else False
        
        return results
    
    def remove_agent(self, agent_id: str) -> bool:
        if agent_id not in self.agents:
            return False
        
        del self.agents[agent_id]
        if agent_id in self.agent_configs:
            del self.agent_configs[agent_id]
        
        self.logger.info("agent_removed", agent_id=agent_id)
        return True
    
    async def close_all(self) -> None:
        close_tasks = []
        for agent in self.agents.values():
            close_tasks.append(agent.close())
        
        await asyncio.gather(*close_tasks, return_exceptions=True)
        self.logger.info("all_agents_closed")
    
    def get_agent_stats(self) -> Dict[str, Dict[str, Any]]:
        return {
            agent_id: agent.get_stats()
            for agent_id, agent in self.agents.items()
        }
