"""
Test suite for the PR Architect Agent node.
Covers PR creation via mocked GitHub API, token bypass logic,
and malformed URL handling.
"""
import json
# pyrefly: ignore [missing-import]
import pytest
from unittest.mock import MagicMock, patch
from app.agents.pr_architect import run_pr_architect
from app.agents.state import AgentState


def _base_state(**overrides) -> AgentState:
    state = {
        "messages": [],
        "issue_url": "https://github.com/test-owner/test-repo/issues/123",
        "issue_title": "Bug: Average utility throws ZeroDivisionError",
        "issue_body": "When calculating the average of an empty list, the calculate_average function crashes because count is zero.",
        "plan": [
            "Locate check inside calculate_average function.",
            "Verify count or check if list is empty.",
            "If empty, return 0.0 instead of dividing by zero."
        ],
        "relevant_chunks": [],
        "current_patch": json.dumps({
            "file_path": "math_helper.py",
            "updated_content": "def calculate_average(numbers):\n    total = sum(numbers)\n    count = len(numbers)\n    if count == 0:\n        return 0.0\n    return total / count"
        }),
        "review_feedback": "",
        "iteration_count": 1,
        "is_resolved": True,
        "test_results": "--- UNIT TEST EXECUTION SUCCESS ---\nRan 8 tests in 0.000s\nOK\n--- BANDIT SECURITY SCAN SUCCESS ---",
        "tests_passed": True,
        "github_token": "MOCK_VALID_TOKEN_12345",
        "pr_url": "",
        "gemini_api_key": "",
    }
    state.update(overrides)
    return state


def _setup_github_mocks():
    """Returns mock objects for Github, repo, branch, and pull request."""
    mock_github = MagicMock()
    mock_repo = MagicMock()
    mock_branch = MagicMock()
    mock_pull = MagicMock()

    mock_github.get_repo.return_value = mock_repo
    mock_repo.default_branch = "main"
    mock_repo.get_branch.return_value = mock_branch
    mock_branch.commit.sha = "123456abcdef_sha"
    mock_pull.html_url = "https://github.com/test-owner/test-repo/pull/1"
    mock_repo.create_pull.return_value = mock_pull

    mock_file_contents = MagicMock()
    mock_file_contents.sha = "abcdef_file_sha"
    mock_repo.get_contents.return_value = mock_file_contents

    return mock_github, mock_repo


def _mock_pr_desc():
    """Returns a mock PRDescription-like object."""
    mock = MagicMock()
    mock.title = "Fix: Prevent ZeroDivisionError in calculate_average for empty lists"
    mock.body = "This Pull Request addresses a ZeroDivisionError...\n\n### Bug Root Cause\n..."
    return mock


class TestPRArchitectSuccess:
    """Tests for the full PR creation flow with mocked GitHub API."""

    def test_creates_pr_with_correct_url(self):
        mock_github, mock_repo = _setup_github_mocks()

        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            with patch("github.Github", return_value=mock_github):
                state = _base_state()
                result = run_pr_architect(state)

                assert result["pr_url"] == "https://github.com/test-owner/test-repo/pull/1"

    def test_creates_correct_branch_name(self):
        mock_github, mock_repo = _setup_github_mocks()

        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            with patch("github.Github", return_value=mock_github):
                state = _base_state()
                run_pr_architect(state)

                mock_repo.create_git_ref.assert_called_once_with(
                    ref="refs/heads/fix/openweaver-issue-123",
                    sha="123456abcdef_sha"
                )

    def test_updates_existing_file(self):
        mock_github, mock_repo = _setup_github_mocks()

        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            with patch("github.Github", return_value=mock_github):
                state = _base_state()
                run_pr_architect(state)

                mock_repo.update_file.assert_called_once()
                update_kwargs = mock_repo.update_file.call_args[1]
                assert update_kwargs["path"] == "math_helper.py"
                assert update_kwargs["sha"] == "abcdef_file_sha"
                assert update_kwargs["branch"] == "fix/openweaver-issue-123"


class TestPRArchitectBypass:
    """Tests for token bypass and edge cases."""

    def test_fake_token_bypasses_github(self):
        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            state = _base_state(github_token="FAKE_TOKEN")
            result = run_pr_architect(state)
            assert "Simulation" in result["pr_url"] or "Bypassed" in result["pr_url"]

    def test_empty_token_bypasses_github(self):
        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            state = _base_state(github_token="")
            result = run_pr_architect(state)
            assert "Simulation" in result["pr_url"] or "Bypassed" in result["pr_url"]

    def test_empty_patch_returns_bypass(self):
        state = _base_state(current_patch="")
        result = run_pr_architect(state)
        assert "Simulation" in result["pr_url"] or "Bypassed" in result["pr_url"]

    def test_malformed_issue_url_handled_gracefully(self):
        """A URL like 'not-a-github-url' should not crash—it should either raise or return bypass."""
        mock_github, mock_repo = _setup_github_mocks()

        with patch("app.agents.pr_architect.ChatGoogleGenerativeAI") as mock_chat_class:
            mock_llm = MagicMock()
            mock_chat_class.return_value = mock_llm
            mock_structured = MagicMock()
            mock_structured.invoke.return_value = _mock_pr_desc()
            mock_llm.with_structured_output.return_value = mock_structured

            with patch("github.Github", return_value=mock_github):
                state = _base_state(
                    issue_url="not-a-github-url",
                    github_token="MOCK_VALID_TOKEN_12345"
                )
                # Should not crash; may return bypass or attempt (and fail gracefully)
                result = run_pr_architect(state)
                assert "pr_url" in result
