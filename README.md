# Agent-Eval-Framework

A comprehensive framework for testing and evaluating AI agents with multi-dimensional metrics, standardized test cases, and automated report generation.

## Features

- 🤖 **Multi-Agent Support**: Support for GPT, Claude, and custom agents
- 📊 **Multi-Dimensional Evaluation**: Accuracy, performance, safety, and user experience metrics
- 🧪 **Standardized Testing**: Comprehensive test case management and execution
- 📈 **Advanced Analytics**: Statistical analysis and visualization
- 📑 **Automated Reports**: Detailed evaluation reports with actionable insights
- 🔌 **Extensible Architecture**: Plugin system for custom agents and evaluators

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/your-org/demystifying_evals_for_agents.git
cd demystifying_evals_for_agents

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment configuration
cp .env.example .env
# Edit .env with your API keys and configuration
```

### Basic Usage

```python
from src.core.agent_manager import AgentManager
from src.core.test_engine import TestEngine
from src.core.evaluator import Evaluator

# Initialize agent manager
agent_manager = AgentManager()
agent_manager.register_agent("gpt-4", config_path="config/agents.yaml")

# Load test cases
test_engine = TestEngine()
test_engine.load_test_suite("test_cases/reasoning")

# Run tests
results = test_engine.run_tests(agent_ids=["gpt-4"])

# Evaluate results
evaluator = Evaluator()
evaluation = evaluator.evaluate(results)

# Generate report
report = evaluator.generate_report(evaluation, output_format="html")
```

### Using the API

```bash
# Start the API server
uvicorn src.api.main:app --reload

# Access the API documentation
open http://localhost:8000/docs
```

## Project Structure

```
demystifying_evals_for_agents/
├── config/           # Configuration files
├── src/
│   ├── core/        # Core functionality
│   ├── agents/      # Agent implementations
│   ├── evaluators/  # Evaluation modules
│   ├── models/      # Data models
│   ├── api/         # REST API
│   └── web/         # Web interface
├── tests/           # Test suite
├── test_cases/      # Test case library
└── reports/         # Generated reports
```

## Documentation

- [Project Plan](PROJECT_PLAN.md) - Detailed implementation plan
- [API Documentation](docs/api.md) - API reference
- [User Guide](docs/user_guide.md) - Comprehensive usage guide

## License

MIT License - see [LICENSE](LICENSE) for details.
