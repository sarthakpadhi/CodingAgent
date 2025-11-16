"""Configuration module for the Multi-Agent Framework."""

import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class LLMConfig:
    """Configuration for Language Model."""
    
    api_key: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 4000
    timeout: int = 300
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Create LLMConfig from environment variables."""
        return cls(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
            temperature=float(os.getenv("TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("MAX_TOKENS", "4000")),
            timeout=int(os.getenv("TIMEOUT_SECONDS", "300"))
        )


@dataclass
class FrameworkConfig:
    """Main configuration for the Multi-Agent Framework."""
    
    llm_config: LLMConfig
    max_iterations: int = 5
    log_level: str = "INFO"
    log_file: str = "multi_agent_framework.log"
    
    @classmethod
    def from_env(cls) -> "FrameworkConfig":
        """Create FrameworkConfig from environment variables."""
        return cls(
            llm_config=LLMConfig.from_env(),
            max_iterations=int(os.getenv("MAX_ITERATIONS", "5")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_file=os.getenv("LOG_FILE", "multi_agent_framework.log")
        )


def setup_logging(config: FrameworkConfig) -> logging.Logger:
    """Set up logging configuration."""
    logging.basicConfig(
        level=getattr(logging, config.log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(config.log_file),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("multi_agent_framework")


def get_autogen_config() -> Dict[str, Any]:
    """Get AutoGen configuration."""
    config = FrameworkConfig.from_env()
    
    return {
        "seed": 42,
        "temperature": config.llm_config.temperature,
        "config_list": [
            {
                "model": config.llm_config.model,
                "api_key": config.llm_config.api_key,
            }
        ],
        "timeout": config.llm_config.timeout,
    }


# Create a singleton configuration instance
framework_config = FrameworkConfig.from_env()
logger = setup_logging(framework_config)