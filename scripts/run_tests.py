#!/usr/bin/env python3
"""
测试运行脚本
"""
import sys
import os
import asyncio
import argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config.settings import settings
from src.models.base import Base
from src.core.agent_manager import AgentManager
from src.core.test_engine import TestEngine
from src.core.evaluator import Evaluator
from src.core.report_generator import ReportGenerator


async def run_tests(
    agent_ids: list,
    test_suite_path: str,
    parallel: bool = True,
    output_format: str = "html"
):
    """运行测试并生成报告"""
    
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    try:
        agent_manager = AgentManager(db_session=db)
        agent_manager.load_from_yaml("config/agents.yaml")
        
        init_results = await agent_manager.initialize_all_agents()
        print(f"\nAgent initialization results:")
        for agent_id, success in init_results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {agent_id}")
        
        test_engine = TestEngine(agent_manager, db_session=db)
        
        loaded_count = test_engine.load_test_suite(test_suite_path)
        print(f"\nLoaded {loaded_count} test cases from {test_suite_path}")
        
        test_case_ids = list(test_engine.get_all_test_cases().keys())
        
        from src.models.schemas import TestRunCreate
        test_run_config = TestRunCreate(
            name=f"Test Run - {datetime.now().strftime('%Y%m%d_%H%M%S')}",
            description="Automated test run",
            agent_ids=agent_ids,
            test_case_ids=test_case_ids
        )
        
        test_run_id = test_engine.create_test_run(test_run_config)
        print(f"\nCreated test run: {test_run_id}")
        
        print(f"\nRunning tests (parallel={parallel})...")
        results = await test_engine.run_tests(test_run_id, parallel=parallel)
        
        print(f"\nTest execution completed!")
        print(f"  Total: {len(results)}")
        print(f"  Completed: {sum(1 for r in results if r.status.value == 'completed')}")
        print(f"  Failed: {sum(1 for r in results if r.status.value == 'failed')}")
        
        evaluator = Evaluator()
        test_run = test_engine.get_test_run(test_run_id)
        test_cases = test_engine.get_all_test_cases()
        
        print("\nEvaluating results...")
        evaluation_results = await evaluator.evaluate_batch(
            test_cases=test_cases,
            test_results=results
        )
        
        summaries = evaluator.generate_summary(test_run, results, evaluation_results)
        
        print("\nAgent Scores:")
        for agent_id, summary in summaries.items():
            print(f"  {agent_id}: {summary.overall_score:.2f}")
        
        report_generator = ReportGenerator()
        report_path = report_generator.generate_report(
            test_run=test_run,
            summaries=summaries,
            test_results=results,
            format=output_format
        )
        
        print(f"\nReport generated: {report_path}")
        
        return test_run_id, report_path
        
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Run AI agent tests")
    parser.add_argument(
        "--agents",
        nargs="+",
        required=True,
        help="Agent IDs to test"
    )
    parser.add_argument(
        "--test-suite",
        default="test_cases/",
        help="Path to test suite directory or file"
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="Run tests sequentially instead of in parallel"
    )
    parser.add_argument(
        "--format",
        choices=["html", "json", "markdown"],
        default="html",
        help="Report output format"
    )
    
    args = parser.parse_args()
    
    asyncio.run(run_tests(
        agent_ids=args.agents,
        test_suite_path=args.test_suite,
        parallel=not args.sequential,
        output_format=args.format
    ))


if __name__ == "__main__":
    main()
