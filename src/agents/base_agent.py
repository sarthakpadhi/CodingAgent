"""Base Agent class for the Multi-Agent Framework."""

from typing import Dict, Any, Optional, List
from abc import ABC, abstractmethod
from autogen_agentchat.agents import AssistantAgent

from src.config import logger, get_autogen_config

from autogen_ext.models.openai import OpenAIChatCompletionClient


model_client = OpenAIChatCompletionClient(
    model="gpt-4.1-nano",
    # api_key="YOUR_API_KEY",
)


class BaseAgent(ABC):
    """Base class for all agents in the framework."""
    
    def __init__(self, name: str, system_message: str):
        """
        Initialize the base agent.
        
        Args:
            name: Name of the agent
            system_message: System message defining agent behavior
        """
        self.name = name
        self.system_message = system_message
        self.agent = self._create_agent()
        self.conversation_history: List[Dict[str, Any]] = []
        logger.info(f"Initialized agent: {self.name}")
    
    def _create_agent(self) -> AssistantAgent:
        """Create the AutoGen agent instance."""
        llm_config = get_autogen_config()
        
        return AssistantAgent(
            name=self.name,
            system_message=self.system_message,
            model_client=model_client,
            # max_consecutive_auto_reply=10,
            # human_input_mode="NEVER"
        )
    
    @abstractmethod
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process the input and return the output.
        
        Args:
            input_data: Input data for the agent
            
        Returns:
            Processed output from the agent
        """
        pass
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """
        Validate the input data.
        
        Args:
            input_data: Input data to validate
            
        Returns:
            True if input is valid, False otherwise
        """
        return input_data is not None and isinstance(input_data, dict)
    
    def log_conversation(self, role: str, content: str):
        """Log the conversation."""
        self.conversation_history.append({
            "role": role,
            "content": content,
            "agent": self.name
        })
        logger.debug(f"{self.name} - {role}: {content[:100]}...")
    
    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get the conversation history."""
        return self.conversation_history
    
    def reset(self):
        """Reset the agent state."""
        self.conversation_history = []
        logger.info(f"Reset agent: {self.name}")