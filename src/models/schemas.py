from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class AgentStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class TestStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class AgentConfig(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    name: str
    type: str
    provider: str
    model: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    rate_limit: Dict[str, int] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    status: AgentStatus = AgentStatus.ACTIVE


class AgentCreate(BaseModel):
    name: str
    type: str
    provider: str
    model: str
    parameters: Optional[Dict[str, Any]] = None
    rate_limit: Optional[Dict[str, int]] = None
    metadata: Optional[Dict[str, Any]] = None


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    name: str
    type: str
    provider: str
    model: str
    parameters: Dict[str, Any]
    rate_limit: Dict[str, int]
    metadata: Dict[str, Any]
    status: AgentStatus
    enabled: bool
    created_at: datetime
    updated_at: datetime


class TestCaseInput(BaseModel):
    prompt: str
    context: Optional[str] = None
    tools: Optional[List[str]] = None
    images: Optional[List[str]] = None


class ExpectedOutput(BaseModel):
    answer: Optional[str] = None
    reasoning_steps: Optional[List[str]] = None
    code: Optional[str] = None
    criteria: Optional[Dict[str, Any]] = None


class EvaluationCriteria(BaseModel):
    accuracy: float = 1.0
    reasoning_quality: float = 0.0
    response_time_limit: Optional[float] = None
    custom_metrics: Optional[Dict[str, float]] = None


class TestCaseCreate(BaseModel):
    name: str
    description: Optional[str] = None
    category: str
    difficulty: Optional[str] = "medium"
    tags: Optional[List[str]] = None
    input_data: TestCaseInput
    expected_output: Optional[ExpectedOutput] = None
    evaluation_criteria: Optional[EvaluationCriteria] = None


class TestCaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    name: str
    description: Optional[str]
    category: str
    difficulty: Optional[str]
    tags: List[str]
    input_data: Dict[str, Any]
    expected_output: Optional[Dict[str, Any]]
    evaluation_criteria: Dict[str, Any]
    version: str
    active: bool
    created_at: datetime
    updated_at: datetime


class TestRunCreate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    agent_ids: List[str]
    test_case_ids: List[str]
    config: Optional[Dict[str, Any]] = None


class TestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    name: Optional[str]
    description: Optional[str]
    agent_ids: List[str]
    test_case_ids: List[str]
    status: TestStatus
    config: Dict[str, Any]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


class TestResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    test_run_id: str
    agent_id: str
    test_case_id: str
    input_data: Dict[str, Any]
    output_data: Optional[Dict[str, Any]]
    raw_response: Optional[str]
    tokens_used: Dict[str, int]
    response_time: Optional[float]
    status: TestStatus
    error_message: Optional[str]
    metrics: Dict[str, Any]
    scores: Dict[str, float]
    created_at: datetime


class MetricsSummary(BaseModel):
    total_tests: int
    passed: int
    failed: int
    accuracy: float
    avg_response_time: float
    total_tokens: int
    error_rate: float


class EvaluationSummary(BaseModel):
    agent_id: str
    agent_name: str
    overall_score: float
    metrics_summary: MetricsSummary
    dimension_scores: Dict[str, float]
    timestamp: datetime


class ReportGenerateRequest(BaseModel):
    test_run_id: str
    title: Optional[str] = None
    description: Optional[str] = None
    report_format: str = "html"
    include_raw_data: bool = False
