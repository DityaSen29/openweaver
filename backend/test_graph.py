"""
Test suite for the LangGraph state machine and routing logic.
Covers graph compilation, node presence, reviewer routing, and tester routing.
"""
# pyrefly: ignore [missing-import]
import pytest
from app.agents.graph import openweaver_graph, route_reviewer, route_tester
from app.agents.state import AgentState


class TestGraphCompilation:
    """Verify the StateGraph compiles successfully and contains all expected nodes."""

    def test_graph_is_compiled(self):
        assert openweaver_graph is not None, "openweaver_graph failed to compile and is None"

    def test_all_agent_nodes_present(self):
        nodes = openweaver_graph.nodes
        expected_nodes = {"planner", "retriever", "engineer", "reviewer", "tester", "pr_architect"}
        for expected in expected_nodes:
            assert expected in nodes, f"Expected node '{expected}' missing from compiled graph"

    def test_ainvoke_compatibility(self):
        """The graph contains an async node (run_retriever), so ainvoke must be supported."""
        assert hasattr(openweaver_graph, "ainvoke"), "Compiled graph must support ainvoke for async node compatibility"


class TestReviewerRouting:
    """Verify conditional routing from the Reviewer node."""

    def test_resolved_routes_to_tester(self):
        state: AgentState = {"is_resolved": True, "iteration_count": 1, "messages": []}
        assert route_reviewer(state) == "tester"

    def test_unresolved_low_iteration_routes_to_engineer(self):
        state: AgentState = {"is_resolved": False, "iteration_count": 1, "messages": []}
        assert route_reviewer(state) == "engineer"

    def test_unresolved_at_limit_routes_to_end(self):
        state: AgentState = {"is_resolved": False, "iteration_count": 3, "messages": []}
        assert route_reviewer(state) == "__end__"

    def test_unresolved_above_limit_routes_to_end(self):
        state: AgentState = {"is_resolved": False, "iteration_count": 5, "messages": []}
        assert route_reviewer(state) == "__end__"

    def test_zero_iteration_unresolved_routes_to_engineer(self):
        """Edge case: iteration_count=0 with is_resolved=False should route to engineer, not END."""
        state: AgentState = {"is_resolved": False, "iteration_count": 0, "messages": []}
        assert route_reviewer(state) == "engineer"

    def test_defaults_when_keys_missing(self):
        """state.get defaults should handle missing keys gracefully."""
        state: AgentState = {"messages": []}
        assert route_reviewer(state) == "engineer"


class TestTesterRouting:
    """Verify conditional routing from the Tester node."""

    def test_passed_routes_to_pr_architect(self):
        state: AgentState = {"tests_passed": True, "iteration_count": 1, "messages": []}
        assert route_tester(state) == "pr_architect"

    def test_failed_low_iteration_routes_to_engineer(self):
        state: AgentState = {"tests_passed": False, "iteration_count": 1, "messages": []}
        assert route_tester(state) == "engineer"

    def test_failed_at_limit_routes_to_end(self):
        state: AgentState = {"tests_passed": False, "iteration_count": 3, "messages": []}
        assert route_tester(state) == "__end__"

    def test_failed_above_limit_routes_to_end(self):
        state: AgentState = {"tests_passed": False, "iteration_count": 5, "messages": []}
        assert route_tester(state) == "__end__"

    def test_zero_iteration_failed_routes_to_engineer(self):
        state: AgentState = {"tests_passed": False, "iteration_count": 0, "messages": []}
        assert route_tester(state) == "engineer"

    def test_defaults_when_keys_missing(self):
        state: AgentState = {"messages": []}
        assert route_tester(state) == "engineer"
