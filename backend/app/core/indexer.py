import logging
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any

import git

from app.db.repository import DBRepository
from app.parsers.python_parser import PythonParser
from app.parsers.base import ASTChunk

# Configure logger for this module
logger = logging.getLogger(__name__)

class RepoIndexer:
    """
    Indexer service that bridges a remote GitHub repository URL and the database ingestion layer.
    It clones the repository into ephemeral storage, traverses all supported files,
    parses them using AST parsers, and ingests them into the database.
    """

    def __init__(self, db_repo: DBRepository) -> None:
        """
        Initializes the RepoIndexer with a DBRepository instance.

        Args:
            db_repo: An instance of the DBRepository helper class.
        """
        self.db_repo = db_repo

    async def index_repository(self, repo_url: str, github_token: Optional[str] = None) -> Dict[str, Any]:
        """
        Clones a remote repository to ephemeral storage, parses Python files into AST chunks,
        and saves the files and chunks in the database.

        Args:
            repo_url: Remote URL of the git repository to index.
            github_token: Optional API token for accessing private repositories.

        Returns:
            A dictionary containing indexing summary stats and any errors encountered.
        """
        logger.info(f"Starting indexing process for repository: {repo_url}")

        # Extract repository name from URL (e.g., https://github.com/owner/repo.git -> repo)
        clean_url = repo_url.rstrip("/")
        repo_name = clean_url.split("/")[-1]
        if repo_name.endswith(".git"):
            repo_name = repo_name[:-4]

        # Inject github token if present for authenticated cloning
        clone_url = repo_url
        if github_token:
            if repo_url.startswith("https://"):
                clone_url = repo_url.replace("https://", f"https://{github_token}@")
            elif repo_url.startswith("http://"):
                clone_url = repo_url.replace("http://", f"http://{github_token}@")

        files_processed = 0
        total_chunks = 0
        errors = []

        try:
            # Create ephemeral directory for repository contents
            with tempfile.TemporaryDirectory() as td:
                # Crucial: pass td as string (yielded from the context manager) to avoid OS path issues
                td_path_str = str(td)
                logger.info(f"Cloning {repo_url} into ephemeral directory: {td_path_str}")
                
                try:
                    git.Repo.clone_from(clone_url, td_path_str)
                except Exception as clone_err:
                    logger.error(f"Failed to clone repository from {repo_url}: {clone_err}")
                    return {
                        "status": "failed",
                        "error": f"Failed to clone repository: {str(clone_err)}"
                    }

                # Initialize python parser
                parser = PythonParser()
                root_path = Path(td_path_str)

                # Search and process all python source files
                for file_path in root_path.rglob("*.py"):
                    relative_path = ""
                    try:
                        relative_path = str(file_path.relative_to(root_path))
                        logger.info(f"Indexing file: {relative_path}")

                        # Read code file content
                        try:
                            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                                file_content = f.read()
                        except Exception as read_err:
                            logger.warning(f"Failed to read file {relative_path}: {read_err}")
                            errors.append({
                                "file": relative_path,
                                "stage": "read",
                                "error": str(read_err)
                            })
                            continue

                        # Extract AST chunks
                        parsed_chunks = parser.parse_file(relative_path, file_content)
                        
                        # Convert dicts back to ASTChunk instances for database ingestion
                        chunks = [ASTChunk(**chunk_dict) for chunk_dict in parsed_chunks]

                        logger.info(f"Ingesting file {relative_path} with {len(chunks)} chunks into DB")
                        await self.db_repo.ingest_parsed_file(
                            repo_url=repo_url,
                            repo_name=repo_name,
                            file_path=relative_path,
                            file_content=file_content,
                            chunks=chunks
                        )

                        files_processed += 1
                        total_chunks += len(chunks)

                    except Exception as process_err:
                        logger.error(f"Error parsing or ingesting file {relative_path or file_path}: {process_err}", exc_info=True)
                        errors.append({
                            "file": relative_path or str(file_path),
                            "stage": "parsing/ingesting",
                            "error": str(process_err)
                        })

        except Exception as general_err:
            logger.error(f"General error during repository indexing: {general_err}", exc_info=True)
            return {
                "status": "failed",
                "error": f"General indexing error: {str(general_err)}",
                "files_processed": files_processed,
                "total_chunks": total_chunks,
                "errors": errors
            }

        status = "success" if not errors else "partial_success"
        logger.info(f"Indexing completed for {repo_url}. Status: {status}. Files: {files_processed}, Chunks: {total_chunks}")
        return {
            "status": status,
            "repo_name": repo_name,
            "files_processed": files_processed,
            "total_chunks": total_chunks,
            "errors": errors
        }
