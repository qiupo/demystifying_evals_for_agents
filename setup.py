from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="agent-eval-framework",
    version="1.0.0",
    author="Your Team",
    author_email="team@example.com",
    description="A comprehensive framework for testing and evaluating AI agents",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/your-org/demystifying_evals_for_agents",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "agent-eval=scripts.run_tests:main",
            "agent-report=scripts.generate_report:main",
        ],
    },
)
