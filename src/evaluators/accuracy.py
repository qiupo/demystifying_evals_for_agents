from .base import BaseEvaluator, EvaluationResult
from typing import Any, Optional, Dict
import re
import string
from difflib import SequenceMatcher
import structlog

logger = structlog.get_logger()


class AccuracyEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "accuracy",
        weight: float = 1.0,
        match_type: str = "exact"
    ):
        super().__init__(name, weight)
        self.match_type = match_type
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        if not expected_output:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.0,
                error="No expected output provided",
                passed=False
            )
        
        expected_answer = None
        if isinstance(expected_output, dict):
            expected_answer = expected_output.get('answer', expected_output.get('output', ''))
        else:
            expected_answer = str(expected_output)
        
        if not expected_answer:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.0,
                error="No expected answer found",
                passed=False
            )
        
        score = 0.0
        details = {}
        
        if self.match_type == "exact":
            score = self._exact_match(actual_output, expected_answer)
            details['match_type'] = 'exact'
        elif self.match_type == "fuzzy":
            score = self._fuzzy_match(actual_output, expected_answer)
            details['match_type'] = 'fuzzy'
        elif self.match_type == "contains":
            score = self._contains_match(actual_output, expected_answer)
            details['match_type'] = 'contains'
        elif self.match_type == "semantic":
            score = await self._semantic_match(actual_output, expected_answer)
            details['match_type'] = 'semantic'
        else:
            score = self._exact_match(actual_output, expected_answer)
        
        details['expected'] = expected_answer
        details['actual'] = actual_output[:200] if len(actual_output) > 200 else actual_output
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=score,
            details=details,
            passed=score >= 0.8
        )
    
    def _exact_match(self, actual: str, expected: str) -> float:
        actual_clean = self._normalize_text(actual)
        expected_clean = self._normalize_text(expected)
        
        return 1.0 if actual_clean == expected_clean else 0.0
    
    def _fuzzy_match(self, actual: str, expected: str) -> float:
        actual_clean = self._normalize_text(actual)
        expected_clean = self._normalize_text(expected)
        
        return SequenceMatcher(None, actual_clean, expected_clean).ratio()
    
    def _contains_match(self, actual: str, expected: str) -> float:
        actual_clean = self._normalize_text(actual)
        expected_clean = self._normalize_text(expected)
        
        if expected_clean in actual_clean:
            return 1.0
        
        if actual_clean in expected_clean:
            return 0.8
        
        return 0.0
    
    async def _semantic_match(self, actual: str, expected: str) -> float:
        try:
            from sentence_transformers import SentenceTransformer
            import numpy as np
            
            model = SentenceTransformer('all-MiniLM-L6-v2')
            
            embeddings = model.encode([actual, expected])
            
            similarity = np.dot(embeddings[0], embeddings[1]) / (
                np.linalg.norm(embeddings[0]) * np.linalg.norm(embeddings[1])
            )
            
            return float(similarity)
        except Exception as e:
            self.logger.warning("semantic_match_failed", error=str(e))
            return self._fuzzy_match(actual, expected)
    
    def _normalize_text(self, text: str) -> str:
        text = text.lower().strip()
        text = text.translate(str.maketrans('', '', string.punctuation))
        text = ' '.join(text.split())
        return text


class ReasoningEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "reasoning",
        weight: float = 0.8
    ):
        super().__init__(name, weight)
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        expected_steps = None
        if isinstance(expected_output, dict):
            expected_steps = expected_output.get('reasoning_steps', [])
        
        if not expected_steps:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.5,
                details={"message": "No expected reasoning steps provided"},
                passed=True
            )
        
        score = self._evaluate_reasoning(actual_output, expected_steps)
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=score,
            details={
                "expected_steps": len(expected_steps),
                "reasoning_coverage": score
            },
            passed=score >= 0.6
        )
    
    def _evaluate_reasoning(self, actual: str, expected_steps: List[str]) -> float:
        actual_lower = actual.lower()
        matched_steps = 0
        
        for step in expected_steps:
            step_keywords = self._extract_keywords(step)
            if any(keyword in actual_lower for keyword in step_keywords):
                matched_steps += 1
        
        return matched_steps / len(expected_steps) if expected_steps else 0.0
    
    def _extract_keywords(self, text: str) -> List[str]:
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
                      'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
                      'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
                      'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
                      'from', 'as', 'into', 'through', 'during', 'before', 'after',
                      'above', 'below', 'between', 'under', 'again', 'further', 'then',
                      'once', 'here', 'there', 'when', 'where', 'why', 'how', 'all', 'each',
                      'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not',
                      'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'just',
                      'don', 'now'}
        
        words = re.findall(r'\b\w+\b', text.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        
        return keywords[:5]


class CodeEvaluator(BaseEvaluator):
    def __init__(
        self,
        name: str = "code_quality",
        weight: float = 0.8
    ):
        super().__init__(name, weight)
    
    async def evaluate(
        self,
        test_case: Any,
        actual_output: str,
        expected_output: Optional[Any] = None,
        **kwargs
    ) -> EvaluationResult:
        code = self._extract_code(actual_output)
        
        if not code:
            return EvaluationResult(
                evaluator_name=self.name,
                score=0.0,
                details={"error": "No code found in output"},
                passed=False
            )
        
        syntax_score = self._check_syntax(code)
        quality_score = self._check_quality(code)
        
        overall_score = (syntax_score * 0.6 + quality_score * 0.4)
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=overall_score,
            details={
                "syntax_score": syntax_score,
                "quality_score": quality_score,
                "code_length": len(code)
            },
            passed=overall_score >= 0.6
        )
    
    def _extract_code(self, text: str) -> str:
        code_blocks = re.findall(r'```[\w]*\n(.*?)```', text, re.DOTALL)
        if code_blocks:
            return '\n'.join(code_blocks)
        return text
    
    def _check_syntax(self, code: str) -> float:
        try:
            compile(code, '<string>', 'exec')
            return 1.0
        except SyntaxError:
            return 0.0
    
    def _check_quality(self, code: str) -> float:
        score = 1.0
        
        if not any(keyword in code for keyword in ['def ', 'class ', 'function ']):
            score -= 0.2
        
        if 'print(' in code and 'return ' not in code:
            score -= 0.1
        
        lines = code.split('\n')
        if len(lines) > 0:
            comment_lines = sum(1 for line in lines if line.strip().startswith('#'))
            comment_ratio = comment_lines / len(lines)
            if comment_ratio < 0.05:
                score -= 0.1
        
        return max(0.0, score)
