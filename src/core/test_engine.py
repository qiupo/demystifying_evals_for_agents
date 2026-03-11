from typing import Dict, List, Optional, Any
import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
import structlog

from src.agents import BaseAgent, AgentResponse
from src.core.agent_manager import AgentManager
from src.models.base import TestCase, TestRun, TestResult, TestStatus
from src.models.schemas import TestCaseCreate, TestRunCreate
from config.settings import settings
from sqlalchemy.orm import Session

logger = structlog.get_logger()


class TestEngine:
    def __init__(
        self,
        agent_manager: AgentManager,
        db_session: Optional[Session] = None,
        max_concurrent: int = None
    ):
        self.agent_manager = agent_manager
        self.db_session = db_session
        self.max_concurrent = max_concurrent or settings.max_concurrent_tests
        self.test_cases: Dict[str, TestCase] = {}
        self.test_runs: Dict[str, TestRun] = {}
        self.logger = logger.bind(component="test_engine")
    
    def load_test_suite(self, suite_path: str) -> int:
        path = Path(suite_path)
        if not path.exists():
            self.logger.error("test_suite_not_found", path=suite_path)
            return 0
        
        loaded_count = 0
        
        if path.is_file() and path.suffix in ['.json', '.yaml', '.yml']:
            loaded_count = self._load_test_file(path)
        elif path.is_dir():
            for file_path in path.rglob('*'):
                if file_path.suffix in ['.json', '.yaml', '.yml']:
                    loaded_count += self._load_test_file(file_path)
        
        self.logger.info("test_suite_loaded", count=loaded_count)
        return loaded_count
    
    def _load_test_file(self, file_path: Path) -> int:
        try:
            with open(file_path, 'r') as f:
                if file_path.suffix == '.json':
                    data = json.load(f)
                else:
                    import yaml
                    data = yaml.safe_load(f)
            
            if isinstance(data, list):
                for test_data in data:
                    self._add_test_case(test_data)
                return len(data)
            else:
                self._add_test_case(data)
                return 1
        except Exception as e:
            self.logger.error("failed_to_load_test_file", path=str(file_path), error=str(e))
            return 0
    
    def _add_test_case(self, test_data: Dict[str, Any]) -> str:
        test_case_id = test_data.get('id', str(uuid.uuid4()))
        
        test_case = TestCase(
            id=test_case_id,
            name=test_data.get('name', 'Unnamed Test'),
            description=test_data.get('description'),
            category=test_data.get('category', 'general'),
            difficulty=test_data.get('difficulty', 'medium'),
            tags=test_data.get('tags', []),
            input_data=test_data.get('input', {}),
            expected_output=test_data.get('expected_output'),
            evaluation_criteria=test_data.get('evaluation_criteria', {}),
            version=test_data.get('version', '1.0'),
            active=True
        )
        
        self.test_cases[test_case_id] = test_case
        
        if self.db_session:
            self.db_session.add(test_case)
            self.db_session.commit()
        
        return test_case_id
    
    def add_test_case(self, test_case: TestCaseCreate) -> str:
        test_case_id = str(uuid.uuid4())
        
        test_case_model = TestCase(
            id=test_case_id,
            name=test_case.name,
            description=test_case.description,
            category=test_case.category,
            difficulty=test_case.difficulty,
            tags=test_case.tags or [],
            input_data=test_case.input_data.model_dump(),
            expected_output=test_case.expected_output.model_dump() if test_case.expected_output else None,
            evaluation_criteria=test_case.evaluation_criteria.model_dump() if test_case.evaluation_criteria else {},
            active=True
        )
        
        self.test_cases[test_case_id] = test_case_model
        
        if self.db_session:
            self.db_session.add(test_case_model)
            self.db_session.commit()
        
        return test_case_id
    
    def get_test_case(self, test_case_id: str) -> Optional[TestCase]:
        return self.test_cases.get(test_case_id)
    
    def get_all_test_cases(self) -> Dict[str, TestCase]:
        return self.test_cases
    
    def create_test_run(self, config: TestRunCreate) -> str:
        test_run_id = str(uuid.uuid4())
        
        test_run = TestRun(
            id=test_run_id,
            name=config.name,
            description=config.description,
            agent_ids=config.agent_ids,
            test_case_ids=config.test_case_ids,
            status=TestStatus.PENDING,
            config=config.config or {}
        )
        
        self.test_runs[test_run_id] = test_run
        
        if self.db_session:
            self.db_session.add(test_run)
            self.db_session.commit()
        
        self.logger.info(
            "test_run_created",
            test_run_id=test_run_id,
            agents=config.agent_ids,
            test_cases=len(config.test_case_ids)
        )
        
        return test_run_id
    
    async def run_tests(
        self,
        test_run_id: str,
        parallel: bool = True
    ) -> List[TestResult]:
        test_run = self.test_runs.get(test_run_id)
        if not test_run:
            raise ValueError(f"Test run not found: {test_run_id}")
        
        test_run.status = TestStatus.RUNNING
        test_run.started_at = datetime.utcnow()
        
        if self.db_session:
            self.db_session.commit()
        
        results = []
        
        if parallel:
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            tasks = []
            for agent_id in test_run.agent_ids:
                for test_case_id in test_run.test_case_ids:
                    tasks.append(
                        self._execute_single_test(
                            test_run_id,
                            agent_id,
                            test_case_id,
                            semaphore
                        )
                    )
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            results = [r for r in results if isinstance(r, TestResult)]
        else:
            for agent_id in test_run.agent_ids:
                for test_case_id in test_run.test_case_ids:
                    result = await self._execute_single_test(
                        test_run_id,
                        agent_id,
                        test_case_id
                    )
                    results.append(result)
        
        test_run.status = TestStatus.COMPLETED
        test_run.completed_at = datetime.utcnow()
        
        if self.db_session:
            self.db_session.commit()
        
        self.logger.info(
            "test_run_completed",
            test_run_id=test_run_id,
            total_tests=len(results),
            successful=sum(1 for r in results if r.status == TestStatus.COMPLETED)
        )
        
        return results
    
    async def _execute_single_test(
        self,
        test_run_id: str,
        agent_id: str,
        test_case_id: str,
        semaphore: Optional[asyncio.Semaphore] = None
    ) -> TestResult:
        async def _execute():
            agent = self.agent_manager.get_agent(agent_id)
            test_case = self.get_test_case(test_case_id)
            
            if not agent or not test_case:
                return TestResult(
                    test_run_id=test_run_id,
                    agent_id=agent_id,
                    test_case_id=test_case_id,
                    status=TestStatus.FAILED,
                    error_message="Agent or test case not found"
                )
            
            result = TestResult(
                test_run_id=test_run_id,
                agent_id=agent_id,
                test_case_id=test_case_id,
                input_data=test_case.input_data,
                status=TestStatus.RUNNING
            )
            
            try:
                prompt = test_case.input_data.get('prompt', '')
                context = test_case.input_data.get('context')
                tools = test_case.input_data.get('tools')
                
                response: AgentResponse = await agent.execute_with_retry(
                    prompt=prompt,
                    context=context,
                    tools=tools
                )
                
                result.raw_response = response.content
                result.output_data = {
                    "content": response.content,
                    "metadata": response.metadata
                }
                result.tokens_used = response.tokens_used
                result.response_time = response.response_time
                
                if response.success:
                    result.status = TestStatus.COMPLETED
                else:
                    result.status = TestStatus.FAILED
                    result.error_message = response.error
                    
            except Exception as e:
                result.status = TestStatus.FAILED
                result.error_message = str(e)
                self.logger.error(
                    "test_execution_failed",
                    test_run_id=test_run_id,
                    agent_id=agent_id,
                    test_case_id=test_case_id,
                    error=str(e)
                )
            
            if self.db_session:
                self.db_session.add(result)
                self.db_session.commit()
            
            return result
        
        if semaphore:
            async with semaphore:
                return await _execute()
        else:
            return await _execute()
    
    def get_test_run(self, test_run_id: str) -> Optional[TestRun]:
        return self.test_runs.get(test_run_id)
    
    def get_test_results(self, test_run_id: str) -> List[TestResult]:
        if self.db_session:
            return self.db_session.query(TestResult).filter_by(test_run_id=test_run_id).all()
        return []
