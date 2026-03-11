from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from pathlib import Path

from src.models.base import TestCase, TestRun, TestStatus
from src.models.schemas import TestCaseCreate, TestCaseResponse, TestRunCreate, TestRunResponse
from src.api.main import get_db
from src.core.agent_manager import AgentManager
from src.core.test_engine import TestEngine
from config.settings import settings

router = APIRouter()

agent_manager = AgentManager()
test_engine = TestEngine(agent_manager)


@router.get("/cases", response_model=List[TestCaseResponse])
async def list_test_cases(db: Session = Depends(get_db)):
    test_cases = db.query(TestCase).all()
    return test_cases


@router.post("/cases", response_model=TestCaseResponse)
async def create_test_case(test_case: TestCaseCreate, db: Session = Depends(get_db)):
    test_case_id = test_engine.add_test_case(test_case)
    
    db_test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not db_test_case:
        raise HTTPException(status_code=500, detail="Failed to create test case")
    
    return db_test_case


@router.get("/cases/{test_case_id}", response_model=TestCaseResponse)
async def get_test_case(test_case_id: str, db: Session = Depends(get_db)):
    test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not test_case:
        raise HTTPException(status_code=404, detail="Test case not found")
    return test_case


@router.delete("/cases/{test_case_id}")
async def delete_test_case(test_case_id: str, db: Session = Depends(get_db)):
    db_test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not db_test_case:
        raise HTTPException(status_code=404, detail="Test case not found")
    
    db.delete(db_test_case)
    db.commit()
    
    return {"message": "Test case deleted successfully"}


@router.post("/load-suite")
async def load_test_suite(suite_path: str):
    count = test_engine.load_test_suite(suite_path)
    return {
        "message": f"Loaded {count} test cases",
        "suite_path": suite_path
    }


@router.post("/runs", response_model=TestRunResponse)
async def create_test_run(
    test_run: TestRunCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    for agent_id in test_run.agent_ids:
        if not agent_manager.get_agent(agent_id):
            raise HTTPException(
                status_code=400,
                detail=f"Agent not found: {agent_id}"
            )
    
    for test_case_id in test_run.test_case_ids:
        if not test_engine.get_test_case(test_case_id):
            raise HTTPException(
                status_code=400,
                detail=f"Test case not found: {test_case_id}"
            )
    
    test_run_id = test_engine.create_test_run(test_run)
    
    db_test_run = db.query(TestRun).filter(TestRun.id == test_run_id).first()
    
    return db_test_run


@router.post("/runs/{test_run_id}/execute")
async def execute_test_run(
    test_run_id: str,
    parallel: bool = True,
    background_tasks: BackgroundTasks = None
):
    test_run = test_engine.get_test_run(test_run_id)
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    
    if test_run.status != TestStatus.PENDING:
        raise HTTPException(
            status_code=400,
            detail=f"Test run already {test_run.status.value}"
        )
    
    results = await test_engine.run_tests(test_run_id, parallel=parallel)
    
    return {
        "test_run_id": test_run_id,
        "status": "completed",
        "total_tests": len(results),
        "successful": sum(1 for r in results if r.status == TestStatus.COMPLETED)
    }


@router.get("/runs", response_model=List[TestRunResponse])
async def list_test_runs(db: Session = Depends(get_db)):
    test_runs = db.query(TestRun).all()
    return test_runs


@router.get("/runs/{test_run_id}", response_model=TestRunResponse)
async def get_test_run(test_run_id: str, db: Session = Depends(get_db)):
    test_run = db.query(TestRun).filter(TestRun.id == test_run_id).first()
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    return test_run
