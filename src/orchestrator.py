"""Main Orchestrator for the Multi-Agent Framework (Async Version)."""

import json
import os
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from src.config import logger, framework_config
from src.agents.requirement_agent import RequirementAnalysisAgent
from src.agents.coding_agent import CodingAgent
from src.agents.review_agent import CodeReviewAgent
from src.agents.documentation_agent import DocumentationAgent
from src.agents.test_agent import TestGenerationAgent
from src.agents.deployment_agent import DeploymentAgent


@dataclass
class WorkflowResult:
    """Result of a workflow execution."""
    status: str
    requirements: Optional[Dict[str, Any]] = None
    code: Optional[Dict[str, Any]] = None
    review: Optional[Dict[str, Any]] = None
    documentation: Optional[Dict[str, Any]] = None
    tests: Optional[Dict[str, Any]] = None
    deployment: Optional[Dict[str, Any]] = None
    iterations: int = 0
    error: Optional[str] = None
    timestamp: Optional[str] = None


class MultiAgentOrchestrator:
    """Asynchronous Orchestrator for managing the multi-agent workflow."""

    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        logger.info("Initializing Multi-Agent Orchestrator (async)...")

        self.requirement_agent = RequirementAnalysisAgent()
        self.coding_agent = CodingAgent()
        self.review_agent = CodeReviewAgent()
        self.documentation_agent = DocumentationAgent()
        self.test_agent = TestGenerationAgent()
        self.deployment_agent = DeploymentAgent()

        self.max_iterations = framework_config.max_iterations
        self.current_workflow: Optional[WorkflowResult] = None

        logger.info("Orchestrator initialized successfully")

    async def process_requirement(self, requirement_text: str) -> WorkflowResult:
        """Process a requirement through the async workflow."""
        logger.info(f"Starting async workflow for requirement: {requirement_text[:100]}...")

        try:
            self.current_workflow = WorkflowResult(
                status="in_progress",
                timestamp=datetime.now().isoformat()
            )

            # Step 1: Requirement Analysis
            logger.info("Step 1: Analyzing requirements...")
            req_result = await self.requirement_agent.process({"requirement": requirement_text})
            if req_result["status"] != "success":
                raise Exception(f"Requirement analysis failed: {req_result.get('error')}")
            self.current_workflow.requirements = req_result["requirements"]

            # Step 2: Code Generation with Review Loop
            logger.info("Step 2: Generating code...")
            code_result, iterations = await self._code_generation_loop(req_result["requirements"])
            self.current_workflow.code = code_result["code"]
            self.current_workflow.iterations = iterations

            # Step 3: Final Code Review
            logger.info("Step 3: Final code review...")
            review_result = await self.review_agent.process({
                "code": code_result["code"],
                "requirements": req_result["requirements"],
                "iteration": iterations
            })
            self.current_workflow.review = review_result["review"]

            # Step 4: Documentation
            logger.info("Step 4: Generating documentation...")
            doc_result = await self.documentation_agent.process({
                "code": code_result["code"],
                "requirements": req_result["requirements"],
                "review": review_result["review"]
            })
            self.current_workflow.documentation = doc_result["documentation"]

            # Step 5: Test Generation
            logger.info("Step 5: Generating test cases...")
            test_result = await self.test_agent.process({
                "code": code_result["code"],
                "requirements": req_result["requirements"]
            })
            self.current_workflow.tests = test_result["tests"]

            # Step 6: Deployment
            logger.info("Step 6: Generating deployment configuration...")
            deploy_result = await self.deployment_agent.process({
                "code": code_result["code"],
                "requirements": req_result["requirements"],
                "tests": test_result["tests"]
            })
            self.current_workflow.deployment = deploy_result["deployment"]

            # Save outputs (sync)
            await asyncio.to_thread(self._save_outputs)

            self.current_workflow.status = "completed"
            logger.info("Workflow completed successfully!")
            return self.current_workflow

        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            self.current_workflow.status = "failed"
            self.current_workflow.error = str(e)
            return self.current_workflow

    async def _code_generation_loop(self, requirements: Dict[str, Any]) -> tuple:
        """Run code → review → feedback loop asynchronously."""
        iteration = 1
        code_result, feedback = None, None

        while iteration <= self.max_iterations:
            logger.info(f"Code generation iteration {iteration}/{self.max_iterations}")

            code_result = await self.coding_agent.process({
                "requirements": requirements,
                "iteration": iteration,
                "feedback": feedback
            })

            if code_result["status"] != "success":
                raise Exception(f"Code generation failed: {code_result.get('error')}")

            review_result = await self.review_agent.process({
                "code": code_result["code"],
                "requirements": requirements,
                "iteration": iteration
            })

            if not review_result.get("needs_revision", False):
                logger.info(f"Code approved after {iteration} iteration(s)")
                break

            feedback = self._extract_feedback(review_result["review"])
            if iteration == self.max_iterations:
                logger.warning("Max iterations reached, proceeding with current code")
                break

            iteration += 1

        return code_result, iteration

    def _extract_feedback(self, review: Dict[str, Any]) -> str:
        """Extract summarized feedback."""
        feedback_parts = []
        for issue in review.get("issues", []):
            if issue.get("severity") in ["critical", "high"]:
                feedback_parts.append(
                    f"- {issue.get('category', 'Issue')}: {issue.get('description', '')} "
                    f"(File: {issue.get('file', 'unknown')}, Line: {issue.get('line', 'N/A')}) "
                    f"→ Suggestion: {issue.get('suggestion', 'Fix the issue')}"
                )
        for improvement in review.get("improvements", [])[:3]:
            feedback_parts.append(f"- {improvement.get('category', 'Improvement')}: {improvement.get('description', '')}")
        if review.get("feedback_summary"):
            feedback_parts.append(f"\nOverall: {review['feedback_summary']}")
        return "\n".join(feedback_parts)

    def _save_outputs(self):
        """Save results to disk (executed in threadpool)."""
        if not self.current_workflow:
            return

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            project_name = "project"
            if self.current_workflow.requirements and isinstance(self.current_workflow.requirements, dict):
                project_name = self.current_workflow.requirements.get("project_name", "project")
            
            project_name = project_name.lower().replace(" ", "_")
            project_dir = self.output_dir / f"{project_name}_{timestamp}"
            project_dir.mkdir(parents=True, exist_ok=True)

            # Save the full workflow as JSON
            workflow_path = project_dir / "workflow_summary.json"
            with open(workflow_path, "w", encoding="utf-8") as f:
                # Convert dataclass to dict for JSON serialization
                workflow_dict = {
                    "status": self.current_workflow.status,
                    "requirements": self.current_workflow.requirements,
                    "code": self.current_workflow.code,
                    "review": self.current_workflow.review,
                    "documentation": self.current_workflow.documentation,
                    "tests": self.current_workflow.tests,
                    "deployment": self.current_workflow.deployment,
                    "iterations": self.current_workflow.iterations,
                    "error": self.current_workflow.error,
                    "timestamp": self.current_workflow.timestamp
                }
                json.dump(workflow_dict, f, indent=4, ensure_ascii=False, default=str)

            # Save code files
            if self.current_workflow.code and isinstance(self.current_workflow.code, dict):
                code_dir = project_dir / "src"
                code_dir.mkdir(parents=True, exist_ok=True)
                
                # Handle code modules
                modules = self.current_workflow.code.get("modules", [])
                if isinstance(modules, list):
                    for module in modules:
                        if isinstance(module, dict):
                            filename = module.get("name", "module.py")
                            code_content = module.get("code", "")
                            
                            file_path = code_dir / filename
                            file_path.parent.mkdir(parents=True, exist_ok=True)
                            
                            with open(file_path, "w", encoding="utf-8") as f:
                                f.write(str(code_content))
                
                # Save requirements.txt if external dependencies exist
                ext_deps = self.current_workflow.code.get("external_dependencies", [])
                if ext_deps and isinstance(ext_deps, list):
                    with open(project_dir / "requirements.txt", "w", encoding="utf-8") as f:
                        f.write("\n".join(str(dep) for dep in ext_deps))

            # Save documentation
            if self.current_workflow.documentation and isinstance(self.current_workflow.documentation, dict):
                docs_dir = project_dir / "docs"
                docs_dir.mkdir(parents=True, exist_ok=True)
                
                # Save README
                readme = self.current_workflow.documentation.get("readme", {})
                if isinstance(readme, dict) and readme.get("content"):
                    with open(project_dir / "README.md", "w", encoding="utf-8") as f:
                        f.write(str(readme["content"]))
                
                # Save user guide
                user_guide = self.current_workflow.documentation.get("user_guide", {})
                if isinstance(user_guide, dict) and user_guide.get("content"):
                    with open(docs_dir / "USER_GUIDE.md", "w", encoding="utf-8") as f:
                        f.write(str(user_guide["content"]))
                
                # Save developer guide
                dev_guide = self.current_workflow.documentation.get("developer_guide", {})
                if isinstance(dev_guide, dict) and dev_guide.get("content"):
                    with open(docs_dir / "DEVELOPER_GUIDE.md", "w", encoding="utf-8") as f:
                        f.write(str(dev_guide["content"]))
                
                # Save changelog
                changelog = self.current_workflow.documentation.get("changelog", {})
                if isinstance(changelog, dict):
                    with open(docs_dir / "CHANGELOG.md", "w", encoding="utf-8") as f:
                        f.write(f"# Changelog\n\n")
                        f.write(f"## Version {changelog.get('version', '1.0.0')} - {changelog.get('date', 'N/A')}\n\n")
                        changes = changelog.get("changes", [])
                        if isinstance(changes, list):
                            for change in changes:
                                f.write(f"- {change}\n")

            # Save tests
            if self.current_workflow.tests and isinstance(self.current_workflow.tests, dict):
                test_dir = project_dir / "tests"
                test_dir.mkdir(parents=True, exist_ok=True)
                
                # Save test modules
                test_modules = self.current_workflow.tests.get("test_modules", [])
                if isinstance(test_modules, list):
                    for test_module in test_modules:
                        if isinstance(test_module, dict):
                            filename = test_module.get("name", "test_module.py")
                            code_content = test_module.get("code", "")
                            
                            with open(test_dir / filename, "w", encoding="utf-8") as f:
                                f.write(str(code_content))
                
                # Save test fixtures
                test_fixtures = self.current_workflow.tests.get("test_fixtures", {})
                if isinstance(test_fixtures, dict) and test_fixtures.get("code"):
                    with open(test_dir / "conftest.py", "w", encoding="utf-8") as f:
                        f.write(str(test_fixtures["code"]))
                
                # Save test commands as a script
                test_commands = self.current_workflow.tests.get("test_commands", [])
                if isinstance(test_commands, list) and test_commands:
                    with open(test_dir / "run_tests.sh", "w", encoding="utf-8") as f:
                        f.write("#!/bin/bash\n\n")
                        for cmd in test_commands:
                            f.write(f"{cmd}\n")

            # Save deployment files
            if self.current_workflow.deployment and isinstance(self.current_workflow.deployment, dict):
                deploy_dir = project_dir / "deployment"
                deploy_dir.mkdir(parents=True, exist_ok=True)
                
                # Save Docker files
                docker_config = self.current_workflow.deployment.get("docker", {})
                if isinstance(docker_config, dict):
                    if docker_config.get("dockerfile"):
                        with open(project_dir / "Dockerfile", "w", encoding="utf-8") as f:
                            f.write(str(docker_config["dockerfile"]))
                    
                    if docker_config.get("docker_compose"):
                        with open(project_dir / "docker-compose.yml", "w", encoding="utf-8") as f:
                            f.write(str(docker_config["docker_compose"]))
                    
                    if docker_config.get("dockerignore"):
                        with open(project_dir / ".dockerignore", "w", encoding="utf-8") as f:
                            f.write(str(docker_config["dockerignore"]))
                
                # Save deployment scripts
                scripts = self.current_workflow.deployment.get("scripts", [])
                if isinstance(scripts, list):
                    for script in scripts:
                        if isinstance(script, dict):
                            filename = script.get("name", "deploy.sh")
                            content = script.get("content", "")
                            
                            with open(deploy_dir / filename, "w", encoding="utf-8") as f:
                                f.write(str(content))
                
                # Save CI/CD configs
                ci_cd = self.current_workflow.deployment.get("ci_cd", {})
                if isinstance(ci_cd, dict):
                    if ci_cd.get("github_actions"):
                        github_dir = project_dir / ".github" / "workflows"
                        github_dir.mkdir(parents=True, exist_ok=True)
                        with open(github_dir / "deploy.yml", "w", encoding="utf-8") as f:
                            f.write(str(ci_cd["github_actions"]))
                
                # Save deployment guide
                deploy_guide = self.current_workflow.deployment.get("deployment_guide")
                if deploy_guide:
                    with open(deploy_dir / "DEPLOYMENT_GUIDE.md", "w", encoding="utf-8") as f:
                        f.write(str(deploy_guide))

            logger.info(f"All outputs saved to: {project_dir}")
            
        except Exception as e:
            logger.error(f"Error saving outputs: {str(e)}", exc_info=True)

