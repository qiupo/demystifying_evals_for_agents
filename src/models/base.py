from sqlalchemy import Column, String, DateTime, Float, Integer, JSON, Text, Boolean, ForeignKey, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
import uuid

Base = declarative_base()


class AgentStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class TestStatus(enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class Agent(Base):
    __tablename__ = "agents"
    
    id = Column(String(50), primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    type = Column(String(50), nullable=False)
    provider = Column(String(50), nullable=False)
    model = Column(String(100), nullable=False)
    parameters = Column(JSON, default={})
    rate_limit = Column(JSON, default={})
    metadata = Column(JSON, default={})
    status = Column(SQLEnum(AgentStatus), default=AgentStatus.ACTIVE)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    test_results = relationship("TestResult", back_populates="agent")


class TestCase(Base):
    __tablename__ = "test_cases"
    
    id = Column(String(50), primary_key=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    category = Column(String(50), nullable=False)
    difficulty = Column(String(20))
    tags = Column(JSON, default=[])
    input_data = Column(JSON, nullable=False)
    expected_output = Column(JSON)
    evaluation_criteria = Column(JSON, default={})
    version = Column(String(20), default="1.0")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    test_results = relationship("TestResult", back_populates="test_case")


class TestRun(Base):
    __tablename__ = "test_runs"
    
    id = Column(String(50), primary_key=True)
    name = Column(String(200))
    description = Column(Text)
    agent_ids = Column(JSON, default=[])
    test_case_ids = Column(JSON, default=[])
    status = Column(SQLEnum(TestStatus), default=TestStatus.PENDING)
    config = Column(JSON, default={})
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    test_results = relationship("TestResult", back_populates="test_run")


class TestResult(Base):
    __tablename__ = "test_results"
    
    id = Column(String(50), primary_key=True, default=lambda: str(uuid.uuid4()))
    test_run_id = Column(String(50), ForeignKey("test_runs.id"))
    agent_id = Column(String(50), ForeignKey("agents.id"))
    test_case_id = Column(String(50), ForeignKey("test_cases.id"))
    
    input_data = Column(JSON)
    output_data = Column(JSON)
    raw_response = Column(Text)
    
    tokens_used = Column(JSON, default={})
    response_time = Column(Float)
    status = Column(SQLEnum(TestStatus), default=TestStatus.PENDING)
    error_message = Column(Text)
    
    metrics = Column(JSON, default={})
    scores = Column(JSON, default={})
    
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    test_run = relationship("TestRun", back_populates="test_results")
    agent = relationship("Agent", back_populates="test_results")
    test_case = relationship("TestCase", back_populates="test_results")


class EvaluationReport(Base):
    __tablename__ = "evaluation_reports"
    
    id = Column(String(50), primary_key=True, default=lambda: str(uuid.uuid4()))
    test_run_id = Column(String(50), ForeignKey("test_runs.id"))
    title = Column(String(200), nullable=False)
    description = Column(Text)
    
    summary = Column(JSON, default={})
    detailed_metrics = Column(JSON, default={})
    comparisons = Column(JSON, default={})
    recommendations = Column(JSON, default=[])
    
    report_format = Column(String(20), default="html")
    file_path = Column(String(500))
    
    created_at = Column(DateTime, default=datetime.utcnow)
