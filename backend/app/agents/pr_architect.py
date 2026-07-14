import json
import logging
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import settings
from app.agents.state import AgentState

# Setup logger
logger = logging.getLogger(__name__)

class PRDescription(BaseModel):
    """
    Pydantic schema representing the structured Pull Request title and Markdown body description.
    """
    title: str = Field(
        ...,
        description="A concise, professional title for the Pull Request summarizing the fix."
    )
    body: str = Field(
        ...,
        description="A detailed Markdown Pull Request description outlining Bug Root Cause, Architectural Fix, and Testing & Validation."
    )

def run_pr_architect(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node that acts as the Git & PR Architect Agent.
    It generates a professional PR description using Gemini, and pushes the patched code 
    to GitHub under a new branch, creating a Pull Request.

    Args:
        state: The current AgentState shared state.

    Returns:
        A dictionary containing the updated 'pr_url' key.
    """
    logger.info("--- [PHASE: PR ARCHITECT AGENT STARTED] ---")
    issue_url = state.get("issue_url", "")
    issue_title = state.get("issue_title", "")
    issue_body = state.get("issue_body", "")
    plan = state.get("plan", [])
    current_patch = state.get("current_patch", "")
    test_results = state.get("test_results", "")
    github_token = state.get("github_token", "")

    # Resolve BYOK Gemini API key: user-provided key takes priority over server config
    gemini_key = state.get("gemini_api_key", "") or settings.GEMINI_API_KEY

    if not current_patch:
        logger.error("No code patch available to create a PR.")
        logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED (BYPASS)] ---")
        return {"pr_url": "Simulation: PR Generation Failed or Bypassed"}

    # 1. Generate PR Title & Description
    plan_steps_str = "\n".join(f"- {step}" for step in plan) if plan else "No plan generated."
    
    system_prompt = (
        "Role: Elite Open-Source Contributor\n"
        "Task: Write a short, professional description for a GitHub Pull Request.\n"
        "Instructions: Keep the description extremely concise (under 150 words).\n"
        "- Title: Clear, short summary of the fix.\n"
        "- Body: In Markdown, briefly outline: Root Cause, Changes Made, and Test Results."
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("user", (
            "Issue Title: {issue_title}\n\n"
            "Issue Description:\n{issue_body}\n\n"
            "Resolution Plan:\n{plan_steps}\n\n"
            "Code Patch (JSON format):\n{current_patch}\n\n"
            "Execution Test Results:\n{test_results}"
        ))
    ])

    models_to_try = ["gemma-4-31b-it", "gemma-4-26b-a4b-it"]
    last_err = None
    pr_desc: Optional[PRDescription] = None

    for model_name in models_to_try:
        try:
            logger.info(f"Attempting PR description generation with model: {model_name}")
            llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=gemini_key,
                temperature=0.0
            )

            # Bind structured output
            structured_llm = llm.with_structured_output(PRDescription)
            chain = prompt | structured_llm

            response = chain.invoke({
                "issue_title": issue_title,
                "issue_body": issue_body,
                "plan_steps": plan_steps_str,
                "current_patch": current_patch,
                "test_results": test_results
            })

            pr_desc = response
            logger.info(f"PR description succeeded with {model_name}. PR Title: '{pr_desc.title}'")
            break
        except Exception as e:
            logger.warning(f"Model {model_name} failed during PR description generation: {e}")
            last_err = e

    if not pr_desc:
        logger.error("All models failed to generate PR description.")
        logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED FAILURE] ---")
        raise RuntimeError(
            f"Failed to generate PR description: all configured Gemini models failed or exceeded quota. "
            f"Last error: {str(last_err)}"
        )

    # 2. Execute GitHub interactions
    if not github_token or github_token.strip() == "" or github_token == "FAKE_TOKEN":
        logger.warning("No valid github_token provided or running in FAKE_TOKEN mode. Bypassing live GitHub push.")
        logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED (BYPASS)] ---")
        return {"pr_url": "Simulation: PR Generation Failed or Bypassed"}

    try:
        # Parse repo name (e.g. from https://github.com/owner/repo/issues/1)
        clean_url = issue_url.replace("https://github.com/", "")
        url_parts = clean_url.split("/")
        if len(url_parts) < 2:
            raise ValueError(f"Could not parse repository name from URL: {issue_url}")
        
        repo_name = f"{url_parts[0]}/{url_parts[1]}"
        logger.info(f"Connecting to repo: {repo_name} using GitHub API...")
        
        from github import Github  # type: ignore
        g = Github(github_token)
        repo = g.get_repo(repo_name)
        
        # Parse patch details
        patch_data = json.loads(current_patch)
        file_path = patch_data.get("file_path", "")
        updated_content = patch_data.get("updated_content", "")
        
        # Derive issue number for branch name
        issue_number = "fix"
        if "issues/" in clean_url:
            try:
                issue_number = clean_url.split("issues/")[-1].split("/")[0]
            except Exception:
                pass
        
        new_branch_name = f"fix/openweaver-issue-{issue_number}"
        default_branch = repo.default_branch
        sb = repo.get_branch(default_branch)
        
        # Create branch reference off the default branch
        try:
            logger.info(f"Creating branch '{new_branch_name}' off '{default_branch}'...")
            repo.create_git_ref(ref=f"refs/heads/{new_branch_name}", sha=sb.commit.sha)
        except Exception as branch_err:
            logger.warning(f"Branch '{new_branch_name}' could not be created or already exists: {branch_err}")
            
        # Commit updated content
        try:
            logger.info(f"Checking for existing file at '{file_path}' in branch '{new_branch_name}'...")
            contents = repo.get_contents(file_path, ref=new_branch_name)
            
            # Check if content is already identical to prevent duplicate commit errors
            try:
                current_content = contents.decoded_content.decode("utf-8")
            except Exception:
                current_content = ""

            if current_content == updated_content:
                logger.info(f"File '{file_path}' in branch '{new_branch_name}' is already identical. Skipping commit.")
            else:
                logger.info(f"Updating file '{file_path}' in branch '{new_branch_name}'...")
                repo.update_file(
                    path=file_path,
                    message=f"fix: resolve issue - update {file_path}",
                    content=updated_content,
                    sha=contents.sha,
                    branch=new_branch_name
                )
        except Exception as file_err:
            logger.info(f"File not found in branch or error reading: {file_err}. Creating as new file...")
            try:
                repo.create_file(
                    path=file_path,
                    message=f"fix: resolve issue - create {file_path}",
                    content=updated_content,
                    branch=new_branch_name
                )
            except Exception as create_err:
                logger.warning(f"File creation failed (it might have been created concurrently): {create_err}")

        # Check if Pull Request already exists to prevent duplicate PR errors
        try:
            owner_login = repo.owner.login
            head_query = f"{owner_login}:{new_branch_name}"
            logger.info(f"Checking for existing open PR from '{head_query}' to '{default_branch}'...")
            existing_prs = repo.get_pulls(state="open", head=head_query, base=default_branch)
            if existing_prs.totalCount > 0:
                pull_request = existing_prs[0]
                logger.info(f"Pull Request already exists: {pull_request.html_url}")
                logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED SUCCESS] ---")
                return {"pr_url": pull_request.html_url}
        except Exception as pr_check_err:
            logger.warning(f"Failed to check for existing Pull Requests: {pr_check_err}")

        # Create Pull Request
        logger.info(f"Creating pull request from head='{new_branch_name}' to base='{default_branch}'...")
        pull_request = repo.create_pull(
            title=pr_desc.title,
            body=pr_desc.body,
            head=new_branch_name,
            base=default_branch
        )
        
        logger.info(f"Pull Request created successfully! URL: {pull_request.html_url}")
        logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED SUCCESS] ---")
        return {"pr_url": pull_request.html_url}

    except Exception as github_err:
        logger.error(f"GitHub API interaction failed: {github_err}", exc_info=True)
        logger.info("--- [PHASE: PR ARCHITECT AGENT COMPLETED FAILURE] ---")
        return {"pr_url": f"Simulation: PR Generation Failed - {str(github_err)}"}
