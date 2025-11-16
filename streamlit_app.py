"""Streamlit UI for the Multi-Agent Framework (Async Version)."""

import streamlit as st
import json
import asyncio
from datetime import datetime
from pathlib import Path
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.orchestrator import MultiAgentOrchestrator
from src.config import framework_config, logger


# Page configuration
st.set_page_config(
    page_title="Multi-Agent Coding Framework",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .stAlert {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 10px;
        margin: 10px 0;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 5px;
        padding: 10px;
        margin: 10px 0;
    }
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        border-radius: 5px;
        padding: 10px;
        margin: 10px 0;
    }
    .agent-card {
        background-color: #ffffff;
        border: 1px solid #dee2e6;
        border-radius: 5px;
        padding: 15px;
        margin: 10px 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'orchestrator' not in st.session_state:
    st.session_state.orchestrator = MultiAgentOrchestrator()
    st.session_state.workflow_result = None
    st.session_state.processing = False
    st.session_state.history = []


async def process_requirement_async(orchestrator, requirement_text):
    """Async wrapper for processing requirements."""
    return await orchestrator.process_requirement(requirement_text)


def run_async_workflow(requirement_text):
    """Run async workflow in Streamlit."""
    try:
        # Get or create event loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        # Run the async function
        result = loop.run_until_complete(
            process_requirement_async(st.session_state.orchestrator, requirement_text)
        )
        return result
    except Exception as e:
        logger.error(f"Error running async workflow: {e}")
        raise


def main():
    """Main Streamlit application."""
    
    # Title and description
    st.title("🤖 Multi-Agent Coding Framework")
    st.markdown("""
    Welcome to the Multi-Agent Coding Framework! This system uses specialized AI agents to:
    - 📋 Analyze requirements
    - 💻 Generate code
    - 🔍 Review code quality
    - 📚 Create documentation
    - 🧪 Generate test cases
    - 🚀 Configure deployment
    """)
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Display current configuration
        st.subheader("Framework Settings")
        st.info(f"""
        **LLM Model:** {framework_config.llm_config.model}
        **Max Iterations:** {framework_config.max_iterations}
        **Temperature:** {framework_config.llm_config.temperature}
        **Max Tokens:** {framework_config.llm_config.max_tokens}
        """)
        
        # Workflow history
        st.subheader("📜 Workflow History")
        if st.session_state.history:
            for i, item in enumerate(reversed(st.session_state.history[-5:])):
                with st.expander(f"Workflow {len(st.session_state.history) - i}"):
                    st.write(f"**Project:** {item.get('project_name', 'Unknown')}")
                    st.write(f"**Status:** {item.get('status', 'Unknown')}")
                    st.write(f"**Time:** {item.get('timestamp', 'Unknown')}")
                    st.write(f"**Score:** {item.get('score', 'N/A')}")
        else:
            st.info("No workflows executed yet")
        
        # Clear history button
        if st.button("🗑️ Clear History"):
            st.session_state.history = []
            st.success("History cleared!")
    
    # Main content area
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.header("📝 Enter Your Requirements")
        
        # Requirement input
        requirement_text = st.text_area(
            "Describe your software requirements in natural language:",
            height=200,
            placeholder="""Example:
Create a Python REST API for a task management system with:
- CRUD operations for tasks
- User authentication
- Data validation
- Error handling
- RESTful endpoints"""
        )
        
        # Process button
        col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 3])
        with col_btn1:
            process_button = st.button(
                "🚀 Process Requirements",
                type="primary",
                disabled=st.session_state.processing or not requirement_text
            )
        with col_btn2:
            reset_button = st.button(
                "🔄 Reset Workflow",
                disabled=st.session_state.processing
            )
    
    with col2:
        st.header("🎯 Agent Status")
        
        # Display agent statuses
        agents = [
            ("📋 Requirement Analysis", "requirement"),
            ("💻 Code Generation", "code"),
            ("🔍 Code Review", "review"),
            ("📚 Documentation", "documentation"),
            ("🧪 Test Generation", "tests"),
            ("🚀 Deployment Config", "deployment")
        ]
        
        for agent_name, agent_key in agents:
            if st.session_state.workflow_result:
                # Check if this agent's output exists
                agent_output = getattr(st.session_state.workflow_result, agent_key, None)
                if agent_output:
                    st.success(f"✅ {agent_name}")
                elif st.session_state.workflow_result.status == "in_progress":
                    st.info(f"⏳ {agent_name}")
                else:
                    st.warning(f"⏹️ {agent_name}")
            else:
                st.info(f"⏹️ {agent_name}")
    
    # Process workflow
    if process_button and requirement_text:
        st.session_state.processing = True
        
        # Create a placeholder for progress updates
        progress_placeholder = st.empty()
        
        with st.spinner("Processing your requirements..."):
            try:
                # Process the requirement (async)
                with progress_placeholder.container():
                    st.info("🚀 Starting async workflow...")
                    
                    # Run the async orchestrator
                    result = run_async_workflow(requirement_text)
                    st.session_state.workflow_result = result
                    
                    # Add to history
                    history_item = {
                        "project_name": result.requirements.get("project_name", "Unknown") if result.requirements else "Unknown",
                        "status": result.status,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "score": result.review.get("score", 0) if result.review else 0
                    }
                    st.session_state.history.append(history_item)
                    
                    if result.status == "completed":
                        st.success("✅ Workflow completed successfully!")
                    else:
                        st.error(f"❌ Workflow failed: {result.error}")
                    
            except Exception as e:
                st.error(f"Error: {str(e)}")
                logger.exception("Workflow error")
            finally:
                st.session_state.processing = False
    
    # Reset workflow
    if reset_button:
        st.session_state.orchestrator = MultiAgentOrchestrator()
        st.session_state.workflow_result = None
        st.success("Workflow reset successfully!")
    
    # Display results
    if st.session_state.workflow_result:
        st.header("📊 Workflow Results")
        
        result = st.session_state.workflow_result
        
        # Summary metrics
        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        with col_m1:
            st.metric("Status", result.status.upper())
        with col_m2:
            st.metric("Iterations", result.iterations)
        with col_m3:
            if result.review:
                st.metric("Review Score", f"{result.review.get('score', 0)}/100")
        with col_m4:
            if result.code:
                st.metric("Modules", len(result.code.get("modules", [])))
        
        # Detailed results in tabs
        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
            "📋 Requirements",
            "💻 Generated Code",
            "🔍 Code Review",
            "📚 Documentation",
            "🧪 Test Cases",
            "🚀 Deployment"
        ])
        
        with tab1:
            if result.requirements:
                st.subheader("Structured Requirements")
                
                # Project info
                st.write(f"**Project Name:** {result.requirements.get('project_name', 'Unknown')}")
                st.write(f"**Description:** {result.requirements.get('description', '')}")
                
                # Functional requirements
                with st.expander("Functional Requirements"):
                    for req in result.requirements.get("functional_requirements", []):
                        st.write(f"**{req.get('id', '')}** ({req.get('priority', 'medium')}): {req.get('description', '')}")
                        if req.get('acceptance_criteria'):
                            st.write("Acceptance Criteria:")
                            for criteria in req['acceptance_criteria']:
                                st.write(f"  - {criteria}")
                
                # Non-functional requirements
                with st.expander("Non-Functional Requirements"):
                    for req in result.requirements.get("non_functional_requirements", []):
                        st.write(f"**{req.get('id', '')}** ({req.get('category', '')}): {req.get('description', '')}")
                        if req.get('metrics'):
                            st.write(f"Metrics: {req['metrics']}")
                
                # Technical constraints
                if result.requirements.get("technical_constraints"):
                    with st.expander("Technical Constraints"):
                        for constraint in result.requirements["technical_constraints"]:
                            st.write(f"- {constraint}")
            else:
                st.info("No requirements analyzed yet")
        
        with tab2:
            if result.code:
                st.subheader("Generated Code Modules")
                
                for module in result.code.get("modules", []):
                    with st.expander(f"📄 {module.get('name', 'module.py')}"):
                        st.write(f"**Description:** {module.get('description', '')}")
                        st.code(module.get("code", ""), language="python")
                
                # External dependencies
                if result.code.get("external_dependencies"):
                    st.subheader("External Dependencies")
                    st.code("\n".join(result.code["external_dependencies"]), language="text")
            else:
                st.info("No code generated yet")
        
        with tab3:
            if result.review:
                st.subheader("Code Review Results")
                
                # Review summary
                col_r1, col_r2 = st.columns(2)
                with col_r1:
                    st.write(f"**Review Status:** {result.review.get('review_status', 'Unknown')}")
                    st.write(f"**Score:** {result.review.get('score', 0)}/100")
                with col_r2:
                    if result.review.get('compliance'):
                        st.write(f"**Requirements Met:** {result.review['compliance'].get('requirements_met', False)}")
                
                # Issues
                if result.review.get("issues"):
                    st.subheader("Issues Found")
                    for issue in result.review["issues"]:
                        severity = issue.get("severity", "unknown")
                        if severity == "critical":
                            st.error(f"🔴 **{issue.get('category', 'Issue')}** ({issue.get('file', '')}, Line {issue.get('line', 'N/A')}): {issue.get('description', '')}")
                        elif severity == "high":
                            st.warning(f"🟠 **{issue.get('category', 'Issue')}** ({issue.get('file', '')}, Line {issue.get('line', 'N/A')}): {issue.get('description', '')}")
                        else:
                            st.info(f"🟡 **{issue.get('category', 'Issue')}** ({issue.get('file', '')}, Line {issue.get('line', 'N/A')}): {issue.get('description', '')}")
                        
                        if issue.get("suggestion"):
                            st.write(f"   💡 Suggestion: {issue['suggestion']}")
                
                # Improvements
                if result.review.get("improvements"):
                    st.subheader("Suggested Improvements")
                    for improvement in result.review["improvements"]:
                        st.write(f"- **{improvement.get('category', 'Improvement')}:** {improvement.get('description', '')}")
                
                # Positive aspects
                if result.review.get("positive_aspects"):
                    st.subheader("Positive Aspects")
                    for aspect in result.review["positive_aspects"]:
                        st.success(f"✅ {aspect}")
            else:
                st.info("No code review performed yet")
        
        with tab4:
            if result.documentation:
                st.subheader("Generated Documentation")
                
                # README
                if result.documentation.get("readme"):
                    with st.expander("README.md"):
                        st.markdown(result.documentation["readme"].get("content", ""))
                
                # User Guide
                if result.documentation.get("user_guide"):
                    with st.expander("User Guide"):
                        st.write(result.documentation["user_guide"].get("content", ""))
                
                # Developer Guide
                if result.documentation.get("developer_guide"):
                    with st.expander("Developer Guide"):
                        st.write(result.documentation["developer_guide"].get("content", ""))
                
                # Changelog
                if result.documentation.get("changelog"):
                    with st.expander("Changelog"):
                        changelog = result.documentation["changelog"]
                        st.write(f"**Version:** {changelog.get('version', 'Unknown')}")
                        st.write(f"**Date:** {changelog.get('date', 'Unknown')}")
                        st.write("**Changes:**")
                        for change in changelog.get("changes", []):
                            st.write(f"- {change}")
            else:
                st.info("No documentation generated yet")
        
        with tab5:
            if result.tests:
                st.subheader("Generated Test Cases")
                
                # Test modules
                for test_module in result.tests.get("test_modules", []):
                    with st.expander(f"🧪 {test_module.get('name', 'test.py')} ({test_module.get('test_count', 0)} tests)"):
                        st.write(f"**Description:** {test_module.get('description', '')}")
                        st.write(f"**Coverage Target:** {test_module.get('coverage_target', 'N/A')}")
                        st.code(test_module.get("code", ""), language="python")
                
                # Test fixtures
                if result.tests.get("test_fixtures"):
                    with st.expander("Test Fixtures (conftest.py)"):
                        st.code(result.tests["test_fixtures"].get("code", ""), language="python")
                
                # Test plan
                if result.tests.get("test_plan"):
                    st.subheader("Test Plan")
                    plan = result.tests["test_plan"]
                    col_t1, col_t2 = st.columns(2)
                    with col_t1:
                        st.write(f"**Coverage Goal:** {plan.get('coverage_goal', 0)}%")
                        if plan.get('estimated_coverage'):
                            st.write(f"**Estimated Coverage:** {plan['estimated_coverage']}%")
                    with col_t2:
                        st.write(f"**Unit Tests:** {len(plan.get('unit_tests', []))}")
                        st.write(f"**Integration Tests:** {len(plan.get('integration_tests', []))}")
                
                # Test commands
                if result.tests.get("test_commands"):
                    st.subheader("Test Commands")
                    for cmd in result.tests["test_commands"]:
                        st.code(cmd, language="bash")
            else:
                st.info("No test cases generated yet")
        
        with tab6:
            if result.deployment:
                st.subheader("Deployment Configuration")
                
                # Docker configuration
                if result.deployment.get("docker"):
                    st.subheader("🐳 Docker Configuration")
                    docker = result.deployment["docker"]
                    
                    if docker.get("dockerfile"):
                        with st.expander("Dockerfile"):
                            st.code(docker["dockerfile"], language="dockerfile")
                    
                    if docker.get("docker_compose"):
                        with st.expander("docker-compose.yml"):
                            st.code(docker["docker_compose"], language="yaml")
                    
                    if docker.get("dockerignore"):
                        with st.expander(".dockerignore"):
                            st.code(docker["dockerignore"], language="text")
                
                # Deployment scripts
                if result.deployment.get("scripts"):
                    st.subheader("📜 Deployment Scripts")
                    for script in result.deployment["scripts"]:
                        with st.expander(f"{script.get('name', 'script')} ({script.get('platform', 'unknown')})"):
                            st.write(f"**Description:** {script.get('description', '')}")
                            lang = "bash" if script["name"].endswith(".sh") else "batch"
                            st.code(script.get("content", ""), language=lang)
                
                # CI/CD
                if result.deployment.get("ci_cd"):
                    st.subheader("🔄 CI/CD Configuration")
                    ci_cd = result.deployment["ci_cd"]
                    
                    if ci_cd.get("github_actions"):
                        with st.expander("GitHub Actions"):
                            st.code(ci_cd["github_actions"], language="yaml")
                
                # Deployment guide
                if result.deployment.get("deployment_guide"):
                    with st.expander("📖 Deployment Guide"):
                        st.markdown(result.deployment["deployment_guide"])
            else:
                st.info("No deployment configuration generated yet")
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style='text-align: center; color: #666;'>
        Multi-Agent Coding Framework | Built with AutoGen and Streamlit | 
        <a href='https://github.com/your-repo' target='_blank'>GitHub</a>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()