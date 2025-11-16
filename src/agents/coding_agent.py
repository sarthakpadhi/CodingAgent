"""Coding Agent for the Multi-Agent Framework."""

from typing import Dict, Any
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger
import json
import re


class CodingAgent(BaseAgent):
    """Agent responsible for generating Python code from requirements."""
    
    def __init__(self):
        system_message = """You are an Expert Python Developer. Your role is to:
        1. Convert structured requirements into clean, efficient Python code
        2. Follow best practices and design patterns
        3. Implement proper error handling and validation
        4. Use appropriate data structures and algorithms
        5. Write modular and maintainable code
        6. Include proper type hints and docstrings
        
        Code Standards:
        - Follow PEP 8 style guide
        - Use meaningful variable and function names
        - Implement SOLID principles where applicable
        - Add comprehensive error handling
        - Include logging statements
        - Write self-documenting code
        
        Output Format:
        {
            "modules": [
                {
                    "name": "module_name.py",
                    "code": "# Python code here",
                    "description": "Module description",
                    "dependencies": ["dependency1", "dependency2"]
                }
            ],
            "main_file": "main.py",
            "entry_point": "main()",
            "external_dependencies": ["package1", "package2"],
            "python_version": "3.8+"
        }
        
        Always return ONLY valid JSON in your response.
        """
        super().__init__("CodingExpert", system_message)
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate Python code from structured requirements.
        
        Args:
            input_data: Dictionary containing structured requirements
            
        Returns:
            Dictionary containing generated code modules
        """
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")
            
            requirements = input_data.get("requirements", {})
            iteration = input_data.get("iteration", 1)
            feedback = input_data.get("feedback", None)
            
            logger.info(f"Generating code for project: {requirements.get('project_name', 'Unknown')}")
            
            # Create prompt based on requirements and feedback
            prompt = self._create_coding_prompt(requirements, feedback, iteration)
            
            # Get response from the agent
            response = await self._get_agent_response(prompt)
            
            # Parse and validate the response
            code_modules = self._parse_code_response(response)
            
            # Post-process the code
            code_modules = self._post_process_code(code_modules)
            
            self.log_conversation("user", json.dumps(requirements, indent=2))
            self.log_conversation("assistant", json.dumps(code_modules, indent=2))
            
            return {
                "status": "success",
                "code": code_modules,
                "iteration": iteration,
                "agent": self.name
            }
            
        except Exception as e:
            logger.error(f"Error in CodingAgent: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }
    
    def _create_coding_prompt(self, requirements: Dict[str, Any], 
                            feedback: str = None, iteration: int = 1) -> str:
        """Create a detailed prompt for code generation."""
        prompt = f"""
        Generate Python code for the following project:
        
        Project: {requirements.get('project_name', 'Unknown Project')}
        Description: {requirements.get('description', '')}
        
        Functional Requirements:
        {json.dumps(requirements.get('functional_requirements', []), indent=2)}
        
        Non-Functional Requirements:
        {json.dumps(requirements.get('non_functional_requirements', []), indent=2)}
        
        Technical Constraints:
        {json.dumps(requirements.get('technical_constraints', []), indent=2)}
        
        Suggested Modules:
        {json.dumps(requirements.get('modules', []), indent=2)}
        """
        
        if feedback and iteration > 1:
            prompt += f"""
        
        IMPORTANT - This is iteration {iteration}. Address the following feedback:
        {feedback}
        
        Ensure all issues are resolved and the code is improved based on the feedback.
        """
        
        prompt += """
        
        Please generate:
        1. Complete Python modules with all necessary functions
        2. Main entry point file
        3. Proper error handling and validation
        4. Type hints and comprehensive docstrings
        5. Logging statements for debugging
        
        Return the result as a valid JSON object following the specified format.
        """
        
        return prompt
    
    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""
        
        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="coding_assistant",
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
    
    def _parse_code_response(self, response: str) -> Dict[str, Any]:
        """Parse the code from agent response."""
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
        
        # If JSON parsing fails, try to extract code blocks
        logger.info("JSON parsing failed, extracting code blocks")
        return self._extract_code_blocks(response)
    
    def _extract_code_blocks(self, text: str) -> Dict[str, Any]:
        """Extract Python code blocks from text."""
        code_blocks = re.findall(r'```python\n(.*?)```', text, re.DOTALL)
        
        if code_blocks:
            return {
                "modules": [
                    {
                        "name": f"module_{i}.py",
                        "code": code.strip(),
                        "description": f"Module {i}",
                        "dependencies": []
                    }
                    for i, code in enumerate(code_blocks, 1)
                ],
                "main_file": "main.py",
                "entry_point": "main()",
                "external_dependencies": [],
                "python_version": "3.8+"
            }
        
        # Create a basic module if no code blocks found
        logger.info("No code blocks found, creating basic module")
        return self._create_basic_module()
    
    def _create_basic_module(self) -> Dict[str, Any]:
        """Create a basic module structure."""
        basic_code = '''"""Auto-generated module."""

import logging
from typing import Any, Dict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main() -> None:
    """Main entry point."""
    logger.info("Starting application...")
    try:
        # TODO: Implement main logic
        process_data({})
        logger.info("Application completed successfully")
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise


def process_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Process input data.
    
    Args:
        data: Input data to process
        
    Returns:
        Processed data
    """
    logger.info(f"Processing data: {data}")
    # TODO: Implement processing logic
    return {"status": "success", "data": data}


if __name__ == "__main__":
    main()
'''
        
        return {
            "modules": [
                {
                    "name": "main.py",
                    "code": basic_code,
                    "description": "Main module",
                    "dependencies": []
                }
            ],
            "main_file": "main.py",
            "entry_point": "main()",
            "external_dependencies": [],
            "python_version": "3.8+"
        }
    
    def _post_process_code(self, code_modules: Dict[str, Any]) -> Dict[str, Any]:
        """Post-process the generated code."""
        # Ensure all code has proper imports
        for module in code_modules.get("modules", []):
            code = module.get("code", "")
            if code and "import" not in code:
                module["code"] = "import logging\nimport sys\n\n" + code
        
        return code_modules
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate the input data."""
        if not super().validate_input(input_data):
            return False
        return "requirements" in input_data