from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import structlog

logger = structlog.get_logger()


@dataclass
class EvaluationResult:
    evaluator_name: str
    score: float
    max_score: float = 1.0
    details: Dict[str, Any] = field(default_factory=dict)
    passed: bool = True
    error: Optional[str] = None


class BaseEvaluator(ABC):
    def __init__(self, name: str, weight: float = 1.0):
        self.name = name
        self.weight = weight
        self.logger = logger.bind(evaluator=name)
    
    @abstractmethod
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        pass
    
    def calculate_weighted_score(self, result: EvaluationResult) -> float:
        return (result.score / result.max_score) * self.weight
    
    def normalize_score(self, score: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
        return max(min_val, min(max_val, score))
