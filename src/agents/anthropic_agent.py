from .base import BaseAgent, AgentResponse, RateLimitConfig
from typing import Dict, Any, Optional, List, AsyncIterator
import asyncio
from anthropic import AsyncAnthropic
import structlog

logger = structlog.get_logger()


class AnthropicAgent(BaseAgent):
    def __init__(
        self,
        agent_id: str,
        name: str,
        model: str,
        api_key: str,
        parameters: Optional[Dict[str, Any]] = None,
        rate_limit: Optional[RateLimitConfig] = None,
        base_url: Optional[str] = None
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            provider="anthropic",
            model=model,
            parameters=parameters,
            rate_limit=rate_limit
        )
        self.api_key = api_key
        self.base_url = base_url
        self.client: Optional[AsyncAnthropic] = None
    
    async def initialize(self) -> None:
        try:
            self.client = AsyncAnthropic(
                api_key=self.api_key,
                base_url=self.base_url
            )
            self._is_initialized = True
            self.logger.info("agent_initialized", model=self.model)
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
        
        max_tokens = self.parameters.get("max_tokens", 4096)
        temperature = self.parameters.get("temperature", 0.7)
        
        params = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", max_tokens),
            "temperature": kwargs.get("temperature", temperature),
        }
        
        if context:
            params["system"] = context
        
        params["messages"] = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.client.messages.create(**params)
            
            content = response.content[0].text
            tokens_used = {
                "input": response.usage.input_tokens,
                "output": response.usage.output_tokens,
                "total": response.usage.input_tokens + response.usage.output_tokens
            }
            
            metadata = {
                "model": response.model,
                "stop_reason": response.stop_reason,
                "response_id": response.id
            }
            
            return AgentResponse(
                content=content,
                tokens_used=tokens_used,
                metadata=metadata,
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
        if not self._is_initialized:
            await self.initialize()
        
        max_tokens = self.parameters.get("max_tokens", 4096)
        
        params = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", max_tokens),
            "messages": [{"role": "user", "content": prompt}],
        }
        
        if context:
            params["system"] = context
        
        try:
            async with self.client.messages.stream(**params) as stream:
                async for text in stream.text_stream:
                    yield text
        except Exception as e:
            self.logger.error("streaming_error", error=str(e))
            raise
    
    async def health_check(self) -> bool:
        try:
            if not self._is_initialized:
                await self.initialize()
            
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=5,
                messages=[{"role": "user", "content": "test"}]
            )
            return True
        except Exception as e:
            self.logger.error("health_check_failed", error=str(e))
            return False
    
    async def close(self) -> None:
        if self.client:
            await self.client.close()
            self._is_initialized = False
            self.logger.info("agent_closed")
