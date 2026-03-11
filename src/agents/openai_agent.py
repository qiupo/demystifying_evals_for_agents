from .base import BaseAgent, AgentResponse, RateLimitConfig
from typing import Dict, Any, Optional, List, AsyncIterator
import asyncio
from openai import AsyncOpenAI
import structlog

logger = structlog.get_logger()


class OpenAIAgent(BaseAgent):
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
            provider="openai",
            model=model,
            parameters=parameters,
            rate_limit=rate_limit
        )
        self.api_key = api_key
        self.base_url = base_url
        self.client: Optional[AsyncOpenAI] = None
    
    async def initialize(self) -> None:
        try:
            self.client = AsyncOpenAI(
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
        
        messages = []
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})
        
        params = {
            "model": self.model,
            "messages": messages,
            **self.parameters,
            **kwargs
        }
        
        try:
            response = await self.client.chat.completions.create(**params)
            
            content = response.choices[0].message.content
            tokens_used = {
                "input": response.usage.prompt_tokens,
                "output": response.usage.completion_tokens,
                "total": response.usage.total_tokens
            }
            
            metadata = {
                "model": response.model,
                "finish_reason": response.choices[0].finish_reason,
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
        
        messages = []
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})
        
        params = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            **self.parameters,
            **kwargs
        }
        
        try:
            stream = await self.client.chat.completions.create(**params)
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            self.logger.error("streaming_error", error=str(e))
            raise
    
    async def health_check(self) -> bool:
        try:
            if not self._is_initialized:
                await self.initialize()
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "test"}],
                max_tokens=5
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
