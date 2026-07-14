import logging
from typing import List, Dict, Any, Optional
from supabase import Client
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings
from app.parsers.base import ASTChunk

logger = logging.getLogger(__name__)

class DBRepository:
    """
    Repository class handling database interactions with Supabase (PostgreSQL)
    and embedding generation using Google's Gemini models.
    """

    def __init__(self, supabase_client: Client) -> None:
        """
        Initializes the DBRepository with a Supabase client and sets up the embedding model.

        Args:
            supabase_client: The authenticated Supabase Client instance.
        """
        self.supabase = supabase_client
        
        # Initialize GoogleGenerativeAIEmbeddings using Gemini models/gemini-embedding-001 (truncated to 768 dimensions)
        # GoogleGenerativeAIEmbeddings automatically handles authorization using GEMINI_API_KEY
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            output_dimensionality=768,
            google_api_key=settings.GEMINI_API_KEY
        )

    async def ingest_parsed_file(
        self,
        repo_url: str,
        repo_name: str,
        file_path: str,
        file_content: str,
        chunks: List[ASTChunk]
    ) -> Dict[str, Any]:
        """
        Ingests a parsed file into the database. This includes:
        1. Upserting the repository metadata and getting/creating repo_id.
        2. Inserting the repository file content and retrieving the new file_id.
        3. Batching and generating Gemini embeddings for all AST chunks.
        4. Inserting chunk metadata combined with vector embeddings.

        Args:
            repo_url: The remote URL of the GitHub repository.
            repo_name: The name of the GitHub repository.
            file_path: The file path relative to the repository root.
            file_content: The full textual content of the file.
            chunks: A list of ASTChunk objects extracted by the parser.

        Returns:
            A dictionary containing ingestion results (e.g., repo_id, file_id, chunks_inserted).

        Raises:
            RuntimeError: If any Supabase database operations fail.
        """
        try:
            # Parse repository owner and name from the URL
            # e.g., https://github.com/owner/repo -> owner="owner", name="repo"
            clean_url = repo_url.rstrip("/")
            url_parts = clean_url.split("/")
            if len(url_parts) >= 2:
                owner = url_parts[-2]
                name = url_parts[-1]
            else:
                owner = "unknown"
                name = repo_name or "unknown"
            if name.endswith(".git"):
                name = name[:-4]

            # 1. Upsert Repository
            # Check if the repository already exists using the "url" column (not repo_url)
            repo_query = self.supabase.table("repositories").select("id").eq("url", repo_url).execute()
            
            if repo_query.data:
                repo_id = repo_query.data[0]["id"]
            else:
                # Insert the repository record using columns: url, owner, name
                repo_insert = self.supabase.table("repositories").insert({
                    "url": repo_url,
                    "owner": owner,
                    "name": name
                }).execute()
                
                if not repo_insert.data:
                    raise RuntimeError(
                        "Failed to create repository record in database."
                    )
                repo_id = repo_insert.data[0]["id"]

            # 2. Insert or Update File
            # Check if the file already exists to avoid unique key constraint violation
            file_query = self.supabase.table("files").select("id").eq("repo_id", repo_id).eq("file_path", file_path).execute()
            
            if file_query.data:
                file_id = file_query.data[0]["id"]
                # Update file content if it exists
                self.supabase.table("files").update({
                    "content": file_content
                }).eq("id", file_id).execute()
                
                # Delete any old chunks associated with this file to prevent duplicates during re-indexing
                self.supabase.table("chunks").delete().eq("file_id", file_id).execute()
            else:
                # Insert a new file record using columns: repo_id, file_path, language, content
                file_insert = self.supabase.table("files").insert({
                    "repo_id": repo_id,
                    "file_path": file_path,
                    "language": "python",
                    "content": file_content
                }).execute()

                if not file_insert.data:
                    raise RuntimeError(
                        "Failed to create file record in database."
                    )
                file_id = file_insert.data[0]["id"]

            # If there are no chunks, we can stop here
            if not chunks:
                return {
                    "repo_id": repo_id,
                    "file_id": file_id,
                    "chunks_inserted": 0
                }

            # 3. Batch Embeddings
            # Extract the raw content of each chunk to generate embeddings in one batch
            chunk_contents = [chunk.content for chunk in chunks]
            
            # Send chunks to the Gemini embedding model
            try:
                embeddings_vectors = self.embeddings.embed_documents(chunk_contents)
            except Exception as embed_err:
                logger.error(f"Failed to generate embeddings from Gemini API: {embed_err}")
                raise RuntimeError(
                    f"Failed to generate embeddings via Gemini: {str(embed_err)}"
                )

            # Validate that we got vectors for all chunks
            if len(embeddings_vectors) != len(chunks):
                raise RuntimeError(
                    "Mismatched embedding vectors count received from API."
                )

            # 4. Insert Chunks
            # Map chunk metadata and their corresponding 768-dimension vectors for insertion
            chunk_records = []
            for chunk, vector in zip(chunks, embeddings_vectors):
                chunk_records.append({
                    "file_id": file_id,
                    "chunk_type": chunk.type,
                    "name": chunk.name,
                    "content": chunk.content,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "embedding": vector
                })

            # Batch insert all chunk records into the "chunks" table (not code_chunks)
            chunks_insert = self.supabase.table("chunks").insert(chunk_records).execute()
            
            if not chunks_insert.data:
                raise RuntimeError(
                    "Failed to insert code chunks into database."
                )

            return {
                "repo_id": repo_id,
                "file_id": file_id,
                "chunks_inserted": len(chunks_insert.data)
            }

        except RuntimeError:
            # Re-raise domain RuntimeErrors
            raise
        except Exception as e:
            logger.error(f"Database ingestion error: {str(e)}", exc_info=True)
            raise RuntimeError(
                f"Database operation failed: {str(e)}"
            )
