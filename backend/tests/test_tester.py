"""
Test suite for the Tester & Security Agent node.
Covers broken patch detection, clean patch success, empty patch handling,
malformed JSON, and test generation mock isolation.
"""
import json
import pytest
from unittest.mock import MagicMock, patch
from app.agents.tester import run_tester
from app.agents.state import AgentState


MOCK_TEST_CODE = """import unittest
from math_helper import calculate_average

class TestCalculateAverage(unittest.TestCase):
    def test_empty_list(self):
        self.assertEqual(calculate_average([]), 0.0)

    def test_numbers(self):
        self.assertEqual(calculate_average([1, 2, 3]), 2.0)

if __name__ == '__main__':
    unittest.main()
"""


def _base_state(**overrides) -> AgentState:
    state = {
        "messages": [],
        "issue_url": "https://github.com/test-user/tester-test-repo",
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
        "is_resolved": True,
        "test_results": "",
        "tests_passed": False,
        "gemini_api_key": "",
    }
    state.update(overrides)
    return state


def _mock_llm_context(test_code: str = MOCK_TEST_CODE):
    """Returns patchers that mock both the LLM and the prompt template so the 
    chain.invoke() returns a TestScript-like object with a real string for pytest_code."""
    mock_test_script = MagicMock()
    mock_test_script.pytest_code = test_code

    # Patch the LLM class
    patcher_llm = patch("app.agents.tester.ChatGoogleGenerativeAI")
    mock_chat_class = patcher_llm.start()
    mock_llm_instance = MagicMock()
    mock_chat_class.return_value = mock_llm_instance

    # Create mock chain whose invoke returns our test script
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = mock_test_script

    # Patch ChatPromptTemplate.from_messages to return a mock prompt
    # whose __or__ returns our controlled chain
    patcher_prompt = patch("app.agents.tester.ChatPromptTemplate")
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


class TestTesterBrokenPatch:
    """Tests for broken patches that should cause test failures."""

    def test_broken_patch_fails_tests(self):
        broken_patch = json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    return total / count"
        })
        state = _base_state(current_patch=broken_patch)

        patcher = _mock_llm_context()
        try:
            result = run_tester(state)
            assert result["tests_passed"] is False
            assert result["is_resolved"] is False
        finally:
            patcher.stop()


class TestTesterCleanPatch:
    """Tests for clean patches that should pass."""

    def test_clean_patch_passes_tests(self):
        clean_patch = json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    if count == 0:\n        return 0.0\n    return total / count"
        })
        state = _base_state(current_patch=clean_patch)

        patcher = _mock_llm_context()
        try:
            result = run_tester(state)
            assert result["tests_passed"] is True
            assert "ZeroDivisionError" not in result["test_results"]
        finally:
            patcher.stop()


class TestTesterEdgeCases:
    """Edge case coverage: empty patch, malformed JSON, missing file_path."""

    def test_empty_patch_returns_failure(self):
        state = _base_state(current_patch="")
        result = run_tester(state)
        assert result["tests_passed"] is False
        assert result["is_resolved"] is False
        assert "No code patch" in result["test_results"]

    def test_malformed_json_patch_returns_failure(self):
        state = _base_state(current_patch="not valid json {{{")
        result = run_tester(state)
        assert result["tests_passed"] is False
        assert "Invalid patch format" in result["test_results"]

    def test_patch_missing_file_path(self):
        patch_data = json.dumps({"updated_content": "print('hello')"})
        state = _base_state(current_patch=patch_data)

        patcher = _mock_llm_context()
        try:
            result = run_tester(state)
            # Should still attempt to run — file_path defaults to empty string
            assert "tests_passed" in result
        finally:
            patcher.stop()
