import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from app.db.client import supabase_client
from app.db.repository import DBRepository
from app.core.indexer import RepoIndexer

# Setup logger
logger = logging.getLogger(__name__)

# Initialize the router with prefix and tags
router = APIRouter(prefix="/api/v1", tags=["repository"])

class IndexRequest(BaseModel):
    """
    Request model for triggering repository indexing.
    """
    repo_url: str
    github_token: Optional[str] = None

@router.post("/index")
async def trigger_indexing(
    request: IndexRequest,
    background_tasks: BackgroundTasks
) -> Dict[str, str]:
    """
    Triggers the asynchronous indexing pipeline for the specified repository URL.
    This creates an AST-based Code Knowledge Graph inside the database.
    """
    if not request.repo_url.strip():
        raise HTTPException(status_code=400, detail="repo_url cannot be empty")

    # Initialize repository and indexer services
    db_repo = DBRepository(supabase_client)
    indexer = RepoIndexer(db_repo)

    # Delegate the long-running indexing process to FastAPI background tasks
    background_tasks.add_task(
        indexer.index_repository,
        request.repo_url,
        request.github_token
    )

    return {
        "status": "indexing_started",
        "repo": request.repo_url
    }

class ResolveRequest(BaseModel):
    """
    Request model for resolving a repository issue using the LangGraph swarm.
    """
    issue_url: str
    issue_title: str
    issue_body: str
    github_token: Optional[str] = None
    gemini_api_key: Optional[str] = None

@router.post("/resolve")
async def resolve_issue(request: ResolveRequest) -> Dict[str, Any]:
    """
    HTTP POST endpoint to execute the issue-resolution LangGraph state machine.
    Awaits the workflow execution synchronously in the request lifecycle.
    """
    if not request.issue_url.strip():
        raise HTTPException(status_code=400, detail="issue_url cannot be empty")
    if not request.issue_title.strip():
        raise HTTPException(status_code=400, detail="issue_title cannot be empty")
    
    from app.agents.graph import execute_openweaver_pipeline
    try:
        result = await execute_openweaver_pipeline(
            issue_url=request.issue_url,
            issue_title=request.issue_title,
            issue_body=request.issue_body,
            github_token=request.github_token,
            gemini_api_key=request.gemini_api_key
        )
        return result
    except Exception as e:
        logger.error(f"Error during issue resolution pipeline: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Issue resolution pipeline failed: {str(e)}"
        )
