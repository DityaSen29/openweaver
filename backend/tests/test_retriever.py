"""
Test suite for the Retriever Agent node.
Covers empty URL handling, key verification, and mocked retrieval flows.
"""
# pyrefly: ignore [missing-import]
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from app.agents.retriever import run_retriever
from app.agents.state import AgentState

@pytest.fixture
def anyio_backend():
    return "asyncio"

def _base_state(**overrides) -> AgentState:
    state = {
        "messages": [],
        "issue_url": "https://github.com/test-user/retriever-test-repo",
        "issue_title": "Bug: JWT token expiration is not verified",
        "issue_body": "Users are able to authenticate using expired JWT tokens because the expiration claim check is missing.",
        "plan": [
            "Search codebase for JWT validation or verification functions.",
            "Locate auth check or check_jwt_expiration logic.",
            "Modify the check to properly assert that the token has not expired."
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

@pytest.mark.anyio
async def test_empty_issue_url_returns_empty_chunks():
    """run_retriever should return empty chunks when issue_url is missing."""
    state = _base_state(issue_url="")
    result = await run_retriever(state)
    assert result["relevant_chunks"] == []

@pytest.mark.anyio
async def test_returns_relevant_chunks_key():
    """Verify the returned dict contains the relevant_chunks key even for empty URL."""
    state = _base_state(issue_url="")
    result = await run_retriever(state)
    assert "relevant_chunks" in result
    assert isinstance(result["relevant_chunks"], list)

@pytest.mark.anyio
async def test_successful_retrieval_flow():
    """Verify the query generation and search execution flow with fully mocked services."""
    state = _base_state()
    
    mock_queries = MagicMock()
    mock_queries.queries = ["JWT token validation", "check_jwt_expiration function"]
    
    mock_chunk = MagicMock()
    mock_chunk.id = "chunk-1"
    mock_chunk.score = 0.05
    mock_chunk.model_dump.return_value = {
        "name": "check_jwt_expiration",
        "chunk_type": "function",
        "score": 0.05,
        "file_path": "auth_middleware.py"
    }
    
    mock_retriever = MagicMock()
    mock_retriever.search = AsyncMock(return_value=[mock_chunk])
    
    with patch("app.agents.retriever.ChatGoogleGenerativeAI") as mock_chat_class:
        mock_llm = MagicMock()
        mock_chat_class.return_value = mock_llm
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = mock_queries
        mock_structured.return_value = mock_queries
        mock_llm.with_structured_output.return_value = mock_structured
        
        with patch("app.agents.retriever.CodeRetriever", return_value=mock_retriever):
            result = await run_retriever(state)
            assert "relevant_chunks" in result
            assert len(result["relevant_chunks"]) == 1
            assert result["relevant_chunks"][0]["name"] == "check_jwt_expiration"
