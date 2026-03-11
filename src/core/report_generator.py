from typing import Dict, List, Optional, Any
import json
import os
from datetime import datetime
from pathlib import Path
import structlog
from jinja2 import Environment, FileSystemLoader

from src.models.base import TestRun, TestResult, EvaluationReport
from src.core.evaluator import EvaluationSummary
from config.settings import settings

logger = structlog.get_logger()


class ReportGenerator:
    def __init__(
        self,
        output_dir: Optional[str] = None,
        template_dir: Optional[str] = None
    ):
        self.output_dir = Path(output_dir or settings.report_output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.template_dir = Path(template_dir or settings.report_template_dir)
        self.template_dir.mkdir(parents=True, exist_ok=True)
        
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=True
        )
        
        self.logger = logger.bind(component="report_generator")
    
    def generate_report(
        self,
        test_run: TestRun,
        summaries: Dict[str, EvaluationSummary],
        test_results: List[TestResult],
        format: str = "html",
        title: Optional[str] = None,
        description: Optional[str] = None
    ) -> str:
        report_data = self._prepare_report_data(test_run, summaries, test_results)
        
        report_data['title'] = title or f"Evaluation Report - {test_run.name or test_run.id}"
        report_data['description'] = description or ""
        
        if format == "html":
            content = self._generate_html_report(report_data)
            file_extension = "html"
        elif format == "json":
            content = self._generate_json_report(report_data)
            file_extension = "json"
        elif format == "markdown":
            content = self._generate_markdown_report(report_data)
            file_extension = "md"
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{test_run.id}_{timestamp}.{file_extension}"
        file_path = self.output_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        self.logger.info("report_generated", path=str(file_path), format=format)
        
        return str(file_path)
    
    def _prepare_report_data(
        self,
        test_run: TestRun,
        summaries: Dict[str, EvaluationSummary],
        test_results: List[TestResult]
    ) -> Dict[str, Any]:
        overall_stats = {
            "total_tests": len(test_results),
            "total_agents": len(summaries),
            "start_time": test_run.started_at.isoformat() if test_run.started_at else None,
            "end_time": test_run.completed_at.isoformat() if test_run.completed_at else None,
            "duration": None
        }
        
        if test_run.started_at and test_run.completed_at:
            duration = (test_run.completed_at - test_run.started_at).total_seconds()
            overall_stats['duration'] = f"{duration:.2f} seconds"
        
        agent_rankings = sorted(
            summaries.items(),
            key=lambda x: x[1].overall_score,
            reverse=True
        )
        
        dimension_comparison = self._compare_dimensions(summaries)
        
        failed_tests = [
            {
                "agent_id": r.agent_id,
                "test_case_id": r.test_case_id,
                "error": r.error_message
            }
            for r in test_results if r.status.value == "failed"
        ]
        
        return {
            "test_run_id": test_run.id,
            "test_run_name": test_run.name,
            "overall_stats": overall_stats,
            "agent_summaries": {
                agent_id: {
                    "overall_score": summary.overall_score,
                    "total_tests": summary.total_tests,
                    "passed_tests": summary.passed_tests,
                    "failed_tests": summary.failed_tests,
                    "pass_rate": summary.passed_tests / summary.total_tests if summary.total_tests > 0 else 0,
                    "dimension_scores": summary.dimension_scores,
                    "metrics": summary.metrics
                }
                for agent_id, summary in summaries.items()
            },
            "agent_rankings": [
                {
                    "rank": i + 1,
                    "agent_id": agent_id,
                    "score": summary.overall_score
                }
                for i, (agent_id, summary) in enumerate(agent_rankings)
            ],
            "dimension_comparison": dimension_comparison,
            "failed_tests": failed_tests,
            "generated_at": datetime.utcnow().isoformat()
        }
    
    def _compare_dimensions(
        self,
        summaries: Dict[str, EvaluationSummary]
    ) -> Dict[str, List[Dict[str, Any]]]:
        all_dimensions = set()
        for summary in summaries.values():
            all_dimensions.update(summary.dimension_scores.keys())
        
        comparison = {}
        for dimension in all_dimensions:
            comparison[dimension] = [
                {
                    "agent_id": agent_id,
                    "score": summary.dimension_scores.get(dimension, 0)
                }
                for agent_id, summary in summaries.items()
            ]
            comparison[dimension].sort(key=lambda x: x['score'], reverse=True)
        
        return comparison
    
    def _generate_html_report(self, data: Dict[str, Any]) -> str:
        template = self.jinja_env.get_template('report.html')
        return template.render(**data)
    
    def _generate_json_report(self, data: Dict[str, Any]) -> str:
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    def _generate_markdown_report(self, data: Dict[str, Any]) -> str:
        md_lines = [
            f"# {data['title']}",
            "",
            f"**Generated at:** {data['generated_at']}",
            "",
            "## Overview",
            "",
            f"- **Test Run ID:** {data['test_run_id']}",
            f"- **Total Tests:** {data['overall_stats']['total_tests']}",
            f"- **Total Agents:** {data['overall_stats']['total_agents']}",
            f"- **Duration:** {data['overall_stats']['duration'] or 'N/A'}",
            "",
            "## Agent Rankings",
            ""
        ]
        
        for ranking in data['agent_rankings']:
            md_lines.append(
                f"{ranking['rank']}. **{ranking['agent_id']}** - Score: {ranking['score']:.2f}"
            )
        
        md_lines.extend([
            "",
            "## Detailed Results",
            ""
        ])
        
        for agent_id, summary in data['agent_summaries'].items():
            md_lines.extend([
                f"### {agent_id}",
                "",
                f"- **Overall Score:** {summary['overall_score']:.2f}",
                f"- **Pass Rate:** {summary['pass_rate']:.1%}",
                f"- **Passed/Failed:** {summary['passed_tests']}/{summary['failed_tests']}",
                "",
                "**Dimension Scores:**",
                ""
            ])
            
            for dim, score in summary['dimension_scores'].items():
                md_lines.append(f"- {dim}: {score:.2f}")
            
            md_lines.append("")
        
        if data['failed_tests']:
            md_lines.extend([
                "## Failed Tests",
                ""
            ])
            
            for test in data['failed_tests'][:10]:
                md_lines.append(
                    f"- **{test['agent_id']}** / {test['test_case_id']}: {test['error']}"
                )
        
        return "\n".join(md_lines)
