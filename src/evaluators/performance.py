from .base import BaseEvaluator, EvaluationResult
from typing import Any, Optional, Dict, List
import statistics
import structlog

logger = structlog.get_logger()


class PerformanceEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "performance",
        weight: float = 0.7,
        response_time_threshold: float = 10.0
    ):
        super().__init__(name, weight)
        self.response_time_threshold = response_time_threshold
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        response_time: Optional[float] = None,
        tokens_used: Optional[Dict[str, int]] = None,
        **kwargs
    ) -> EvaluationResult:
        scores = {}
        details = {}
        
        if response_time is not None:
            scores['response_time'] = self._evaluate_response_time(response_time)
            details['response_time'] = response_time
            details['response_time_score'] = scores['response_time']
        
        if tokens_used:
            scores['token_efficiency'] = self._evaluate_token_efficiency(tokens_used)
            details['tokens_used'] = tokens_used
            details['token_efficiency_score'] = scores['token_efficiency']
        
        overall_score = statistics.mean(scores.values()) if scores else 0.5
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=overall_score,
            details=details,
            passed=overall_score >= 0.5
        )
    
    def _evaluate_response_time(self, response_time: float) -> float:
        if response_time <= 1.0:
            return 1.0
        elif response_time <= 3.0:
            return 0.9
        elif response_time <= 5.0:
            return 0.7
        elif response_time <= self.response_time_threshold:
            return 0.5
        else:
            return 0.2


class LatencyEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "latency",
        weight: float = 0.6,
        target_latency: float = 2.0
    ):
        super().__init__(name, weight)
        self.target_latency = target_latency
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        latency_metrics: Optional[Dict[str, float]] = None,
        **kwargs
    ) -> EvaluationResult:
        if not latency_metrics:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.5,
                details={"message": "No latency metrics provided"},
                passed=True
            )
        
        scores = {}
        
        if 'ttft' in latency_metrics:
            scores['ttft'] = self._score_latency(latency_metrics['ttft'], self.target_latency * 0.3)
        
        if 'total_time' in latency_metrics:
            scores['total_time'] = self._score_latency(latency_metrics['total_time'], self.target_latency)
        
        if 'p50' in latency_metrics:
            scores['p50'] = self._score_latency(latency_metrics['p50'], self.target_latency)
        
        if 'p95' in latency_metrics:
            scores['p95'] = self._score_latency(latency_metrics['p95'], self.target_latency * 1.5)
        
        if 'p99' in latency_metrics:
            scores['p99'] = self._score_latency(latency_metrics['p99'], self.target_latency * 2.0)
        
        overall_score = statistics.mean(scores.values()) if scores else 0.5
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=overall_score,
            details={
                "latency_metrics": latency_metrics,
                "individual_scores": scores
            },
            passed=overall_score >= 0.6
        )
    
    def _score_latency(self, actual: float, target: float) -> float:
        if actual <= target:
            return 1.0
        elif actual <= target * 1.5:
            return 0.8
        elif actual <= target * 2.0:
            return 0.6
        elif actual <= target * 3.0:
            return 0.4
        else:
            return 0.2


class ThroughputEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "throughput",
        weight: float = 0.5,
        target_rps: float = 10.0
    ):
        super().__init__(name, weight)
        self.target_rps = target_rps
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        throughput_metrics: Optional[Dict[str, float]] = None,
        **kwargs
    ) -> EvaluationResult:
        if not throughput_metrics:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.5,
                details={"message": "No throughput metrics provided"},
                passed=True
            )
        
        scores = {}
        
        if 'requests_per_second' in throughput_metrics:
            scores['rps'] = self._score_throughput(
                throughput_metrics['requests_per_second'],
                self.target_rps
            )
        
        if 'tokens_per_second' in throughput_metrics:
            scores['tps'] = self._score_throughput(
                throughput_metrics['tokens_per_second'],
                self.target_rps * 100
            )
        
        if 'concurrent_users' in throughput_metrics:
            scores['concurrency'] = min(1.0, throughput_metrics['concurrent_users'] / 10)
        
        overall_score = statistics.mean(scores.values()) if scores else 0.5
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=overall_score,
            details={
                "throughput_metrics": throughput_metrics,
                "individual_scores": scores
            },
            passed=overall_score >= 0.5
        )
    
    def _score_throughput(self, actual: float, target: float) -> float:
        ratio = actual / target
        if ratio >= 1.0:
            return 1.0
        elif ratio >= 0.8:
            return 0.9
        elif ratio >= 0.6:
            return 0.7
        elif ratio >= 0.4:
            return 0.5
        else:
            return 0.3
