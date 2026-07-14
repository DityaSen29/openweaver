import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, START, END

from app.agents.state import AgentState
from app.agents.planner import run_planner
from app.agents.retriever import run_retriever
from app.agents.engineer import run_engineer
from app.agents.reviewer import run_reviewer
from app.agents.tester import run_tester
from app.agents.pr_architect import run_pr_architect

# Setup logger
logger = logging.getLogger(__name__)

# Define router functions for conditional transitions

def route_reviewer(state: AgentState) -> str:
    """
    Routes from the Reviewer node:
    - If resolved: proceeds to the Tester node.
    - If unresolved and iteration limit (3) reached: stops execution (END).
    - Otherwise: routes back to the Engineer node for self-correction.
    """
    is_resolved = state.get("is_resolved", False)
    iteration_count = state.get("iteration_count", 0)

    if is_resolved:
        logger.info("Reviewer: Patch approved. Routing to Tester node.")
        return "tester"
    
    if iteration_count >= 3:
        logger.warning(f"Reviewer: Patch rejected. Iteration limit ({iteration_count}) reached. Ending pipeline.")
        return END
    
    logger.info(f"Reviewer: Patch rejected (Iteration {iteration_count}). Routing back to Engineer node.")
    return "engineer"

def route_tester(state: AgentState) -> str:
    """
    Routes from the Tester node:
    - If tests passed: proceeds to the Git & PR Architect node.
    - If tests failed and iteration limit (3) reached: stops execution (END).
    - Otherwise: routes back to the Engineer node with tracebacks/failures.
    """
    tests_passed = state.get("tests_passed", False)
    iteration_count = state.get("iteration_count", 0)

    if tests_passed:
        logger.info("Tester: All test assertions and scans passed! Routing to PR Architect node.")
        return "pr_architect"
    
    if iteration_count >= 3:
        logger.warning(f"Tester: Tests failed. Iteration limit ({iteration_count}) reached. Ending pipeline.")
        return END
    
    logger.info(f"Tester: Tests failed (Iteration {iteration_count}). Routing back to Engineer node.")
    return "engineer"

# Build the Graph
builder = StateGraph(AgentState)

# Add nodes
builder.add_node("planner", run_planner)
builder.add_node("retriever", run_retriever)
builder.add_node("engineer", run_engineer)
builder.add_node("reviewer", run_reviewer)
builder.add_node("tester", run_tester)
builder.add_node("pr_architect", run_pr_architect)

# Define linear transitions
builder.add_edge(START, "planner")
builder.add_edge("planner", "retriever")
builder.add_edge("retriever", "engineer")
builder.add_edge("engineer", "reviewer")

# Define conditional transitions with routing maps
builder.add_conditional_edges(
    "reviewer",
    route_reviewer,
    {
        "tester": "tester",
        "engineer": "engineer",
        END: END
    }
)

builder.add_conditional_edges(
    "tester",
    route_tester,
    {
        "pr_architect": "pr_architect",
        "engineer": "engineer",
        END: END
    }
)

# Linear edge from PR Architect to END
builder.add_edge("pr_architect", END)

# Compile the Graph
openweaver_graph = builder.compile()

# Async Wrapper Function
async def execute_openweaver_pipeline(
    issue_url: str,
    issue_title: str,
    issue_body: str,
    github_token: str = None,
    gemini_api_key: str = None
) -> Dict[str, Any]:
    """
    Entry point to run the entire OpenWeaver swarm workflow asynchronously.
    Uses ainvoke() for native async execution since the graph contains async nodes
    (run_retriever is async def).
    """
    initial_state: AgentState = {
        "messages": [],
        "issue_url": issue_url,
        "issue_title": issue_title,
        "issue_body": issue_body,
        "github_token": github_token or "",
        "gemini_api_key": gemini_api_key or "",
        "plan": [],
        "relevant_chunks": [],
        "current_patch": "",
        "review_feedback": "",
        "iteration_count": 0,
        "is_resolved": False,
        "test_results": "",
        "tests_passed": False,
        "pr_url": ""
    }

    logger.info(f"Starting OpenWeaver workflow for issue: {issue_url}")

    final_state = await openweaver_graph.ainvoke(initial_state)

    logger.info("OpenWeaver workflow execution complete.")

    return {
        "pr_url": final_state.get("pr_url"),
        "is_resolved": final_state.get("is_resolved"),
        "tests_passed": final_state.get("tests_passed"),
        "iteration_count": final_state.get("iteration_count"),
        "test_results": final_state.get("test_results")
    }
