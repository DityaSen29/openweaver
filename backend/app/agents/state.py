from typing import List, Dict, Any, Optional
from langgraph.graph import MessagesState

class AgentState(MessagesState):
    """
    Shared state schema representing the state of the OpenWeaver issue-resolution swarm.
    All agents in the swarm read from and write to this state.
    """
    issue_url: str
    issue_title: str
    issue_body: str
    plan: List[str]
    relevant_chunks: List[Dict[str, Any]]
    current_patch: str
    review_feedback: str
    iteration_count: int
    is_resolved: bool
    test_results: str
    tests_passed: bool
    github_token: str
    pr_url: str
    gemini_api_key: Optional[str]

