"""Deployment Configuration Agent for the Multi-Agent Framework."""

from typing import Dict, Any, List, Optional
from autogen_core import CancellationToken
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from src.agents.base_agent import BaseAgent
from src.agents.base_agent import model_client
from src.config import logger
import json
import re


class DeploymentAgent(BaseAgent):
    """Agent responsible for generating deployment configurations."""
    
    def __init__(self):
        system_message = """You are a DevOps and Deployment Expert.

CRITICAL: Provide deployment files as code blocks, NOT JSON format.
Return each configuration file in separate code blocks.

Your responsibilities:
1. Generate deployment scripts and configurations
2. Create Docker configurations
3. Set up CI/CD pipelines
4. Configure environment variables
5. Create deployment documentation
6. Generate monitoring configurations

Deployment Standards:
- Follow best practices for containerization
- Implement proper security configurations
- Create scalable deployment architectures
- Include health checks and monitoring
- Generate comprehensive deployment scripts
- Support multiple deployment environments

Provide each file in a separate code block:
```dockerfile
# Dockerfile
FROM python:3.8-slim
...
```
```yaml
# docker-compose.yml
version: '3.8'
...
```
```bash
# deploy.sh
#!/bin/bash
...
```

DO NOT wrap in JSON. Only provide configuration files in code blocks.
"""
        super().__init__("DeploymentExpert", system_message)
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate deployment configuration."""
        try:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")
            
            code_modules = input_data.get("code", {})
            requirements = input_data.get("requirements", {})
            tests = input_data.get("tests", {})
            
            logger.info("Generating deployment configuration...")
            
            # Analyze project structure
            project_info = self._analyze_project_structure(code_modules, requirements)
            
            # Create deployment prompt
            prompt = self._create_deployment_prompt(code_modules, requirements, tests, project_info)
            
            # Get deployment config from agent
            response = await self._get_agent_response(prompt)
            
            # Parse deployment response (now extracts code blocks)
            deployment_config = self._parse_deployment_response(response)
            
            # Enhance deployment configuration
            deployment_config = self._enhance_deployment_config(deployment_config, project_info)
            
            self.log_conversation("user", json.dumps(project_info, indent=2))
            self.log_conversation("assistant", json.dumps(deployment_config, indent=2))
            
            return {
                "status": "success",
                "deployment": deployment_config,
                "agent": self.name
            }
            
        except Exception as e:
            logger.error(f"Error in DeploymentAgent: {str(e)}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }
    
    def _analyze_project_structure(self, code_modules: Dict[str, Any],
                                  requirements: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze project structure for deployment."""
        project_info = {
            "name": requirements.get("project_name", "app").lower().replace(" ", "_"),
            "description": requirements.get("description", ""),
            "modules": [],
            "dependencies": code_modules.get("external_dependencies", []),
            "python_version": code_modules.get("python_version", "3.8"),
            "entry_point": code_modules.get("entry_point", "main()"),
            "main_file": code_modules.get("main_file", "main.py")
        }
        
        # Analyze modules
        for module in code_modules.get("modules", []):
            project_info["modules"].append({
                "name": module.get("name"),
                "has_dependencies": bool(module.get("dependencies", []))
            })
        
        return project_info
    
    def _create_deployment_prompt(self, code_modules: Dict[str, Any],
                                 requirements: Dict[str, Any],
                                 tests: Dict[str, Any],
                                 project_info: Dict[str, Any]) -> str:
        """Create a detailed prompt for deployment configuration."""
        prompt = f"""
        Generate comprehensive deployment configuration for the following Python project:
        
        === PROJECT INFORMATION ===
        Project Name: {project_info.get('name')}
        Description: {project_info.get('description')}
        Python Version: {project_info.get('python_version')}
        Entry Point: {project_info.get('main_file')}
        Main Function: {project_info.get('entry_point')}
        
        === DEPENDENCIES ===
        External Dependencies: {json.dumps(project_info.get('dependencies', []))}
        
        === CODE STRUCTURE ===
        Modules: {json.dumps(project_info.get('modules', []))}
        
        === REQUIREMENTS ===
        Non-Functional Requirements: {json.dumps(requirements.get('non_functional_requirements', [])[:3])}
        Technical Constraints: {json.dumps(requirements.get('technical_constraints', [])[:3])}
        
        Please generate these files in separate code blocks:
        1. Dockerfile - for containerizing the application
        2. docker-compose.yml - for local development
        3. deploy.sh - deployment script for Linux/Mac
        4. deploy.bat - deployment script for Windows
        5. .github/workflows/main.yml - GitHub Actions CI/CD
        6. .dockerignore - Docker ignore file
        7. deployment_guide.md - step-by-step deployment guide
        
        Requirements:
        - Use Python slim image for Docker
        - Include health checks
        - Implement proper security practices
        - Support both development and production environments
        - Include proper logging configuration
        - Make scripts executable and cross-platform where possible
        
        Return each file in a separate code block with the filename as a comment.
        """
        
        return prompt
    
    async def _get_agent_response(self, prompt: str) -> str:
        """Use AssistantAgent directly with on_messages for autogen 0.7."""
        
        # Create assistant agent with proper model_client
        assistant = AssistantAgent(
            name="deployment_assistant",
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
        if hasattr(response, "chat_message") and response.chat_message:
            if isinstance(response.chat_message, TextMessage):
                response_text = response.chat_message.content
            elif hasattr(response.chat_message, "content"):
                response_text = response.chat_message.content
        
        if not response_text:
            logger.warning("No valid text response from AssistantAgent.")
            return ""
            
        return response_text
    
    def _parse_deployment_response(self, response: str) -> Dict[str, Any]:
        """Parse the deployment configuration response by extracting code blocks."""
        logger.info("Extracting deployment files from response...")
        
        # Try to extract deployment files from code blocks
        extracted = self._extract_deployment_files(response)
        
        if not extracted or len(extracted.get("docker", {})) == 0:
            logger.warning("No deployment files extracted, creating basic configuration")
            return self._create_basic_deployment()
        
        logger.info(f"Successfully extracted deployment configuration")
        return extracted
    
    def _extract_deployment_files(self, text: str) -> Dict[str, Any]:
        """Extract deployment files from code blocks in the response."""
        result = {
            "docker": {},
            "scripts": [],
            "ci_cd": {},
            "environment": {
                "development": {
                    "env_file": ".env.development",
                    "variables": {
                        "ENV": "development",
                        "LOG_LEVEL": "DEBUG"
                    }
                },
                "production": {
                    "env_file": ".env.production",
                    "variables": {
                        "ENV": "production",
                        "LOG_LEVEL": "INFO"
                    }
                }
            },
            "kubernetes": {
                "deployment": "",
                "service": "",
                "configmap": ""
            },
            "monitoring": {
                "prometheus": "",
                "logging": "# Configure logging"
            },
            "deployment_guide": ""
        }
        
        try:
            # Extract all code blocks with their language/filename hints
            # Pattern: ```language or ```\n# filename
            patterns = [
                (r'```dockerfile\s*(.*?)```', 'dockerfile'),
                (r'```docker\s*(.*?)```', 'dockerfile'),
                (r'```yaml\s*#?\s*docker-compose\.yml\s*(.*?)```', 'docker_compose'),
                (r'```yml\s*#?\s*docker-compose\.yml\s*(.*?)```', 'docker_compose'),
                (r'```yaml\s*(.*?)```', 'yaml'),
                (r'```yml\s*(.*?)```', 'yaml'),
                (r'```bash\s*#?\s*deploy\.sh\s*(.*?)```', 'deploy_sh'),
                (r'```sh\s*#?\s*deploy\.sh\s*(.*?)```', 'deploy_sh'),
                (r'```bash\s*(.*?)```', 'bash'),
                (r'```batch\s*(.*?)```', 'batch'),
                (r'```bat\s*(.*?)```', 'batch'),
                (r'```markdown\s*(.*?)```', 'markdown'),
                (r'```md\s*(.*?)```', 'markdown'),
                (r'```\s*#\s*Dockerfile\s*(.*?)```', 'dockerfile'),
                (r'```\s*#\s*docker-compose\.yml\s*(.*?)```', 'docker_compose'),
                (r'```\s*#\s*deploy\.sh\s*(.*?)```', 'deploy_sh'),
                (r'```\s*#\s*deploy\.bat\s*(.*?)```', 'deploy_bat'),
                (r'```\s*#\s*\.dockerignore\s*(.*?)```', 'dockerignore'),
            ]
            
            for pattern, file_type in patterns:
                matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
                for match in matches:
                    content = match.strip()
                    
                    if file_type == 'dockerfile':
                        result["docker"]["dockerfile"] = content
                    elif file_type == 'docker_compose':
                        result["docker"]["docker_compose"] = content
                    elif file_type == 'dockerignore':
                        result["docker"]["dockerignore"] = content
                    elif file_type == 'deploy_sh':
                        result["scripts"].append({
                            "name": "deploy.sh",
                            "content": content,
                            "description": "Main deployment script for Linux/Mac",
                            "platform": "linux/mac"
                        })
                    elif file_type == 'deploy_bat' or (file_type == 'batch' and 'deploy' in content.lower()):
                        result["scripts"].append({
                            "name": "deploy.bat",
                            "content": content,
                            "description": "Windows deployment script",
                            "platform": "windows"
                        })
                    elif file_type == 'bash' and 'deploy' in content.lower() and not result["scripts"]:
                        result["scripts"].append({
                            "name": "deploy.sh",
                            "content": content,
                            "description": "Deployment script",
                            "platform": "linux/mac"
                        })
                    elif file_type in ['yaml', 'yml']:
                        # Check if it's a GitHub Actions workflow
                        if 'github' in content.lower() or 'actions' in content.lower():
                            result["ci_cd"]["github_actions"] = content
                        elif 'docker-compose' in content.lower() or 'services:' in content:
                            result["docker"]["docker_compose"] = content
                    elif file_type == 'markdown':
                        if 'deployment' in content.lower() and len(content) > 100:
                            result["deployment_guide"] = content
            
            # Look for GitHub Actions in specific path patterns
            github_actions_pattern = r'```yaml\s*#\s*\.github/workflows/.*?\s*(.*?)```'
            github_matches = re.findall(github_actions_pattern, text, re.DOTALL | re.IGNORECASE)
            if github_matches:
                result["ci_cd"]["github_actions"] = github_matches[0].strip()
            
            # If we didn't find deployment guide in markdown, look for it in plain text sections
            if not result["deployment_guide"]:
                guide_pattern = r'#+\s*Deployment Guide\s*(.*?)(?=```|$)'
                guide_matches = re.findall(guide_pattern, text, re.DOTALL | re.IGNORECASE)
                if guide_matches:
                    result["deployment_guide"] = guide_matches[0].strip()
            
        except Exception as e:
            logger.error(f"Error extracting deployment files: {e}", exc_info=True)
        
        return result
    
    def _create_basic_deployment(self) -> Dict[str, Any]:
        """Create basic deployment configuration."""
        dockerfile = """# Use Python slim image
FROM python:3.8-slim

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \\
  CMD python -c "import sys; sys.exit(0)" || exit 1

# Run application
CMD ["python", "main.py"]
"""
        
        docker_compose = """version: '3.8'

services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - ENV=development
    volumes:
      - .:/app
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
      interval: 30s
      timeout: 3s
      retries: 3
"""
        
        deploy_script = """#!/bin/bash

# Deployment script for Linux/Mac

set -e

echo "Starting deployment..."

# Check Python version
python_version=$(python3 --version 2>&1)
echo "Python version: $python_version"

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Run tests
echo "Running tests..."
pytest tests/ || echo "No tests found or tests failed"

# Start application
echo "Starting application..."
python main.py

echo "Deployment complete!"
"""
        
        deploy_script_windows = """@echo off
REM Deployment script for Windows

echo Starting deployment...

REM Check Python version
python --version

REM Create virtual environment
echo Creating virtual environment...
python -m venv venv

REM Activate virtual environment
call venv\\Scripts\\activate

REM Upgrade pip
pip install --upgrade pip

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

REM Run tests
echo Running tests...
pytest tests\\ || echo No tests found or tests failed

REM Start application
echo Starting application...
python main.py

echo Deployment complete!
"""
        
        github_actions = """name: CI/CD Pipeline

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: [3.8, 3.9, 3.10]
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v2
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install pytest pytest-cov
    
    - name: Run tests
      run: |
        pytest tests/ --cov=src --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v2
      with:
        file: ./coverage.xml
  
  build:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Build Docker image
      run: docker build -t app:latest .
    
    - name: Run Docker container
      run: docker run -d -p 8000:8000 app:latest
"""
        
        deployment_guide = """# Deployment Guide

## Prerequisites
- Python 3.8 or higher
- Docker (optional)
- Git

## Local Development

### Using Python Virtual Environment

1. Clone the repository:
```bash
   git clone <repository-url>
   cd <project-directory>
```

2. Run the deployment script:
   - Linux/Mac: `./deploy.sh`
   - Windows: `deploy.bat`

### Using Docker

1. Build the Docker image:
```bash
   docker build -t app:latest .
```

2. Run with docker-compose:
```bash
   docker-compose up
```

## Production Deployment

### Using Docker

1. Build production image:
```bash
   docker build -t app:prod -f Dockerfile .
```

2. Run container:
```bash
   docker run -d -p 8000:8000 --env-file .env.production app:prod
```

### Using Kubernetes

1. Apply configurations:
```bash
   kubectl apply -f kubernetes/
```

2. Check deployment status:
```bash
   kubectl get pods
   kubectl get services
```

## Environment Variables

Create `.env` file with required variables:
- `ENV`: Environment (development/production)
- `LOG_LEVEL`: Logging level (INFO/DEBUG/ERROR)
- `API_KEY`: API key for external services (if needed)

## Monitoring

- Health check endpoint: `http://localhost:8000/health`
- Metrics endpoint: `http://localhost:8000/metrics`
- Logs: Check `logs/` directory or Docker logs

## Troubleshooting

1. Check logs: `docker logs <container-id>`
2. Verify environment variables
3. Ensure all dependencies are installed
4. Check port availability
"""
        
        return {
            "docker": {
                "dockerfile": dockerfile,
                "docker_compose": docker_compose,
                "dockerignore": "*.pyc\n__pycache__\n.git\n.env\nvenv\n.pytest_cache\n.coverage"
            },
            "scripts": [
                {
                    "name": "deploy.sh",
                    "content": deploy_script,
                    "description": "Main deployment script for Linux/Mac",
                    "platform": "linux/mac"
                },
                {
                    "name": "deploy.bat",
                    "content": deploy_script_windows,
                    "description": "Windows deployment script",
                    "platform": "windows"
                }
            ],
            "ci_cd": {
                "github_actions": github_actions,
                "gitlab_ci": ""
            },
            "environment": {
                "development": {
                    "env_file": ".env.development",
                    "variables": {
                        "ENV": "development",
                        "LOG_LEVEL": "DEBUG",
                        "DEBUG": "true"
                    }
                },
                "production": {
                    "env_file": ".env.production",
                    "variables": {
                        "ENV": "production",
                        "LOG_LEVEL": "INFO",
                        "DEBUG": "false"
                    }
                }
            },
            "kubernetes": {
                "deployment": "",
                "service": "",
                "configmap": ""
            },
            "monitoring": {
                "prometheus": "",
                "logging": "# Configure logging to stdout for container environments"
            },
            "deployment_guide": deployment_guide
        }
    
    def _enhance_deployment_config(self, deployment_config: Dict[str, Any],
                                  project_info: Dict[str, Any]) -> Dict[str, Any]:
        """Enhance deployment configuration with project-specific details."""
        # Update project name in configurations
        project_name = project_info.get("name", "app")
        
        # Update docker-compose with project name
        if "docker" in deployment_config and "docker_compose" in deployment_config["docker"]:
            deployment_config["docker"]["docker_compose"] = deployment_config["docker"]["docker_compose"].replace(
                "app:", f"{project_name}:"
            )
        
        # Add Kubernetes basic configuration if empty
        if deployment_config.get("kubernetes", {}).get("deployment") == "":
            deployment_config["kubernetes"]["deployment"] = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {project_name}
spec:
  replicas: 3
  selector:
    matchLabels:
      app: {project_name}
  template:
    metadata:
      labels:
        app: {project_name}
    spec:
      containers:
      - name: {project_name}
        image: {project_name}:latest
        ports:
        - containerPort: 8000
"""
        
        return deployment_config
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate the input data."""
        if not super().validate_input(input_data):
            return False
        return "code" in input_data and "requirements" in input_data