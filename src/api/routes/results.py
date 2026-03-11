from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List

from src.models.base import TestResult, TestStatus
from src.models.schemas import TestResultResponse
from src.api.main import get_db

router = APIRouter()


@router.get("/", response_model=List[TestResultResponse])
async def list_results(
    test_run_id: str = None,
    agent_id: str = None,
    status: TestStatus = None,
    db: Session = Depends(get_db)
):
    query = db.query(TestResult)
    
    if test_run_id:
        query = query.filter(TestResult.test_run_id == test_run_id)
    if agent_id:
        query = query.filter(TestResult.agent_id == agent_id)
    if status:
        query = query.filter(TestResult.status == status)
    
    results = query.all()
    return results


@router.get("/{result_id}", response_model=TestResultResponse)
async def get_result(result_id: str, db: Session = Depends(get_db)):
    result = db.query(TestResult).filter(TestResult.id == result_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Result not found")
    return result


@router.get("/test-run/{test_run_id}/summary")
async def get_test_run_summary(test_run_id: str, db: Session = Depends(get_db)):
    results = db.query(TestResult).filter(TestResult.test_run_id == test_run_id).all()
    
    if not results:
        raise HTTPException(status_code=404, detail="No results found for this test run")
    
    total = len(results)
    completed = sum(1 for r in results if r.status == TestStatus.COMPLETED)
    failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    
    response_times = [r.response_time for r in results if r.response_time]
    avg_response_time = sum(response_times) / len(response_times) if response_times else 0
    
    total_tokens = sum(
        sum(r.tokens_used.values()) for r in results if r.tokens_used
    )
    
    agent_stats = {}
    for result in results:
        if result.agent_id not in agent_stats:
            agent_stats[result.agent_id] = {
                "total": 0,
                "completed": 0,
                "failed": 0
            }
        
        agent_stats[result.agent_id]["total"] += 1
        if result.status == TestStatus.COMPLETED:
            agent_stats[result.agent_id]["completed"] += 1
        elif result.status == TestStatus.FAILED:
            agent_stats[result.agent_id]["failed"] += 1
    
    return {
        "test_run_id": test_run_id,
        "total_tests": total,
        "completed": completed,
        "failed": failed,
        "success_rate": completed / total if total > 0 else 0,
        "avg_response_time": avg_response_time,
        "total_tokens": total_tokens,
        "agent_stats": agent_stats
    }
