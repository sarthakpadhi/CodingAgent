"""Documentation Agent for the Multi-Agent Framework."""

from typing import Dict, Any, List
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger
import json
import re
from datetime import datetime


class DocumentationAgent(BaseAgent):
    """Agent responsible for generating comprehensive documentation."""
    
    def __init__(self):
        system_message = """You are a Technical Documentation Expert. Your role is to:
        1. Generate comprehensive documentation for Python code
        2. Create API documentation with clear examples
        3. Write user guides and installation instructions
        4. Document design patterns and architecture decisions
        5. Create README files with proper structure
        6. Generate inline code comments and docstrings
        
        Documentation Standards:
        - Use clear and concise language
        - Include code examples and use cases
        - Follow documentation best practices
        - Create both user and developer documentation
        - Include troubleshooting sections
        - Add diagrams descriptions where helpful
        
        Output Format:
        {
            "readme": {
                "content": "# README content in Markdown",
                "sections": ["Overview", "Installation", "Usage", "API", "Contributing"]
            },
            "api_documentation": [
                {
                    "module": "module_name",
                    "description": "Module description",
                    "classes": [
                        {
                            "name": "ClassName",
                            "description": "Class description",
                            "methods": [
                                {
                                    "name": "method_name",
                                    "description": "Method description",
                                    "parameters": [{"name": "param", "type": "type", "description": "desc"}],
                                    "returns": {"type": "type", "description": "desc"},
                                    "example": "code example"
                                }
                            ]
                        }
                    ],
                    "functions": [
                        {
                            "name": "function_name",
                            "description": "Function description",
                            "parameters": [{"name": "param", "type": "type", "description": "desc"}],
                            "returns": {"type": "type", "description": "desc"},
                            "example": "code example"
                        }
                    ]
                }
            ],
            "user_guide": {
                "content": "User guide content",
                "sections": ["Getting Started", "Features", "Examples", "Troubleshooting"]
            },
            "developer_guide": {
                "content": "Developer guide content",
                "sections": ["Architecture", "Contributing", "Testing", "Deployment"]
            },
            "changelog": {
                "version": "1.0.0",
                "date": "2024-01-01",
                "changes": ["Initial release"]
            }
        }
        
        Always return ONLY valid JSON in your response.
        """
        super().__init__("DocumentationExpert", system_message)
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate documentation for the code.
        
        Args:
            input_data: Dictionary containing code modules and requirements
            
        Returns:
            Generated documentation
        """
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")
            
            code_modules = input_data.get("code", {})
            requirements = input_data.get("requirements", {})
            review = input_data.get("review", {})
            
            logger.info(f"Generating documentation for project: {requirements.get('project_name', 'Unknown')}")
            
            # Extract code structure
            code_structure = self._analyze_code_structure(code_modules)
            
            # Create documentation prompt
            prompt = self._create_documentation_prompt(code_modules, requirements, review, code_structure)
            
            # Get documentation from agent
            response = await self._get_agent_response(prompt)
            
            # Parse documentation response
            documentation = self._parse_documentation_response(response)
            
            # Enhance documentation
            documentation = self._enhance_documentation(documentation, code_structure, requirements)
            
            self.log_conversation("user", json.dumps({"code": code_modules, "requirements": requirements}, indent=2))
            self.log_conversation("assistant", json.dumps(documentation, indent=2))
            
            return {
                "status": "success",
                "documentation": documentation,
                "agent": self.name
            }
            
        except Exception as e:
            logger.error(f"Error in DocumentationAgent: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }
    
    def _analyze_code_structure(self, code_modules: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the code structure for documentation."""
        structure = {
            "modules": [],
            "total_lines": 0,
            "total_functions": 0,
            "total_classes": 0
        }
        
        for module in code_modules.get("modules", []):
            module_info = {
                "name": module.get("name", "unknown.py"),
                "functions": [],
                "classes": [],
                "imports": [],
                "lines": 0
            }
            
            code = module.get("code", "")
            if not code:
                continue
                
            lines = code.split("\n")
            module_info["lines"] = len(lines)
            structure["total_lines"] += len(lines)
            
            # Extract functions
            function_pattern = r'^def\s+(\w+)\s*\('
            for line in lines:
                func_match = re.match(function_pattern, line.strip())
                if func_match:
                    module_info["functions"].append(func_match.group(1))
                    structure["total_functions"] += 1
            
            # Extract classes
            class_pattern = r'^class\s+(\w+)'
            for line in lines:
                class_match = re.match(class_pattern, line.strip())
                if class_match:
                    module_info["classes"].append(class_match.group(1))
                    structure["total_classes"] += 1
            
            # Extract imports
            import_pattern = r'^(?:from\s+[\w.]+\s+)?import\s+'
            for line in lines:
                stripped = line.strip()
                if re.match(import_pattern, stripped):
                    module_info["imports"].append(stripped)
            
            structure["modules"].append(module_info)
        
        return structure
    
    def _create_documentation_prompt(self, code_modules: Dict[str, Any],
                                    requirements: Dict[str, Any],
                                    review: Dict[str, Any],
                                    code_structure: Dict[str, Any]) -> str:
        """Create a detailed prompt for documentation generation."""
        prompt = f"""
        Generate comprehensive documentation for the following Python project:
        
        === PROJECT INFORMATION ===
        Project Name: {requirements.get('project_name', 'Unknown Project')}
        Description: {requirements.get('description', '')}
        
        === CODE STRUCTURE ===
        Total Modules: {len(code_structure.get('modules', []))}
        Total Lines: {code_structure.get('total_lines', 0)}
        Total Functions: {code_structure.get('total_functions', 0)}
        Total Classes: {code_structure.get('total_classes', 0)}
        
        === CODE MODULES ===
        """
        
        for module in code_modules.get("modules", []):
            prompt += f"""
        
        File: {module.get('name', 'unknown.py')}
        Description: {module.get('description', '')}
        ```python
{module.get('code', '')}
        ```
        """
        
        prompt += f"""
        
        === REQUIREMENTS ===
        {json.dumps(requirements, indent=2)}
        
        === CODE REVIEW FEEDBACK ===
        Review Status: {review.get('review_status', 'N/A')}
        Score: {review.get('score', 'N/A')}
        
        Please generate:
        1. A comprehensive README.md file
        2. API documentation for all modules, classes, and functions
        3. User guide with examples
        4. Developer guide with architecture information
        5. Changelog for version 1.0.0
        
        Make sure the documentation is:
        - Clear and well-organized
        - Includes practical examples
        - Has proper installation and usage instructions
        - Includes troubleshooting section
        
        Return the result as a valid JSON object following the specified format.
        """
        
        return prompt
    
    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""
        
        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="documentation_assistant",
            model_client=model_client,
            system_message=self.system_message
        )

        # Create cancellation token
        cancellation_token = CancellationToken()

        # Send message directly to assistant and get response
        response = await assistant.on_messages(
            messages=[TextMessage(content=prompt, source="user")],
            cancellation_token=cancellation_token
        )
        
        # Extract the response text
        response_text = ""
        if hasattr(response, 'chat_message') and response.chat_message:
            if isinstance(response.chat_message, TextMessage):
                response_text = response.chat_message.content
            elif hasattr(response.chat_message, 'content'):
                response_text = response.chat_message.content
        
        if not response_text:
            logger.warning("No valid text response from AssistantAgent.")
            return ""
            
        return response_text
    
    def _parse_documentation_response(self, response: str) -> Dict[str, Any]:
        """Parse the documentation response."""
        try:
            # Clean up response
            response = response.strip()
            
            # Try to find JSON in markdown code blocks
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            
            # Try to extract raw JSON
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON: {e}")
        except Exception as e:
            logger.warning(f"Error parsing response: {e}")
        
        logger.info("JSON parsing failed, creating basic documentation structure")
        return self._create_basic_documentation(response)
    
    def _create_basic_documentation(self, text: str) -> Dict[str, Any]:
        """Create basic documentation structure."""
        readme_content = f"""# Project Documentation

## Overview
This project was automatically generated and documented.

## Installation
```bash
pip install -r requirements.txt
```

## Usage
```python
from main import main
main()
```

## Description
{text[:500] if len(text) > 500 else text}

## License
MIT License
"""
        
        return {
            "readme": {
                "content": readme_content,
                "sections": ["Overview", "Installation", "Usage", "Description", "License"]
            },
            "api_documentation": [],
            "user_guide": {
                "content": "Please refer to the README for usage instructions.",
                "sections": ["Getting Started"]
            },
            "developer_guide": {
                "content": "Please refer to the source code for implementation details.",
                "sections": ["Architecture"]
            },
            "changelog": {
                "version": "1.0.0",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "changes": ["Initial release"]
            }
        }
    
    def _enhance_documentation(self, documentation: Dict[str, Any],
                             code_structure: Dict[str, Any],
                             requirements: Dict[str, Any]) -> Dict[str, Any]:
        """Enhance the generated documentation."""
        # Add project statistics to README if not present
        if "readme" in documentation:
            readme = documentation["readme"].get("content", "")
            if "## Statistics" not in readme:
                stats_section = f"""
## Statistics
- Total Modules: {len(code_structure.get('modules', []))}
- Total Lines of Code: {code_structure.get('total_lines', 0)}
- Total Functions: {code_structure.get('total_functions', 0)}
- Total Classes: {code_structure.get('total_classes', 0)}
"""
                documentation["readme"]["content"] = readme + "\n" + stats_section
        
        # Ensure changelog has current date
        if "changelog" in documentation:
            documentation["changelog"]["date"] = datetime.now().strftime("%Y-%m-%d")
        
        return documentation
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate the input data."""
        if not super().validate_input(input_data):
            return False
        return "code" in input_data and "requirements" in input_data