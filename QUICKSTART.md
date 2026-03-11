# 快速开始指南

本指南将帮助您快速开始使用 AI Agents 评估框架。

## 安装步骤

### 1. 克隆项目并安装依赖

```bash
# 进入项目目录
cd demystifying_evals_for_agents

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，填入您的 API 密钥
# OPENAI_API_KEY=your_openai_api_key_here
# ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

### 3. 初始化数据库

```bash
python scripts/init_db.py
```

## 基本使用

### 方式一：使用命令行工具

```bash
# 运行测试（使用默认测试用例）
python scripts/run_tests.py --agents gpt_4_turbo claude_3_opus

# 指定测试用例目录
python scripts/run_tests.py \
  --agents gpt_4_turbo \
  --test-suite test_cases/reasoning/

# 生成 JSON 格式报告
python scripts/run_tests.py \
  --agents gpt_4_turbo \
  --format json
```

### 方式二：使用 Python API

```python
import asyncio
from src.core.agent_manager import AgentManager
from src.core.test_engine import TestEngine
from src.core.evaluator import Evaluator
from src.core.report_generator import ReportGenerator

async def main():
    # 1. 初始化 Agent 管理器
    agent_manager = AgentManager()
    agent_manager.load_from_yaml("config/agents.yaml")
    
    # 初始化所有 agents
    await agent_manager.initialize_all_agents()
    
    # 2. 加载测试用例
    test_engine = TestEngine(agent_manager)
    test_engine.load_test_suite("test_cases/reasoning/")
    
    # 3. 创建测试运行
    from src.models.schemas import TestRunCreate
    test_run_config = TestRunCreate(
        name="My Test Run",
        agent_ids=["gpt_4_turbo", "claude_3_opus"],
        test_case_ids=list(test_engine.get_all_test_cases().keys())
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
    
    print(f"Report generated: {report_path}")

asyncio.run(main())
```

### 方式三：使用 REST API

```bash
# 启动 API 服务
uvicorn src.api.main:app --reload

# 访问 API 文档
open http://localhost:8000/docs
```

#### API 使用示例

```python
import requests

BASE_URL = "http://localhost:8000/api"

# 1. 获取所有 agents
response = requests.get(f"{BASE_URL}/agents/")
agents = response.json()

# 2. 创建测试用例
test_case = {
    "name": "My Test Case",
    "category": "reasoning",
    "difficulty": "medium",
    "input_data": {
        "prompt": "What is 2 + 2?"
    },
    "expected_output": {
        "answer": "4"
    }
}
response = requests.post(f"{BASE_URL}/tests/cases", json=test_case)

# 3. 创建测试运行
test_run = {
    "name": "API Test Run",
    "agent_ids": ["gpt_4_turbo"],
    "test_case_ids": [test_case_id]
}
response = requests.post(f"{BASE_URL}/tests/runs", json=test_run)
test_run_id = response.json()["id"]

# 4. 执行测试
response = requests.post(f"{BASE_URL}/tests/runs/{test_run_id}/execute")

# 5. 生成报告
report_request = {
    "test_run_id": test_run_id,
    "title": "My Evaluation Report",
    "report_format": "html"
}
response = requests.post(f"{BASE_URL}/reports/generate", json=report_request)
report_path = response.json()["file_path"]
```

## 自定义 Agent

### 添加自定义 Agent

```python
from src.core.agent_manager import AgentManager

agent_manager = AgentManager()

# 定义自定义执行函数
async def my_custom_executor(prompt, context=None, **kwargs):
    # 实现您的自定义逻辑
    response = "Your custom response"
    return {
        "content": response,
        "tokens_used": {"input": 10, "output": 5},
        "success": True
    }

# 注册自定义 agent
agent_id = agent_manager.register_custom_agent(
    name="my-custom-agent",
    execute_func=my_custom_executor,
    parameters={"temperature": 0.7},
    rate_limit={"requests_per_minute": 30}
)
```

## 自定义评估器

### 创建自定义评估器

```python
from src.evaluators import BaseEvaluator, EvaluationResult

class MyCustomEvaluator(BaseEvaluator):
    def __init__(self):
        super().__init__(name="my_custom", weight=1.0)
    
    async def evaluate(
        self,
        test_case,
        actual_output,
        expected_output=None,
        **kwargs
    ):
        # 实现您的评估逻辑
        score = 0.9  # 计算得分
        
        return EvaluationResult(
            evaluator_name=self.name,
            score=score,
            details={"custom_metric": "value"},
            passed=score >= 0.6
        )

# 使用自定义评估器
from src.core.evaluator import Evaluator

evaluator = Evaluator(custom_evaluators=[MyCustomEvaluator()])
```

## Docker 部署

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f api

# 停止服务
docker-compose down
```

## 测试用例格式

### JSON 格式

```json
{
  "id": "tc_001",
  "name": "测试用例名称",
  "category": "reasoning",
  "difficulty": "medium",
  "tags": ["tag1", "tag2"],
  "input": {
    "prompt": "测试提示词",
    "context": "可选的上下文"
  },
  "expected_output": {
    "answer": "期望的答案",
    "reasoning_steps": ["步骤1", "步骤2"]
  },
  "evaluation_criteria": {
    "accuracy": 1.0,
    "reasoning_quality": 0.8
  }
}
```

### YAML 格式

```yaml
- id: tc_001
  name: 测试用例名称
  category: reasoning
  difficulty: medium
  tags:
    - tag1
    - tag2
  input:
    prompt: 测试提示词
    context: 可选的上下文
  expected_output:
    answer: 期望的答案
    reasoning_steps:
      - 步骤1
      - 步骤2
  evaluation_criteria:
    accuracy: 1.0
    reasoning_quality: 0.8
```

## 下一步

- 查看 [PROJECT_PLAN.md](PROJECT_PLAN.md) 了解完整的项目规划
- 浏览 `test_cases/` 目录查看更多测试用例示例
- 阅读 API 文档了解更多端点和功能
- 根据您的需求自定义评估器和测试用例

## 常见问题

### Q: 如何添加新的 Agent 提供商？

A: 继承 `BaseAgent` 类并实现必要的方法，然后在 `AgentManager` 中注册。

### Q: 如何修改评估权重？

A: 在创建评估器时设置 `weight` 参数，或在 `config/agents.yaml` 中配置。

### Q: 如何处理大量测试用例？

A: 使用并行执行模式，并调整 `MAX_CONCURRENT_TESTS` 环境变量。

### Q: 如何导出测试数据？

A: 使用报告生成功能，支持 HTML、JSON 和 Markdown 格式。
