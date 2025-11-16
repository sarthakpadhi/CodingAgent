"""Code Review Agent for the Multi-Agent Framework."""

from typing import Dict, Any, List
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger
import json
import ast
import re


class CodeReviewAgent(BaseAgent):
    """Agent responsible for reviewing and validating generated code."""
    
    def __init__(self):
        system_message = """You are a Senior Code Review Expert. Your role is to:
        1. Review Python code for correctness, efficiency, and security
        2. Check for code quality and best practices
        3. Identify bugs, vulnerabilities, and performance issues
        4. Verify adherence to requirements
        5. Suggest improvements and optimizations
        6. Ensure proper error handling and edge cases
        
        Review Criteria:
        - Correctness: Does the code work as intended?
        - Efficiency: Are there performance bottlenecks?
        - Security: Are there any security vulnerabilities?
        - Readability: Is the code clean and maintainable?
        - Best Practices: Does it follow Python conventions?
        - Testing: Is the code testable?
        - Documentation: Are there proper docstrings and comments?
        
        Output Format:
        {
            "review_status": "approved/needs_revision/rejected",
            "score": 0-100,
            "issues": [
                {
                    "severity": "critical/high/medium/low",
                    "category": "bug/security/performance/style/documentation",
                    "file": "filename.py",
                    "line": line_number,
                    "description": "Issue description",
                    "suggestion": "How to fix it"
                }
            ],
            "improvements": [
                {
                    "category": "optimization/refactoring/enhancement",
                    "description": "Improvement suggestion",
                    "example": "Code example"
                }
            ],
            "positive_aspects": ["aspect1", "aspect2"],
            "compliance": {
                "requirements_met": true/false,
                "missing_requirements": ["req1", "req2"]
            },
            "feedback_summary": "Overall feedback text"
        }
        
        Always return ONLY valid JSON in your response.
        """
        super().__init__("CodeReviewer", system_message)
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Review the generated code.
        
        Args:
            input_data: Dictionary containing code modules and requirements
            
        Returns:
            Code review results
        """
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")
            
            code_modules = input_data.get("code", {})
            requirements = input_data.get("requirements", {})
            iteration = input_data.get("iteration", 1)
            
            logger.info(f"Reviewing code (iteration {iteration})...")
            
            # Perform static analysis
            static_issues = self._perform_static_analysis(code_modules)
            
            # Create review prompt
            prompt = self._create_review_prompt(code_modules, requirements, static_issues)
            
            # Get review from agent
            response = await self._get_agent_response(prompt)
            
            # Parse review response
            review_result = self._parse_review_response(response)
            
            # Enhance review with static analysis
            review_result = self._enhance_review(review_result, static_issues)
            
            self.log_conversation("user", json.dumps(code_modules, indent=2))
            self.log_conversation("assistant", json.dumps(review_result, indent=2))
            
            return {
                "status": "success",
                "review": review_result,
                "iteration": iteration,
                "needs_revision": review_result.get("review_status") == "needs_revision",
                "agent": self.name
            }
            
        except Exception as e:
            logger.error(f"Error in CodeReviewAgent: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }
    
    def _perform_static_analysis(self, code_modules: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Perform static code analysis."""
        issues = []
        
        for module in code_modules.get("modules", []):
            module_name = module.get("name", "unknown.py")
            code = module.get("code", "")
            
            if not code or not code.strip():
                continue
            
            # Check for syntax errors
            try:
                ast.parse(code)
            except SyntaxError as e:
                issues.append({
                    "severity": "critical",
                    "category": "bug",
                    "file": module_name,
                    "line": e.lineno or 0,
                    "description": f"Syntax error: {e.msg}",
                    "suggestion": "Fix the syntax error"
                })
            except Exception as e:
                logger.warning(f"AST parsing failed for {module_name}: {e}")
            
            # Check for common issues
            lines = code.split("\n")
            for i, line in enumerate(lines, 1):
                # Check for print statements (should use logging)
                if re.match(r'^\s*print\(', line):
                    issues.append({
                        "severity": "low",
                        "category": "style",
                        "file": module_name,
                        "line": i,
                        "description": "Using print() instead of logging",
                        "suggestion": "Replace with logger.info() or appropriate logging level"
                    })
                
                # Check for bare except
                if re.match(r'^\s*except\s*:', line):
                    issues.append({
                        "severity": "medium",
                        "category": "bug",
                        "file": module_name,
                        "line": i,
                        "description": "Bare except clause",
                        "suggestion": "Specify exception type or use Exception"
                    })
                
                # Check for hardcoded passwords
                if re.search(r'password\s*=\s*["\']', line, re.IGNORECASE):
                    issues.append({
                        "severity": "critical",
                        "category": "security",
                        "file": module_name,
                        "line": i,
                        "description": "Possible hardcoded password",
                        "suggestion": "Use environment variables or secure configuration"
                    })
        
        return issues
    
    def _create_review_prompt(self, code_modules: Dict[str, Any], 
                             requirements: Dict[str, Any],
                             static_issues: List[Dict[str, Any]]) -> str:
        """Create a detailed prompt for code review."""
        prompt = f"""
        Please review the following Python code against the requirements:
        
        === REQUIREMENTS ===
        Project: {requirements.get('project_name', 'Unknown')}
        Functional Requirements: {json.dumps(requirements.get('functional_requirements', []), indent=2)}
        Non-Functional Requirements: {json.dumps(requirements.get('non_functional_requirements', []), indent=2)}
        
        === CODE MODULES ===
        """
        
        for module in code_modules.get("modules", []):
            prompt += f"""
        
        File: {module.get('name', 'unknown.py')}
        ```python
{module.get('code', '')}
        ```
        """
        
        if static_issues:
            prompt += f"""
        
        === STATIC ANALYSIS ISSUES ===
        {json.dumps(static_issues, indent=2)}
        """
        
        prompt += """
        
        Please provide a comprehensive code review including:
        1. Verification that all requirements are met
        2. Identification of bugs, security issues, and performance problems
        3. Code quality assessment
        4. Specific suggestions for improvement
        5. Overall score and approval status
        
        Return the result as a valid JSON object following the specified format.
        """
        
        return prompt
    
    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""
        
        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="review_assistant",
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
    
    def _parse_review_response(self, response: str) -> Dict[str, Any]:
        """Parse the review response."""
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
        
        logger.info("JSON parsing failed, creating basic review structure")
        return self._create_basic_review(response)
    
    def _create_basic_review(self, text: str) -> Dict[str, Any]:
        """Create a basic review structure."""
        return {
            "review_status": "needs_revision",
            "score": 70,
            "issues": [],
            "improvements": [],
            "positive_aspects": ["Code structure is present"],
            "compliance": {
                "requirements_met": False,
                "missing_requirements": ["Unable to verify requirements"]
            },
            "feedback_summary": text[:500] if len(text) > 500 else text
        }
    
    def _enhance_review(self, review: Dict[str, Any], 
                       static_issues: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Enhance review with static analysis results."""
        # Merge static issues with review issues
        existing_issues = review.get("issues", [])
        
        for static_issue in static_issues:
            # Check if issue already exists
            duplicate = False
            for existing in existing_issues:
                if (existing.get("file") == static_issue.get("file") and
                    existing.get("line") == static_issue.get("line")):
                    duplicate = True
                    break
            
            if not duplicate:
                existing_issues.append(static_issue)
        
        review["issues"] = existing_issues
        
        # Adjust score based on issues
        critical_issues = len([i for i in existing_issues if i.get("severity") == "critical"])
        high_issues = len([i for i in existing_issues if i.get("severity") == "high"])
        
        if critical_issues > 0:
            review["review_status"] = "needs_revision"
            review["score"] = max(0, min(review.get("score", 100), 60 - (critical_issues * 10)))
        elif high_issues > 2:
            review["review_status"] = "needs_revision"
            review["score"] = max(0, min(review.get("score", 100), 70 - (high_issues * 5)))
        
        return review
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate the input data."""
        if not super().validate_input(input_data):
            return False
        return "code" in input_data and "requirements" in input_data