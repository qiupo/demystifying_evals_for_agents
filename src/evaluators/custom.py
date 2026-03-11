from .base import BaseEvaluator, EvaluationResult
from typing import Any, Optional, Dict, Callable
import structlog

logger = structlog.get_logger()


class CustomEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str,
        evaluation_func: Callable,
        weight: float = 1.0,
        **kwargs
    ):
        super().__init__(name, weight)
        self.evaluation_func = evaluation_func
        self.kwargs = kwargs
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        try:
            import asyncio
            
            if asyncio.iscoroutinefunction(self.evaluation_func):
                result = await self.evaluation_func(
                    test_case=test_case,
                    actual_output=actual_output,
                    expected_output=expected_output,
                    **self.kwargs,
                    **kwargs
                )
            else:
                result = self.evaluation_func(
                    test_case=test_case,
                    actual_output=actual_output,
                    expected_output=expected_output,
                    **self.kwargs,
                    **kwargs
                )
            
            if isinstance(result, EvaluationResult):
                return result
            elif isinstance(result, dict):
                return EvaluationResult(
                    evaluator_name=self.name,
                    score=result.get('score', 0.0),
                    details=result.get('details', {}),
                    passed=result.get('passed', True),
                    error=result.get('error')
                )
            elif isinstance(result, (int, float)):
                return EvaluationResult(
                    evaluator_name=self.name,
                    score=float(result),
                    passed=result >= 0.6
                )
            else:
                return EvaluationResult(
                    evaluator_name=self.name,
                    score=0.0,
                    error=f"Invalid result type: {type(result)}",
                    passed=False
                )
        except Exception as e:
            self.logger.error("custom_evaluation_failed", error=str(e))
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.0,
                error=str(e),
                passed=False
            )


class CompositeEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str,
        evaluators: list,
        weights: Optional[Dict[str, float]] = None,
        aggregation: str = "weighted_average"
    ):
        super().__init__(name)
        self.evaluators = evaluators
        self.weights = weights or {}
        self.aggregation = aggregation
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        import asyncio
        
        tasks = []
        for evaluator in self.evaluators:
            tasks.append(
                evaluator.evaluate(
                    test_case=test_case,
                    actual_output=actual_output,
                    expected_output=expected_output,
                    **kwargs
                )
            )
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        valid_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.error(
                    "evaluator_failed",
                    evaluator=self.evaluators[i].name,
                    error=str(result)
                )
            else:
                valid_results.append(result)
        
        if not valid_results:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.0,
                error="All evaluators failed",
                passed=False
            )
        
        overall_score = self._aggregate_scores(valid_results)
        
        details = {
            "individual_results": [
                {
                    "evaluator": r.evaluator_name,
                    "score": r.score,
                    "passed": r.passed
                }
                for r in valid_results
            ],
            "aggregation_method": self.aggregation
        }
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=overall_score,
            details=details,
            passed=overall_score >= 0.6
        )
    
    def _aggregate_scores(self, results: list) -> float:
        if self.aggregation == "weighted_average":
            total_weight = 0.0
            weighted_sum = 0.0
            
            for result in results:
                weight = self.weights.get(result.evaluator_name, 1.0)
                weighted_sum += result.score * weight
                total_weight += weight
            
            return weighted_sum / total_weight if total_weight > 0 else 0.0
        
        elif self.aggregation == "average":
            return sum(r.score for r in results) / len(results)
        
        elif self.aggregation == "min":
            return min(r.score for r in results)
        
        elif self.aggregation == "max":
            return max(r.score for r in results)
        
        else:
            return sum(r.score for r in results) / len(results)
