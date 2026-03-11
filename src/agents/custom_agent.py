from .base import BaseAgent, AgentResponse, RateLimitConfig
from typing import Dict, Any, Optional, List, AsyncIterator, Callable
import asyncio
import structlog

logger = structlog.get_logger()


class CustomAgent(BaseAgent):
    def __init__(
        self,
        agent_id: str,
        name: str,
        model: str,
        execute_func: Callable,
        initialize_func: Optional[Callable] = None,
        close_func: Optional[Callable] = None,
        health_check_func: Optional[Callable] = None,
        parameters: Optional[Dict[str, Any]] = None,
        rate_limit: Optional[RateLimitConfig] = None
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            provider="custom",
            model=model,
            parameters=parameters,
            rate_limit=rate_limit
        )
        
        self.execute_func = execute_func
        self.initialize_func = initialize_func
        self.close_func = close_func
        self.health_check_func = health_check_func
    
    async def initialize(self) -> None:
        try:
            if self.initialize_func:
                if asyncio.iscoroutinefunction(self.initialize_func):
                    await self.initialize_func()
                else:
                    self.initialize_func()
            
            self._is_initialized = True
            self.logger.info("custom_agent_initialized", model=self.model)
        except Exception as e:
            self.logger.error("initialization_failed", error=str(e))
            raise
    
    async def execute(
        self,
        prompt: str,
        context: Optional[str] = None,
        tools: Optional[List[str]] = None,
        **kwargs
    ) -> AgentResponse:
        if not self._is_initialized:
            await self.initialize()
        
        try:
            if asyncio.iscoroutinefunction(self.execute_func):
                result = await self.execute_func(
                    prompt=prompt,
                    context=context,
                    tools=tools,
                    **self.parameters,
                    **kwargs
                )
            else:
                result = self.execute_func(
                    prompt=prompt,
                    context=context,
                    tools=tools,
                    **self.parameters,
                    **kwargs
                )
            
            if isinstance(result, AgentResponse):
                return result
            elif isinstance(result, str):
                return AgentResponse(content=result, success=True)
            elif isinstance(result, dict):
                return AgentResponse(
                    content=result.get("content", ""),
                    tokens_used=result.get("tokens_used", {}),
                    metadata=result.get("metadata", {}),
                    success=result.get("success", True),
                    error=result.get("error")
                )
            else:
                return AgentResponse(
                    content=str(result),
                    success=True
                )
        except Exception as e:
            self.logger.error("execution_error", error=str(e))
            return AgentResponse(
                content="",
                error=str(e),
                success=False
            )
    
    async def execute_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        **kwargs
    ) -> AsyncIterator[str]:
        raise NotImplementedError("Streaming not implemented for custom agents")
    
    async def health_check(self) -> bool:
        try:
            if not self._is_initialized:
                await self.initialize()
            
            if self.health_check_func:
                if asyncio.iscoroutinefunction(self.health_check_func):
                    return await self.health_check_func()
                else:
                    return self.health_check_func()
            
            response = await self.execute("test")
            return response.success
        except Exception as e:
            self.logger.error("health_check_failed", error=str(e))
            return False
    
    async def close(self) -> None:
        try:
            if self.close_func:
                if asyncio.iscoroutinefunction(self.close_func):
                    await self.close_func()
                else:
                    self.close_func()
            
            self._is_initialized = False
            self.logger.info("custom_agent_closed")
        except Exception as e:
            self.logger.error("close_failed", error=str(e))
