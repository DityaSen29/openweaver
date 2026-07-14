import logging
from typing import Dict, Any, Optional

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import settings
from app.agents.state import AgentState

# Setup logger
logger = logging.getLogger(__name__)

class ReviewResult(BaseModel):
    """
    Pydantic schema representing the structured feedback and approval result from the Reviewer Agent.
    """
    is_approved: bool = Field(
        ...,
        description="Set to True if the patch completely resolves the bug, follows the plan, and is syntactically sound. Set to False otherwise."
    )
    feedback: str = Field(
        ...,
        description="Detailed comments and critique explaining logical flaws, missing checks, or errors (if rejected); or a brief success summary (if approved)."
    )

def run_reviewer(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node that acts as the Reviewer Agent.
    It reviews the current patch against the issue details and the plan,
    calling Gemini to generate a structured approval decision and feedback.

    Args:
        state: The current AgentState shared state.

    Returns:
        A dictionary containing the updated 'review_feedback' and 'is_resolved' keys.
    """
    logger.info("--- [PHASE: REVIEWER AGENT STARTED] ---")
    issue_title = state.get("issue_title", "")
    issue_body = state.get("issue_body", "")
    plan = state.get("plan", [])
    current_patch = state.get("current_patch", "")

    # Resolve BYOK Gemini API key: user-provided key takes priority over server config
    gemini_key = state.get("gemini_api_key", "") or settings.GEMINI_API_KEY

    # Format plan steps
    plan_steps_str = "\n".join(f"- {step}" for step in plan) if plan else "No plan generated yet."

    # Code Reviewer system prompt
    system_prompt = (
        "Role: Elite Tech Lead / Code Reviewer\n"
        "Task: Audit the generated patch against the issue, plan, and codebase context.\n"
        "Review Criteria:\n"
        "- Does the patch fully resolve the bug root cause?\n"
        "- Are there syntax errors, logic flaws, or regressions?\n"
        "- Is the file content complete (no placeholders or omissions)?\n"
        "- Does it align with the plan steps?\n"
        "Decisions:\n"
        "- If approved (is_approved=True): provide a summary of validation success.\n"
        "- If rejected (is_approved=False): detail the exact logical bugs, missing checks, or errors."
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("user", (
            "Issue Title: {issue_title}\n\n"
            "Issue Description:\n{issue_body}\n\n"
            "Resolution Plan:\n{plan_steps}\n\n"
            "Generated Code Patch (JSON format):\n{current_patch}"
        ))
    ])

    models_to_try = ["gemma-4-31b-it", "gemma-4-26b-a4b-it"]
    last_err = None
    review: Optional[ReviewResult] = None

    for model_name in models_to_try:
        try:
            logger.info(f"Attempting patch review with model: {model_name}")
            llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=gemini_key,
                temperature=0.0
            )

            # Bind structured output Pydantic schema
            structured_llm = llm.with_structured_output(ReviewResult)
            chain = prompt | structured_llm

            response = chain.invoke({
                "issue_title": issue_title,
                "issue_body": issue_body,
                "plan_steps": plan_steps_str,
                "current_patch": current_patch
            })

            review = response
            logger.info(f"Patch review succeeded with {model_name}. Approved: {review.is_approved}")
            break
        except Exception as e:
            logger.warning(f"Model {model_name} failed during review: {e}")
            last_err = e

    if not review:
        logger.error("All models failed to review the patch.")
        logger.info("--- [PHASE: REVIEWER AGENT COMPLETED FAILURE] ---")
        raise RuntimeError(
            f"Failed to review code patch: all configured Gemini models failed or exceeded quota. "
            f"Last error: {str(last_err)}"
        )

    logger.info("--- [PHASE: REVIEWER AGENT COMPLETED SUCCESS] ---")
    # Return state updates
    return {
        "review_feedback": review.feedback,
        "is_resolved": review.is_approved
    }
