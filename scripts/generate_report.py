#!/usr/bin/env python3
"""
报告生成脚本
"""
import sys
import os
import asyncio
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config.settings import settings
from src.models.base import Base, TestRun, TestResult
from src.core.evaluator import Evaluator
from src.core.report_generator import ReportGenerator


async def generate_report(test_run_id: str, output_format: str = "html"):
    """为指定的测试运行生成报告"""
    
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
    )
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    try:
        test_run = db.query(TestRun).filter(TestRun.id == test_run_id).first()
        if not test_run:
            print(f"Error: Test run not found: {test_run_id}")
            return
        
        test_results = db.query(TestResult).filter(
            TestResult.test_run_id == test_run_id
        ).all()
        
        if not test_results:
            print(f"Error: No results found for test run: {test_run_id}")
            return
        
        print(f"Found {len(test_results)} test results")
        
        evaluator = Evaluator()
        
        test_cases = {}
        for result in test_results:
            if result.test_case_id not in test_cases:
                test_cases[result.test_case_id] = result.test_case
        
        print("Evaluating results...")
        evaluation_results = await evaluator.evaluate_batch(
            test_cases=test_cases,
            test_results=test_results
        )
        
        summaries = evaluator.generate_summary(test_run, test_results, evaluation_results)
        
        report_generator = ReportGenerator()
        report_path = report_generator.generate_report(
            test_run=test_run,
            summaries=summaries,
            test_results=test_results,
            format=output_format
        )
        
        print(f"\nReport generated successfully!")
        print(f"Path: {report_path}")
        
        return report_path
        
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Generate evaluation report")
    parser.add_argument(
        "test_run_id",
        help="Test run ID to generate report for"
    )
    parser.add_argument(
        "--format",
        choices=["html", "json", "markdown"],
        default="html",
        help="Report output format"
    )
    
    args = parser.parse_args()
    
    asyncio.run(generate_report(
        test_run_id=args.test_run_id,
        output_format=args.format
    ))


if __name__ == "__main__":
    main()
