"""
完整使用示例
演示如何使用 AI Agents 评估框架的各个功能
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.agent_manager import AgentManager
from src.core.test_engine import TestEngine
from src.core.evaluator import Evaluator
from src.core.report_generator import ReportGenerator
from src.models.schemas import TestRunCreate, TestCaseCreate, TestCaseInput, ExpectedOutput


async def example_basic_usage():
    """基本使用示例"""
    print("=" * 60)
    print("示例 1: 基本使用流程")
    print("=" * 60)
    
    agent_manager = AgentManager()
    agent_manager.load_from_yaml("config/agents.yaml")
    
    print("\n已注册的 Agents:")
    for agent_id, agent in agent_manager.get_all_agents().items():
        print(f"  - {agent_id}: {agent.name} ({agent.provider})")
    
    test_engine = TestEngine(agent_manager)
    loaded = test_engine.load_test_suite("test_cases/reasoning/")
    print(f"\n加载了 {loaded} 个测试用例")
    
    print("\n测试用例列表:")
    for tc_id, tc in test_engine.get_all_test_cases().items():
        print(f"  - {tc_id}: {tc.name}")


async def example_create_test_case():
    """创建自定义测试用例示例"""
    print("\n" + "=" * 60)
    print("示例 2: 创建自定义测试用例")
    print("=" * 60)
    
    test_case = TestCaseCreate(
        name="自定义数学测试",
        description="测试基本的数学运算能力",
        category="math",
        difficulty="easy",
        tags=["math", "basic"],
        input_data=TestCaseInput(
            prompt="计算 15 + 27 等于多少？",
            context="这是一个基础的加法运算测试"
        ),
        expected_output=ExpectedOutput(
            answer="42"
        )
    )
    
    print(f"\n创建的测试用例:")
    print(f"  名称: {test_case.name}")
    print(f"  类别: {test_case.category}")
    print(f"  难度: {test_case.difficulty}")
    print(f"  提示: {test_case.input_data.prompt}")
    print(f"  期望答案: {test_case.expected_output.answer}")


async def example_custom_agent():
    """自定义 Agent 示例"""
    print("\n" + "=" * 60)
    print("示例 3: 注册自定义 Agent")
    print("=" * 60)
    
    agent_manager = AgentManager()
    
    def simple_echo_agent(prompt, context=None, **kwargs):
        """简单的回声 Agent"""
        return {
            "content": f"Echo: {prompt}",
            "tokens_used": {"input": len(prompt.split()), "output": len(prompt.split()) + 1},
            "success": True
        }
    
    agent_id = agent_manager.register_custom_agent(
        name="echo-agent",
        execute_func=simple_echo_agent,
        parameters={},
        rate_limit={"requests_per_minute": 100}
    )
    
    print(f"\n注册的自定义 Agent: {agent_id}")
    
    agent = agent_manager.get_agent(agent_id)
    print(f"Agent 信息: {agent.get_stats()}")


async def example_custom_evaluator():
    """自定义评估器示例"""
    print("\n" + "=" * 60)
    print("示例 4: 创建自定义评估器")
    print("=" * 60)
    
    from src.evaluators import BaseEvaluator, EvaluationResult
    
    class LengthEvaluator(BaseEvaluator):
        """评估响应长度的评估器"""
        
        def __init__(self, min_length=10, max_length=1000):
            super().__init__(name="length_check", weight=0.5)
            self.min_length = min_length
            self.max_length = max_length
        
        async def evaluate(self, test_case, actual_output, expected_output=None, **kwargs):
            length = len(actual_output)
            
            if self.min_length <= length <= self.max_length:
                score = 1.0
            elif length < self.min_length:
                score = length / self.min_length
            else:
                score = max(0, 1 - (length - self.max_length) / self.max_length)
            
            return EvaluationResult(
                evaluator_name=self.name,
                score=score,
                details={
                    "length": length,
                    "min_length": self.min_length,
                    "max_length": self.max_length
                },
                passed=self.min_length <= length <= self.max_length
            )
    
    evaluator = Evaluator(custom_evaluators=[LengthEvaluator()])
    
    print("\n已注册的评估器:")
    for name, info in evaluator.get_evaluator_stats().items():
        print(f"  - {name}: 权重={info['weight']}, 类型={info['type']}")


async def example_full_workflow():
    """完整工作流示例"""
    print("\n" + "=" * 60)
    print("示例 5: 完整评估工作流（模拟）")
    print("=" * 60)
    
    print("\n注意: 此示例需要配置有效的 API 密钥才能运行")
    print("以下展示完整的工作流程代码:")
    
    code = '''
# 1. 初始化 Agent 管理器
agent_manager = AgentManager()
agent_manager.load_from_yaml("config/agents.yaml")
await agent_manager.initialize_all_agents()

# 2. 加载测试用例
test_engine = TestEngine(agent_manager)
test_engine.load_test_suite("test_cases/")

# 3. 创建测试运行
test_run_config = TestRunCreate(
    name="完整评估测试",
    agent_ids=["gpt_4_turbo"],
    test_case_ids=list(test_engine.get_all_test_cases().keys())[:5]
)
test_run_id = test_engine.create_test_run(test_run_config)

# 4. 执行测试
results = await test_engine.run_tests(test_run_id, parallel=True)

# 5. 评估结果
evaluator = Evaluator()
test_run = test_engine.get_test_run(test_run_id)
test_cases = test_engine.get_all_test_cases()

evaluation_results = await evaluator.evaluate_batch(
    test_cases=test_cases,
    test_results=results
)

summaries = evaluator.generate_summary(test_run, results, evaluation_results)

# 6. 生成报告
report_generator = ReportGenerator()
report_path = report_generator.generate_report(
    test_run=test_run,
    summaries=summaries,
    test_results=results,
    format="html"
)

print(f"报告已生成: {report_path}")
'''
    
    print(code)


async def example_api_usage():
    """API 使用示例"""
    print("\n" + "=" * 60)
    print("示例 6: REST API 使用")
    print("=" * 60)
    
    print("\n启动 API 服务:")
    print("  uvicorn src.api.main:app --reload")
    
    print("\nAPI 端点示例:")
    
    endpoints = [
        ("GET", "/api/agents/", "获取所有 agents"),
        ("POST", "/api/tests/cases", "创建测试用例"),
        ("GET", "/api/tests/cases", "获取所有测试用例"),
        ("POST", "/api/tests/runs", "创建测试运行"),
        ("POST", "/api/tests/runs/{id}/execute", "执行测试"),
        ("GET", "/api/results/", "获取测试结果"),
        ("POST", "/api/reports/generate", "生成报告"),
    ]
    
    for method, endpoint, description in endpoints:
        print(f"  {method:6} {endpoint:40} - {description}")
    
    print("\n访问 API 文档: http://localhost:8000/docs")


async def main():
    """运行所有示例"""
    print("\n" + "=" * 60)
    print("AI Agents 评估框架 - 使用示例")
    print("=" * 60)
    
    await example_basic_usage()
    await example_create_test_case()
    await example_custom_agent()
    await example_custom_evaluator()
    await example_full_workflow()
    await example_api_usage()
    
    print("\n" + "=" * 60)
    print("示例运行完成！")
    print("=" * 60)
    print("\n下一步:")
    print("  1. 配置 .env 文件中的 API 密钥")
    print("  2. 运行: python scripts/init_db.py 初始化数据库")
    print("  3. 运行: python scripts/run_tests.py --agents gpt_4_turbo")
    print("  4. 或启动 API: uvicorn src.api.main:app --reload")
    print("\n查看 QUICKSTART.md 获取更多帮助")


if __name__ == "__main__":
    asyncio.run(main())
