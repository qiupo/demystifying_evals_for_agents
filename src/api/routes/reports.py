from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from src.models.base import TestRun, TestResult, EvaluationReport
from src.models.schemas import ReportGenerateRequest
from src.api.main import get_db
from src.core.evaluator import Evaluator
from src.core.report_generator import ReportGenerator

router = APIRouter()

evaluator = Evaluator()
report_generator = ReportGenerator()


@router.post("/generate")
async def generate_report(
    request: ReportGenerateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    test_run = db.query(TestRun).filter(TestRun.id == request.test_run_id).first()
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    
    test_results = db.query(TestResult).filter(
        TestResult.test_run_id == request.test_run_id
    ).all()
    
    if not test_results:
        raise HTTPException(status_code=404, detail="No results found for this test run")
    
    test_cases = {tc.id: tc for tc in test_run.test_cases}
    
    evaluation_results = await evaluator.evaluate_batch(
        test_cases=test_cases,
        test_results=test_results
    )
    
    summaries = evaluator.generate_summary(test_run, test_results, evaluation_results)
    
    file_path = report_generator.generate_report(
        test_run=test_run,
        summaries=summaries,
        test_results=test_results,
        format=request.report_format,
        title=request.title,
        description=request.description
    )
    
    report = EvaluationReport(
        test_run_id=request.test_run_id,
        title=request.title or f"Evaluation Report - {test_run.id}",
        description=request.description,
        report_format=request.report_format,
        file_path=file_path
    )
    
    db.add(report)
    db.commit()
    db.refresh(report)
    
    return {
        "report_id": report.id,
        "file_path": file_path,
        "format": request.report_format
    }


@router.get("/", response_model=List[dict])
async def list_reports(db: Session = Depends(get_db)):
    reports = db.query(EvaluationReport).all()
    return [
        {
            "id": r.id,
            "test_run_id": r.test_run_id,
            "title": r.title,
            "format": r.report_format,
            "created_at": r.created_at
        }
        for r in reports
    ]


@router.get("/{report_id}")
async def get_report(report_id: str, db: Session = Depends(get_db)):
    report = db.query(EvaluationReport).filter(EvaluationReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return {
        "id": report.id,
        "test_run_id": report.test_run_id,
        "title": report.title,
        "description": report.description,
        "format": report.report_format,
        "file_path": report.file_path,
        "created_at": report.created_at
    }


@router.get("/{report_id}/download")
async def download_report(report_id: str, db: Session = Depends(get_db)):
    report = db.query(EvaluationReport).filter(EvaluationReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    import os
    if not os.path.exists(report.file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
    
    from fastapi.responses import FileResponse
    
    return FileResponse(
        report.file_path,
        media_type="application/octet-stream",
        filename=os.path.basename(report.file_path)
    )
