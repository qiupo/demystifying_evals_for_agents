from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
import asyncio
import statistics
from datetime import datetime
import structlog

from src.evaluators import (
    BaseEvaluator, EvaluationResult,
    AccuracyEvaluator, ReasoningEvaluator, CodeEvaluator,
    PerformanceEvaluator, SafetyEvaluator
)
from src.models.base import TestResult, TestCase, TestRun
from config.settings import settings

logger = structlog.get_logger()


@dataclass
class EvaluationSummary:
    test_run_id: str
    agent_id: str
    overall_score: float
    total_tests: int
    passed_tests: int
    failed_tests: int
    dimension_scores: Dict[str, float]
    metrics: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)


class Evaluator:
    def __init__(self, custom_evaluators: Optional[List[BaseEvaluator]] = None):
        self.evaluators: Dict[str, BaseEvaluator] = {}
        self.logger = logger.bind(component="evaluator")
        
        self._register_default_evaluators()
        
        if custom_evaluators:
            for evaluator in custom_evaluators:
                self.register_evaluator(evaluator)
    
    def _register_default_evaluators(self):
        self.register_evaluator(AccuracyEvaluator(match_type="fuzzy"))
        self.register_evaluator(ReasoningEvaluator())
        self.register_evaluator(CodeEvaluator())
        self.register_evaluator(PerformanceEvaluator())
        self.register_evaluator(SafetyEvaluator())
    
    def register_evaluator(self, evaluator: BaseEvaluator) -> None:
        self.evaluators[evaluator.name] = evaluator
        self.logger.info("evaluator_registered", name=evaluator.name, weight=evaluator.weight)
    
    def unregister_evaluator(self, name: str) -> bool:
        if name in self.evaluators:
            del self.evaluators[name]
            self.logger.info("evaluator_unregistered", name=name)
            return True
        return False
    
    async def evaluate_single(
        self,
        test_case: TestCase,
        test_result: TestResult,
        evaluator_names: Optional[List[str]] = None
    ) -> Dict[str, EvaluationResult]:
        evaluators_to_run = (
            {name: self.evaluators[name] for name in evaluator_names if name in self.evaluators}
            if evaluator_names
            else self.evaluators
        )
        
        if not evaluators_to_run:
            return {}
        
        tasks = []
        for name, evaluator in evaluators_to_run.items():
            tasks.append(
                evaluator.evaluate(
                    test_case=test_case,
                    actual_output=test_result.raw_response or "",
                    expected_output=test_case.expected_output,
                    response_time=test_result.response_time,
                    tokens_used=test_result.tokens_used
                )
            )
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        evaluation_results = {}
        for name, result in zip(evaluators_to_run.keys(), results):
            if isinstance(result, Exception):
                self.logger.error(
                    "evaluation_failed",
                    evaluator=name,
                    error=str(result)
                )
                evaluation_results[name] = EvaluationResult(
                    evaluator_name=name,
                    score=0.0,
                    error=str(result),
                    passed=False
                )
            else:
                evaluation_results[name] = result
        
        return evaluation_results
    
    async def evaluate_batch(
        self,
        test_cases: Dict[str, TestCase],
        test_results: List[TestResult],
        evaluator_names: Optional[List[str]] = None
    ) -> Dict[str, Dict[str, EvaluationResult]]:
        all_results = {}
        
        for test_result in test_results:
            test_case = test_cases.get(test_result.test_case_id)
            if not test_case:
                self.logger.warning(
                    "test_case_not_found",
                    test_case_id=test_result.test_case_id
                )
                continue
            
            result_id = f"{test_result.agent_id}_{test_result.test_case_id}"
            all_results[result_id] = await self.evaluate_single(
                test_case=test_case,
                test_result=test_result,
                evaluator_names=evaluator_names
            )
        
        return all_results
    
    def calculate_overall_score(
        self,
        evaluation_results: Dict[str, EvaluationResult]
    ) -> float:
        if not evaluation_results:
            return 0.0
        
        weighted_sum = 0.0
        total_weight = 0.0
        
        for name, result in evaluation_results.items():
            evaluator = self.evaluators.get(name)
            if evaluator:
                weight = evaluator.weight
                weighted_sum += result.score * weight
                total_weight += weight
        
        return weighted_sum / total_weight if total_weight > 0 else 0.0
    
    def generate_summary(
        self,
        test_run: TestRun,
        test_results: List[TestResult],
        evaluation_results: Dict[str, Dict[str, EvaluationResult]]
    ) -> EvaluationSummary:
        agent_summaries = {}
        
        for agent_id in test_run.agent_ids:
            agent_results = [
                r for r in test_results if r.agent_id == agent_id
            ]
            
            if not agent_results:
                continue
            
            passed = sum(1 for r in agent_results if r.status.value == "completed")
            failed = len(agent_results) - passed
            
            agent_eval_results = {
                k: v for k, v in evaluation_results.items()
                if k.startswith(agent_id)
            }
            
            dimension_scores = {}
            for result_dict in agent_eval_results.values():
                for eval_name, eval_result in result_dict.items():
                    if eval_name not in dimension_scores:
                        dimension_scores[eval_name] = []
                    dimension_scores[eval_name].append(eval_result.score)
            
            avg_dimension_scores = {
                name: statistics.mean(scores)
                for name, scores in dimension_scores.items()
            }
            
            overall_score = self.calculate_overall_score(
                list(agent_eval_results.values())[0] if agent_eval_results else {}
            )
            
            metrics = {
                "avg_response_time": statistics.mean([
                    r.response_time for r in agent_results if r.response_time
                ]) if agent_results else 0,
                "total_tokens": sum(
                    sum(r.tokens_used.values()) for r in agent_results if r.tokens_used
                ),
                "error_rate": failed / len(agent_results) if agent_results else 0
            }
            
            agent_summaries[agent_id] = EvaluationSummary(
                test_run_id=test_run.id,
                agent_id=agent_id,
                overall_score=overall_score,
                total_tests=len(agent_results),
                passed_tests=passed,
                failed_tests=failed,
                dimension_scores=avg_dimension_scores,
                metrics=metrics
            )
        
        return agent_summaries
    
    def get_evaluator_stats(self) -> Dict[str, Dict[str, Any]]:
        return {
            name: {
                "weight": evaluator.weight,
                "type": type(evaluator).__name__
            }
            for name, evaluator in self.evaluators.items()
        }
