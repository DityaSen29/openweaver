"""
Test suite for the Engineer Agent node.
Covers patch generation, iteration counting, and edge cases.
"""
import json
import pytest
from unittest.mock import MagicMock, patch
from app.agents.engineer import run_engineer
from app.agents.state import AgentState

def _base_state(**overrides) -> AgentState:
    state = {
        "messages": [],
        "issue_url": "https://github.com/test-user/engineer-test-repo",
        "issue_title": "Bug: Integer division throws ZeroDivisionError in average utility",
        "issue_body": "When calculating the average of an empty list, the calculate_average function crashes because count is zero.",
        "plan": [
            "Locate check inside calculate_average function.",
            "Verify count or check if list is empty.",
            "If empty, return 0.0 instead of dividing by zero."
        ],
        "relevant_chunks": [
            {
                "id": "chunk-1",
                "file_id": "file-1",
                "chunk_type": "function",
                "name": "calculate_average",
                "content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    return total / count",
                "start_line": 1,
                "end_line": 4,
                "score": 0.05,
                "file_path": "math_helper.py"
            }
        ],
        "current_patch": "",
        "review_feedback": "",
        "iteration_count": 0,
        "is_resolved": False,
        "gemini_api_key": "",
    }
    state.update(overrides)
    return state

def _mock_llm_context(file_path="math_helper.py", updated_content="def calculate_average(numbers):\n    pass"):
    """Returns patchers that mock both the LLM and the prompt template so the
    chain.invoke() returns a CodePatch-like object."""
    mock_patch = MagicMock()
    mock_patch.file_path = file_path
    mock_patch.updated_content = updated_content
    mock_patch.model_dump_json.return_value = json.dumps({
        "file_path": file_path,
        "updated_content": updated_content
    })

    # Patch the LLM class
    patcher_llm = patch("app.agents.engineer.ChatGoogleGenerativeAI")
    mock_chat_class = patcher_llm.start()
    mock_llm_instance = MagicMock()
    mock_chat_class.return_value = mock_llm_instance

    # Create mock chain whose invoke returns our CodePatch mock
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = mock_patch

    # Patch ChatPromptTemplate.from_messages to return a mock prompt
    # whose __or__ returns our controlled chain
    patcher_prompt = patch("app.agents.engineer.ChatPromptTemplate")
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

class TestEngineerIntegration:
    """Mocked integration tests for the Engineer node."""

    def test_generates_valid_patch_json(self):
        state = _base_state()
        patcher = _mock_llm_context(file_path="math_helper.py", updated_content="def calculate_average(numbers):\n    if len(numbers) == 0:\n        return 0.0\n    return sum(numbers) / len(numbers)")
        try:
            result = run_engineer(state)
            assert "current_patch" in result
            assert result["current_patch"] != ""

            patch_data = json.loads(result["current_patch"])
            assert patch_data["file_path"] == "math_helper.py"
            assert "calculate_average" in patch_data["updated_content"]
        finally:
            patcher.stop()

    def test_increments_iteration_count(self):
        state = _base_state(iteration_count=0)
        patcher = _mock_llm_context()
        try:
            result = run_engineer(state)
            assert result["iteration_count"] == 1
        finally:
            patcher.stop()

    def test_targets_correct_file(self):
        state = _base_state()
        patcher = _mock_llm_context(file_path="math_helper.py")
        try:
            result = run_engineer(state)
            patch_data = json.loads(result["current_patch"])
            assert patch_data["file_path"] == "math_helper.py"
        finally:
            patcher.stop()

class TestEngineerEdgeCases:
    """Edge cases that are fully mocked to avoid LLM calls."""

    def test_empty_chunks_does_not_crash(self):
        """Engineer should still attempt generation even with no context chunks."""
        state = _base_state(relevant_chunks=[])
        patcher = _mock_llm_context(file_path="fallback.py", updated_content="test")
        try:
            result = run_engineer(state)
            assert "current_patch" in result
            patch_data = json.loads(result["current_patch"])
            assert patch_data["file_path"] == "fallback.py"
        finally:
            patcher.stop()

    def test_empty_plan_does_not_crash(self):
        state = _base_state(plan=[])
        patcher = _mock_llm_context()
        try:
            result = run_engineer(state)
            assert "current_patch" in result
        finally:
            patcher.stop()

    def test_iteration_count_preserved_from_state(self):
        """Verify iteration_count is read from state and incremented."""
        state = _base_state(iteration_count=2)
        patcher = _mock_llm_context()
        try:
            result = run_engineer(state)
            assert result["iteration_count"] == 3
        finally:
            patcher.stop()
