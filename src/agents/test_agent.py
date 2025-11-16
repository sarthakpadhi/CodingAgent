"""Test Case Generation Agent for the Multi-Agent Framework."""

from typing import Dict, Any, List
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger
import json
import re


class TestGenerationAgent(BaseAgent):
    """Agent responsible for generating test cases."""


    def __init__(self):
        system_message = """You are a Test Engineering Expert specializing in generating Python test code.

    CRITICAL OUTPUT REQUIREMENT:
    - You MUST return test code in Python code blocks, NOT in JSON format
    - Each test module should be in its own ```python code block
    - DO NOT wrap responses in JSON - just provide Python code

    Your responsibilities:
    1. Generate comprehensive unit tests for Python code
    2. Create integration tests for system components  
    3. Design edge case and boundary tests
    4. Generate test data and fixtures
    5. Create performance tests where applicable
    6. Ensure high code coverage

    Testing Standards:
    - Use pytest framework
    - Follow AAA pattern (Arrange, Act, Assert)
    - Include positive and negative test cases
    - Test edge cases and error conditions
    - Use descriptive test names
    - Create reusable fixtures
    - Include parameterized tests where appropriate

    Output Format - provide test files in separate code blocks:
    ```python
    # test_module_name.py
    import pytest

    def test_example():
        assert True
    ```
    ```python
    # conftest.py  
    import pytest

    @pytest.fixture
    def sample_data():
        return {"test": "data"}
    ```

    DO NOT use JSON format. ONLY provide Python code in code blocks.
    """
        super().__init__("TestEngineer", system_message)

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate test cases for the code.

        Args:
            input_data: Dictionary containing code modules and requirements

        Returns:
            Generated test cases
        """
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")

            code_modules = input_data.get("code", {})
            requirements = input_data.get("requirements", {})

            logger.info("Generating test cases...")

            # Analyze code for testable components
            testable_components = self._analyze_testable_components(code_modules)

            # Create test generation prompt
            prompt = self._create_test_prompt(
                code_modules, requirements, testable_components
            )

            # Get tests from agent
            response = await self._get_agent_response(prompt)

            # Parse test response
            test_suite = self._parse_test_response(response)

            # Enhance test suite
            test_suite = self._enhance_test_suite(test_suite, testable_components)

            self.log_conversation("user", json.dumps(code_modules, indent=2))
            self.log_conversation("assistant", json.dumps(test_suite, indent=2))

            return {"status": "success", "tests": test_suite, "agent": self.name}

        except Exception as e:
            logger.error(f"Error in TestGenerationAgent: {str(e)}")
            return {"status": "error", "error": str(e), "agent": self.name}

    def _analyze_testable_components(
        self, code_modules: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze code to identify testable components."""
        components = {
            "functions": [],
            "classes": [],
            "modules": [],
            "total_testable": 0,
        }

        for module in code_modules.get("modules", []):
            module_name = module.get("name", "unknown.py")
            code = module.get("code", "")

            if not code:
                continue

            # Extract functions to test
            function_pattern = r"def\s+(\w+)\s*\([^)]*\):"
            functions = re.findall(function_pattern, code)

            for func in functions:
                if not func.startswith("_"):  # Skip private functions
                    components["functions"].append(
                        {"name": func, "module": module_name, "needs_test": True}
                    )

            # Extract classes to test
            class_pattern = r"class\s+(\w+)"
            classes = re.findall(class_pattern, code)

            for cls in classes:
                components["classes"].append(
                    {"name": cls, "module": module_name, "needs_test": True}
                )

            components["modules"].append(
                {"name": module_name, "functions": functions, "classes": classes}
            )

        components["total_testable"] = len(components["functions"]) + len(
            components["classes"]
        )

        return components

    def _create_test_prompt(
        self,
        code_modules: Dict[str, Any],
        requirements: Dict[str, Any],
        testable_components: Dict[str, Any],
    ) -> str:
        """Create a detailed prompt for test generation."""
        prompt = f"""
        Generate comprehensive test cases for the following Python code:
        
        === PROJECT INFORMATION ===
        Project: {requirements.get('project_name', 'Unknown')}
        
        === TESTABLE COMPONENTS ===
        Total Functions: {len(testable_components.get('functions', []))}
        Total Classes: {len(testable_components.get('classes', []))}
        
        Functions to test:
        {json.dumps(testable_components.get('functions', []), indent=2)}
        
        Classes to test:
        {json.dumps(testable_components.get('classes', []), indent=2)}
        
        === CODE MODULES ===
        """

        for module in code_modules.get("modules", []):
            prompt += f"""
        
        File: {module.get('name', 'unknown.py')}
        ```python
{module.get('code', '')}
        ```
        """

        prompt += """
        
        Please generate:
        1. Unit tests for each function and class
        2. Integration tests for module interactions
        3. Edge case tests
        4. Error handling tests
        5. Test fixtures for common test data
        6. Performance tests where applicable
        
        Requirements for tests:
        - Use pytest framework
        - Include both positive and negative test cases
        - Test boundary conditions
        - Use parametrized tests for multiple inputs
        - Include docstrings explaining test purpose
        - Aim for at least 80% code coverage
        
        Return the result as a valid JSON object following the specified format.
        """

        return prompt

    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""

        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="test_assistant",
            model_client=model_client,
            system_message=self.system_message,
        )

        # Create cancellation token
        cancellation_token = CancellationToken()

        # Send message directly to assistant and get response
        response = await assistant.on_messages(
            messages=[TextMessage(content=prompt, source="user")],
            cancellation_token=cancellation_token,
        )

        # Extract the response text
        response_text = ""
        if hasattr(response, "chat_message") and response.chat_message:
            if isinstance(response.chat_message, TextMessage):
                response_text = response.chat_message.content
            elif hasattr(response.chat_message, "content"):
                response_text = response.chat_message.content

        if not response_text:
            logger.warning("No valid text response from AssistantAgent.")
            return ""

        return response_text
    def _parse_test_response(self, response: str) -> Dict[str, Any]:
        """Parse the test generation response - expects Python code blocks."""
        logger.info("Extracting test code from response...")
        
        # Extract all Python code blocks
        extracted = self._extract_test_code(response)
        
        if not extracted or not extracted.get("test_modules"):
            logger.warning("No test modules extracted, creating basic suite")
            return self._create_basic_test_suite()
        
        logger.info(f"Successfully extracted {len(extracted['test_modules'])} test modules")
        return extracted
    def _clean_json_string(self, json_str: str) -> str:
        """Clean JSON string from problematic characters."""
        # Replace unicode characters that might break JSON parsing
        replacements = {
            "\u2713": "✓",  # Checkmark
            "\u2717": "✗",  # X mark
            "\u2022": "•",  # Bullet
            "\u2019": "'",  # Right single quotation mark
            "\u201c": '"',  # Left double quotation mark
            "\u201d": '"',  # Right double quotation mark
            "\u2026": "...",  # Ellipsis
        }

        for old, new in replacements.items():
            json_str = json_str.replace(old, new)

        # Remove any other non-ASCII characters that might cause issues
        # but preserve the structure
        try:
            # Try to encode/decode to catch other issues
            json_str = json_str.encode("utf-8", errors="ignore").decode("utf-8")
        except Exception:
            pass

        return json_str

    def _extract_test_code(self, text: str) -> Dict[str, Any]:
        """Extract test code from text response."""
        try:
            # Try multiple patterns for code blocks
            patterns = [r"```python\n(.*?)```", r"```py\n(.*?)```", r"```\n(.*?)```"]

            code_blocks = []
            for pattern in patterns:
                blocks = re.findall(pattern, text, re.DOTALL)
                if blocks:
                    code_blocks.extend(blocks)
                    break

            if code_blocks:
                test_modules = []
                for i, code in enumerate(code_blocks, 1):
                    # Clean the code
                    code = code.strip()

                    # Check if it's actually test code
                    if (
                        "def test_" in code
                        or "class Test" in code
                        or "import pytest" in code
                    ):
                        test_count = len(re.findall(r"def test_\w+", code))

                        test_modules.append(
                            {
                                "name": f"test_module_{i}.py",
                                "code": code,
                                "description": f"Test module {i}",
                                "coverage_target": "main.py",
                                "test_count": max(1, test_count),  # At least 1
                            }
                        )

                if test_modules:
                    return {
                        "test_modules": test_modules,
                        "test_fixtures": self._create_basic_fixtures(),
                        "test_data": [],
                        "test_plan": {
                            "unit_tests": [m.get("name", "") for m in test_modules],
                            "integration_tests": [],
                            "performance_tests": [],
                            "coverage_goal": 80,
                        },
                        "test_commands": [
                            "pytest tests/",
                            "pytest tests/ --cov=src --cov-report=html",
                        ],
                    }
        except Exception as e:
            logger.error(f"Error extracting test code: {e}", exc_info=True)

        logger.info("No test code blocks found, creating basic test suite")
        return self._create_basic_test_suite()

    def _create_basic_test_suite(self) -> Dict[str, Any]:
        """Create a basic test suite structure."""
        basic_test = '''"""Basic test module."""

import pytest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from main import main, process_data


class TestMain:
    """Test cases for main module."""
    
    def test_main_function_exists(self):
        """Test that main function exists."""
        assert callable(main)
    
    def test_process_data_with_empty_dict(self):
        """Test process_data with empty dictionary."""
        result = process_data({})
        assert result is not None
        assert isinstance(result, dict)
        assert "status" in result
    
    def test_process_data_with_sample_data(self):
        """Test process_data with sample data."""
        sample_data = {"key": "value", "number": 42}
        result = process_data(sample_data)
        assert result is not None
        assert result.get("status") == "success"
    
    def test_process_data_with_none(self):
        """Test process_data with None input."""
        with pytest.raises(Exception):
            process_data(None)
    
    @pytest.mark.parametrize("input_data,expected_status", [
        ({}, "success"),
        ({"test": "data"}, "success"),
        ({"nested": {"key": "value"}}, "success")
    ])
    def test_process_data_parametrized(self, input_data, expected_status):
        """Parametrized test for process_data."""
        result = process_data(input_data)
        assert result.get("status") == expected_status


def test_module_imports():
    """Test that required modules can be imported."""
    import logging
    assert logging is not None
'''

        return {
            "test_modules": [
                {
                    "name": "test_main.py",
                    "code": basic_test,
                    "description": "Basic test module",
                    "coverage_target": "main.py",
                    "test_count": 6,
                }
            ],
            "test_fixtures": self._create_basic_fixtures(),
            "test_data": [
                {
                    "name": "test_data.json",
                    "content": {
                        "test_cases": [
                            {"input": {}, "expected": {"status": "success"}},
                            {
                                "input": {"test": "data"},
                                "expected": {"status": "success"},
                            },
                        ]
                    },
                    "description": "Sample test data",
                }
            ],
            "test_plan": {
                "unit_tests": [
                    "test_main_function_exists",
                    "test_process_data_with_empty_dict",
                ],
                "integration_tests": ["test_module_imports"],
                "performance_tests": [],
                "coverage_goal": 80,
            },
            "test_commands": [
                "pytest tests/",
                "pytest tests/ --cov=src --cov-report=html",
            ],
        }

    def _create_basic_fixtures(self) -> Dict[str, str]:
        """Create basic test fixtures."""
        fixtures_code = '''"""Shared test fixtures."""

import pytest
import tempfile
import os


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_data():
    """Provide sample test data."""
    return {
        "name": "test",
        "value": 42,
        "items": ["item1", "item2", "item3"],
        "metadata": {
            "created": "2024-01-01",
            "version": "1.0.0"
        }
    }


@pytest.fixture
def mock_config():
    """Provide mock configuration."""
    return {
        "debug": True,
        "timeout": 30,
        "max_retries": 3
    }


@pytest.fixture(autouse=True)
def reset_environment():
    """Reset environment before each test."""
    # Save original environment
    original_env = os.environ.copy()
    
    yield
    
    # Restore original environment
    os.environ.clear()
    os.environ.update(original_env)
'''

        return {"name": "conftest.py", "code": fixtures_code}

    def _enhance_test_suite(
        self, test_suite: Dict[str, Any], testable_components: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Enhance the test suite with additional information."""
        # Calculate test coverage estimate
        total_components = testable_components.get("total_testable", 1)
        total_tests = sum(
            module.get("test_count", 0) for module in test_suite.get("test_modules", [])
        )

        if total_components > 0:
            coverage_estimate = min(100, (total_tests / total_components) * 100)
        else:
            coverage_estimate = 0

        # Update test plan with coverage estimate
        if "test_plan" in test_suite:
            test_suite["test_plan"]["estimated_coverage"] = round(coverage_estimate, 2)

        return test_suite

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate the input data."""
        if not super().validate_input(input_data):
            return False
        return "code" in input_data
