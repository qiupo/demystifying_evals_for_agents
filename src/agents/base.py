from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
import asyncio
import time
from tenacity import retry, stop_after_attempt, wait_exponential
import structlog

logger = structlog.get_logger()


@dataclass
class AgentResponse:
    content: str
    tokens_used: Dict[str, int] = field(default_factory=dict)
    response_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    success: bool = True


@dataclass
class RateLimitConfig:
    requests_per_minute: int = 60
    tokens_per_minute: int = 90000
    requests_per_second: float = 1.0


class BaseAgent(ABC):
    def __init__(
        self,
        agent_id: str,
        name: str,
        provider: str,
        model: str,
        parameters: Optional[Dict[str, Any]] = None,
        rate_limit: Optional[RateLimitConfig] = None
    ):
        self.agent_id = agent_id
        self.name = name
        self.provider = provider
        self.model = model
        self.parameters = parameters or {}
        self.rate_limit = rate_limit or RateLimitConfig()
        
        self._request_timestamps: List[float] = []
        self._token_counts: List[tuple] = []
        self._is_initialized = False
        
        self.logger = logger.bind(
            agent_id=agent_id,
            agent_name=name,
            provider=provider
        )
    
    @abstractmethod
    async def initialize(self) -> None:
        pass
    
    @abstractmethod
    async def execute(
        self,
        prompt: str,
        context: Optional[str] = None,
        tools: Optional[List[str]] = None,
        **kwargs
    ) -> AgentResponse:
        pass
    
    @abstractmethod
    async def execute_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        **kwargs
    ) -> AsyncIterator[str]:
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        pass
    
    @abstractmethod
    async def close(self) -> None:
        pass
    
    def _check_rate_limit(self) -> bool:
        current_time = time.time()
        
        self._request_timestamps = [
            ts for ts in self._request_timestamps
            if current_time - ts < 60
        ]
        
        if len(self._request_timestamps) >= self.rate_limit.requests_per_minute:
            self.logger.warning("rate_limit_exceeded", limit=self.rate_limit.requests_per_minute)
            return False
        
        self._request_timestamps.append(current_time)
        return True
    
    def _wait_for_rate_limit(self, wait_time: float = 1.0) -> None:
        time.sleep(wait_time)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def execute_with_retry(
        self,
        prompt: str,
        context: Optional[str] = None,
        tools: Optional[List[str]] = None,
        **kwargs
    ) -> AgentResponse:
        if not self._check_rate_limit():
            await asyncio.sleep(1)
        
        try:
            start_time = time.time()
            response = await self.execute(prompt, context, tools, **kwargs)
            response.response_time = time.time() - start_time
            return response
        except Exception as e:
            self.logger.error("execution_failed", error=str(e))
            return AgentResponse(
                content="",
                error=str(e),
                success=False
            )
    
    def update_parameters(self, **kwargs) -> None:
        self.parameters.update(kwargs)
        self.logger.info("parameters_updated", parameters=kwargs)
    
    def get_stats(self) -> Dict[str, Any]:
        current_time = time.time()
        recent_requests = len([
            ts for ts in self._request_timestamps
            if current_time - ts < 60
        ])
        
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "provider": self.provider,
            "model": self.model,
            "requests_last_minute": recent_requests,
            "rate_limit": {
                "requests_per_minute": self.rate_limit.requests_per_minute,
                "tokens_per_minute": self.rate_limit.tokens_per_minute
            },
            "is_initialized": self._is_initialized
        }
    
    async def __aenter__(self):
        if not self._is_initialized:
            await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
