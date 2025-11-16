"""Requirement Analysis Agent for the Multi-Agent Framework."""

import json
import re
from typing import Dict, Any
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger


class RequirementAnalysisAgent(BaseAgent):
    """Agent responsible for analyzing and structuring software requirements."""

    def __init__(self):
        system_message = """You are a Requirements Analysis Expert. Your role is to:
        1. Take natural language input and convert it into structured software requirements
        2. Identify functional and non-functional requirements
        3. Clarify ambiguous requirements
        4. Define clear acceptance criteria
        5. Identify potential edge cases and constraints
        
        Output Format:
        {
            "project_name": "Name of the project",
            "description": "Brief project description",
            "functional_requirements": [
                {
                    "id": "FR1",
                    "description": "Requirement description",
                    "priority": "high/medium/low",
                    "acceptance_criteria": ["criteria1", "criteria2"]
                }
            ],
            "non_functional_requirements": [
                {
                    "id": "NFR1",
                    "category": "performance/security/usability/reliability",
                    "description": "Requirement description",
                    "metrics": "Measurable metrics"
                }
            ],
            "technical_constraints": ["constraint1", "constraint2"],
            "assumptions": ["assumption1", "assumption2"],
            "edge_cases": ["edge_case1", "edge_case2"],
            "modules": [
                {
                    "name": "module_name",
                    "description": "module description",
                    "functions": ["function1", "function2"]
                }
            ]
        }
        
        Always return ONLY valid JSON in your response.
        """
        super().__init__("RequirementAnalyst", system_message)

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Asynchronously process natural language requirements into structured format."""
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")

            requirement_text = input_data.get("requirement", "").strip()
            if not requirement_text:
                raise ValueError("No requirement text provided")

            logger.info(f"Processing requirement: {requirement_text[:100]}...")

            prompt = f"""
            Analyze the following software requirement and provide a structured output:
            
            Requirement: {requirement_text}
            
            Please provide a comprehensive analysis including:
            1. Clear functional requirements with acceptance criteria
            2. Non-functional requirements with measurable metrics
            3. Technical constraints and assumptions
            4. Potential edge cases
            5. Suggested module structure
            
            Return the result as a valid JSON object following the specified format.
            """

            # Run analysis via AssistantAgent
            response_text = await self._get_agent_response(prompt)
            structured_requirements = self._parse_response(response_text)

            # Log both user and assistant messages
            self.log_conversation("user", requirement_text)
            self.log_conversation(
                "assistant", json.dumps(structured_requirements, indent=2)
            )

            return {
                "status": "success",
                "requirements": structured_requirements,
                "agent": self.name,
            }

        except Exception as e:
            logger.error(f"Error in RequirementAnalysisAgent: {e}")
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name,
            }

    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""
        
        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="requirement_assistant",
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

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Parse model response into structured JSON."""
        try:
            # Clean up response
            response = response.strip()
            
            # Try to find JSON in the response (handle markdown code blocks)
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            
            # Try to find raw JSON
            match = re.search(r'\{.*\}', response, re.DOTALL)
            if match:
                json_str = match.group()
                return json.loads(json_str)
                
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON: {e}")
        except Exception as e:
            logger.warning(f"Error parsing response: {e}")

        logger.info("Using fallback structure due to parsing failure")
        return self._create_basic_structure(response)

    def _create_basic_structure(self, text: str) -> Dict[str, Any]:
        """Fallback basic structure when JSON cannot be parsed."""
        return {
            "project_name": "Unnamed Project",
            "description": text[:200] if len(text) > 200 else text,
            "functional_requirements": [
                {
                    "id": "FR1",
                    "description": "Process user input as specified",
                    "priority": "high",
                    "acceptance_criteria": [
                        "System accepts input",
                        "System processes input",
                        "System returns output",
                    ],
                }
            ],
            "non_functional_requirements": [],
            "technical_constraints": [],
            "assumptions": ["Standard development environment"],
            "edge_cases": [],
            "modules": [
                {
                    "name": "main",
                    "description": "Main module",
                    "functions": ["process_input", "generate_output"],
                }
            ],
        }

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate input data format."""
        return super().validate_input(input_data) and isinstance(
            input_data.get("requirement"), str
        )