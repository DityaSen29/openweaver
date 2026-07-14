"""
Test suite for the Reviewer Agent node.
Covers patch approval/rejection and edge cases with mocked LLM service.
"""
import json
import pytest
from unittest.mock import MagicMock, patch
from app.agents.reviewer import run_reviewer
from app.agents.state import AgentState

def _base_state(**overrides) -> AgentState:
    state = {
        "messages": [],
        "issue_url": "https://github.com/test-user/reviewer-test-repo",
        "issue_title": "Bug: Integer division throws ZeroDivisionError in average utility",
        "issue_body": "When calculating the average of an empty list, the calculate_average function crashes because count is zero.",
        "plan": [
            "Locate check inside calculate_average function.",
            "Verify count or check if list is empty.",
            "If empty, return 0.0 instead of dividing by zero."
        ],
        "relevant_chunks": [],
        "current_patch": "",
        "review_feedback": "",
        "iteration_count": 0,
        "is_resolved": False,
        "gemini_api_key": "",
    }
    state.update(overrides)
    return state

def _mock_llm_context(is_approved=True, feedback="Looks good"):
    """Returns patchers that mock both the LLM and the prompt template so the
    chain.invoke() returns a ReviewResult-like object."""
    mock_review = MagicMock()
    mock_review.is_approved = is_approved
    mock_review.feedback = feedback

    # Patch the LLM class
    patcher_llm = patch("app.agents.reviewer.ChatGoogleGenerativeAI")
    mock_chat_class = patcher_llm.start()
    mock_llm_instance = MagicMock()
    mock_chat_class.return_value = mock_llm_instance

    # Create mock chain whose invoke returns our ReviewResult mock
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = mock_review

    # Patch ChatPromptTemplate.from_messages to return a mock prompt
    # whose __or__ returns our controlled chain
    patcher_prompt = patch("app.agents.reviewer.ChatPromptTemplate")
    mock_prompt_class = patcher_prompt.start()
    mock_prompt_instance = MagicMock()
    mock_prompt_class.from_messages.return_value = mock_prompt_instance
    mock_prompt_instance.__or__ = MagicMock(return_value=mock_chain)

    mock_structured_llm = MagicMock()
    mock_llm_instance.with_structured_output.return_value = mock_structured_llm

    class _CombinedPatcher:
        def stop(self):
            patcher_llm.stop()
            patcher_prompt.stop()

    return _CombinedPatcher()

class TestReviewerIntegration:
    """Mocked integration tests for the Reviewer node."""

    def test_broken_patch_rejected(self):
        bad_patch = json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    return total / count  # Broken: does not handle count == 0"
        })
        state = _base_state(current_patch=bad_patch)
        patcher = _mock_llm_context(is_approved=False, feedback="Does not handle count == 0")
        try:
            result = run_reviewer(state)
            assert result["is_resolved"] is False
            assert "count == 0" in result["review_feedback"]
        finally:
            patcher.stop()

    def test_clean_patch_approved(self):
        clean_patch = json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    if count == 0:\n        return 0.0\n    return total / count"
        })
        state = _base_state(current_patch=clean_patch)
        patcher = _mock_llm_context(is_approved=True, feedback="Approved")
        try:
            result = run_reviewer(state)
            assert result["is_resolved"] is True
        finally:
            patcher.stop()

class TestReviewerEdgeCases:
    """Edge cases that are fully mocked to avoid LLM calls."""

    def test_empty_patch_does_not_crash(self):
        """Empty patch string should not cause an unhandled exception."""
        state = _base_state(current_patch="")
        patcher = _mock_llm_context(is_approved=False, feedback="Empty patch")
        try:
            result = run_reviewer(state)
            assert result["is_resolved"] is False
            assert "review_feedback" in result
        finally:
            patcher.stop()

    def test_malformed_patch_json_handled(self):
        """Non-JSON patch should be passed to the LLM as-is."""
        state = _base_state(current_patch="this is not json")
        patcher = _mock_llm_context(is_approved=True)
        try:
            result = run_reviewer(state)
            assert result["is_resolved"] is True
        finally:
            patcher.stop()

    def test_returns_correct_keys(self):
        """Verify the returned dict contains exactly the expected state update keys."""
        clean_patch = json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    if not numbers:\n        return 0.0\n    return sum(numbers) / len(numbers)"
        })
        state = _base_state(current_patch=clean_patch)
        patcher = _mock_llm_context(is_approved=True, feedback="Approved")
        try:
            result = run_reviewer(state)
            assert "review_feedback" in result
            assert "is_resolved" in result
            assert result["is_resolved"] is True
            assert result["review_feedback"] == "Approved"
        finally:
            patcher.stop()
