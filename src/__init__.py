"""Multi-Agent Framework Package."""

from src.config import framework_config, logger
from src.orchestrator import MultiAgentOrchestrator, WorkflowResult

__all__ = [
    "framework_config",
    "logger",
    "MultiAgentOrchestrator",
    "WorkflowResult"
]

__version__ = "1.0.0"
