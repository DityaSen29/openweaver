import logging
import numpy as np
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from supabase import Client
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings

# Setup logger for this module
logger = logging.getLogger(__name__)

class RetrievedChunk(BaseModel):
    """
    Schema representing a retrieved code chunk with a combined rank score.
    """
    id: str
    file_id: str
    chunk_type: str
    name: Optional[str] = None
    content: str
    start_line: int
    end_line: int
    score: float
    file_path: Optional[str] = None

class CodeRetriever:
    """
    Retrieval class executing hybrid search (Dense Vector + Sparse Text Keyword Search)
    and merging/ranking findings using Reciprocal Rank Fusion (RRF).
    """

    def __init__(self, supabase_client: Client) -> None:
        """
        Initializes the retriever with a Supabase client.
        """
        self.supabase = supabase_client
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            output_dimensionality=768,
            google_api_key=settings.GEMINI_API_KEY
        )

    async def search(self, repo_url: str, query_text: str, limit: int = 5) -> List[RetrievedChunk]:
        """
        Executes dense vector search and sparse text search in parallel,
        normalizes/combines results using Reciprocal Rank Fusion, and returns top matches.

        Args:
            repo_url: Target repository URL to restrict search to.
            query_text: Natural language search query or code keyword.
            limit: Maximum number of merged results to return.

        Returns:
            A list of RetrievedChunk instances sorted by combined match score.
        """
        logger.info(f"Executing hybrid search for query '{query_text}' in repo: {repo_url}")
        
        # 1. Convert text query to dense vector embedding
        try:
            query_vector = self.embeddings.embed_query(query_text)
        except Exception as embed_err:
            logger.error(f"Failed to generate search query embedding: {embed_err}")
            query_vector = None

        # 2. Dense Vector Search (Attempts RPC, falls back to in-memory cosine comparison if RPC is missing)
        dense_results = []
        if query_vector:
            try:
                rpc_res = self.supabase.rpc("match_chunks", {
                    "query_embedding": query_vector,
                    "match_threshold": -1.0,  # Grab all matches for rank computation
                    "match_count": limit * 4,
                    "repo_url_filter": repo_url
                }).execute()
                dense_results = rpc_res.data or []
                logger.info(f"Dense vector search returned {len(dense_results)} items via RPC.")
            except Exception as rpc_err:
                logger.warning(f"match_chunks RPC failed or not found ({rpc_err}). Falling back to python-based similarity search.")
                try:
                    # In-memory fallback: retrieve all chunks for this repository URL and compute similarities
                    chunks_res = self.supabase.table("chunks") \
                        .select("id, file_id, chunk_type, name, content, start_line, end_line, embedding, files!inner(file_path, repo_id, repositories!inner(url))") \
                        .eq("files.repositories.url", repo_url) \
                        .execute()
                    
                    all_chunks = chunks_res.data or []
                    scored_chunks = []
                    qv_arr = np.array(query_vector)

                    for chunk in all_chunks:
                        raw_emb = chunk.get("embedding")
                        if raw_emb:
                            try:
                                if isinstance(raw_emb, str):
                                    cleaned_str = raw_emb.strip("[]")
                                    cv_arr = np.fromstring(cleaned_str, sep=",")
                                else:
                                    cv_arr = np.array(raw_emb)
                                
                                dot_val = np.dot(qv_arr, cv_arr)
                                q_norm = np.linalg.norm(qv_arr)
                                c_norm = np.linalg.norm(cv_arr)
                                sim = float(dot_val / (q_norm * c_norm)) if (q_norm > 0 and c_norm > 0) else 0.0
                                
                                scored_chunks.append({
                                    "id": chunk["id"],
                                    "file_id": chunk["file_id"],
                                    "chunk_type": chunk["chunk_type"],
                                    "name": chunk["name"],
                                    "content": chunk["content"],
                                    "start_line": chunk["start_line"],
                                    "end_line": chunk["end_line"],
                                    "similarity": sim,
                                    "file_path": (chunk.get("files") or {}).get("file_path")
                                })
                            except Exception as parse_err:
                                logger.error(f"Error parsing embedding vector for chunk {chunk['id']}: {parse_err}")

                    scored_chunks.sort(key=lambda x: x["similarity"], reverse=True)
                    dense_results = scored_chunks[:limit * 4]
                    logger.info(f"In-memory dense similarity search scored {len(scored_chunks)} chunks. Retained top {len(dense_results)}.")
                except Exception as fallback_err:
                    logger.error(f"Dense vector fallback search failed completely: {fallback_err}", exc_info=True)

        # 3. Sparse Keyword Search (Attempts PostgREST text_search, falls back to in-memory substring checking if missing)
        sparse_results = []
        try:
            sparse_res = self.supabase.table("chunks") \
                .select("id, file_id, chunk_type, name, content, start_line, end_line, files!inner(file_path, repo_id, repositories!inner(url))") \
                .limit(limit * 4) \
                .eq("files.repositories.url", repo_url) \
                .text_search("content", query_text, options={"type": "web_search"}) \
                .execute()
            sparse_results = sparse_res.data or []
            logger.info(f"Sparse database text search returned {len(sparse_results)} items.")
        except Exception as text_err:
            logger.warning(f"Supabase text_search failed ({text_err}). Falling back to simple keyword matching.")
            try:
                # In-memory fallback: search content for keywords
                chunks_res = self.supabase.table("chunks") \
                    .select("id, file_id, chunk_type, name, content, start_line, end_line, files!inner(file_path, repo_id, repositories!inner(url))") \
                    .eq("files.repositories.url", repo_url) \
                    .execute()
                
                all_chunks = chunks_res.data or []
                keywords = query_text.lower().split()
                matched_chunks = []

                for chunk in all_chunks:
                    content_lower = chunk["content"].lower()
                    matches = sum(1 for kw in keywords if kw in content_lower)
                    if matches > 0:
                        matched_chunks.append((chunk, matches))
                
                matched_chunks.sort(key=lambda x: x[1], reverse=True)
                sparse_results = [item[0] for item in matched_chunks[:limit * 4]]
                logger.info(f"In-memory sparse keyword search matched {len(matched_chunks)} chunks. Retained top {len(sparse_results)}.")
            except Exception as fallback_err:
                logger.error(f"Sparse fallback search failed completely: {fallback_err}", exc_info=True)

        # 4. Reciprocal Rank Fusion (RRF) combining dense & sparse results
        rrf_scores: Dict[str, float] = {}
        chunk_data: Dict[str, Dict[str, Any]] = {}

        # Populate dense ranks
        for rank, item in enumerate(dense_results, start=1):
            cid = item["id"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (60.0 + rank))
            if cid not in chunk_data:
                chunk_data[cid] = item

        # Populate sparse ranks
        for rank, item in enumerate(sparse_results, start=1):
            cid = item["id"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (60.0 + rank))
            if cid not in chunk_data:
                chunk_data[cid] = item

        # Sort all matched chunk IDs by their final aggregated RRF score desc
        sorted_chunk_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)

        # 5. Build final list of typed RetrievedChunk results
        retrieved_chunks: List[RetrievedChunk] = []
        for cid in sorted_chunk_ids[:limit]:
            c = chunk_data[cid]
            retrieved_chunks.append(RetrievedChunk(
                id=c["id"],
                file_id=c["file_id"],
                chunk_type=c.get("chunk_type") or c.get("type") or "unknown",
                name=c.get("name"),
                content=c["content"],
                start_line=c["start_line"],
                end_line=c["end_line"],
                score=rrf_scores[cid],
                file_path=c.get("file_path") or (c.get("files") or {}).get("file_path")
            ))

        logger.info(f"Hybrid search complete. Yielded {len(retrieved_chunks)} merged chunks.")
        return retrieved_chunks


if __name__ == "__main__":
    import asyncio
    from app.db.client import supabase_client
    from app.db.repository import DBRepository
    from app.parsers.base import ASTChunk

    # Setup terminal logging for testing
    logging.basicConfig(level=logging.INFO)

    async def run_test():
        print("\n==================================================")
        print("   RUNNING AUTOMATED HYBRID RETRIEVAL VERIFICATION")
        print("==================================================")
        
        # Define mock variables
        test_repo_url = "https://github.com/test-user/retrieval-test-repo"
        test_repo_name = "retrieval-test-repo"
        db_repo = DBRepository(supabase_client)
        
        # Test Case 1: Ingestion
        # Math utilities
        path1 = "test_math.py"
        content1 = """def add_integers(x, y):
    # Helper to sum up two numbers
    return x + y

def multiply_integers(x, y):
    # Helper to calculate product
    return x * y
"""
        chunks1 = [
            ASTChunk(type="function", name="add_integers", content="def add_integers(x, y):\n    # Helper to sum up two numbers\n    return x + y", start_line=1, end_line=3),
            ASTChunk(type="function", name="multiply_integers", content="def multiply_integers(x, y):\n    # Helper to calculate product\n    return x * y", start_line=5, end_line=7)
        ]

        # Class definition
        path2 = "test_auth.py"
        content2 = """class AuthManager:
    def __init__(self):
        self.users = {}
        
    def authenticate(self, username, password):
        # Authenticate user credentials
        return True
"""
        chunks2 = [
            ASTChunk(type="class", name="AuthManager", content="class AuthManager:\n    def __init__(self):\n        self.users = {}\n        \n    def authenticate(self, username, password):\n        # Authenticate user credentials\n        return True", start_line=1, end_line=7)
        ]

        print("[TEST] Ingesting test files and chunks...")
        await db_repo.ingest_parsed_file(test_repo_url, test_repo_name, path1, content1, chunks1)
        await db_repo.ingest_parsed_file(test_repo_url, test_repo_name, path2, content2, chunks2)
        print("[TEST] Ingestion succeeded.")

        # Test Case 2: Retrieval
        retriever = CodeRetriever(supabase_client)

        # Query 1: Match by keyword
        print("\n[TEST] Running Query 1 (Keyword Match): 'AuthManager class'")
        results_1 = await retriever.search(test_repo_url, "AuthManager class", limit=5)
        print(f"Found {len(results_1)} results:")
        for idx, item in enumerate(results_1):
            print(f"  Rank {idx+1}: {item.name} | Type: {item.chunk_type} | Score: {item.score:.6f}")
        
        assert len(results_1) > 0, "Failed to retrieve results for Query 1"
        assert results_1[0].name == "AuthManager", f"Expected top match to be AuthManager, got {results_1[0].name}"

        # Query 2: Match by semantic description
        print("\n[TEST] Running Query 2 (Semantic Match): 'add numbers together'")
        results_2 = await retriever.search(test_repo_url, "add numbers together", limit=5)
        print(f"Found {len(results_2)} results:")
        for idx, item in enumerate(results_2):
            print(f"  Rank {idx+1}: {item.name} | Type: {item.chunk_type} | Score: {item.score:.6f}")

        assert len(results_2) > 0, "Failed to retrieve results for Query 2"
        assert any(item.name == "add_integers" for item in results_2), "Expected add_integers function in semantic results"

        # Test Case 3: Cleanup database mock records
        print("\n[TEST] Cleaning up ingested mock records...")
        repo_query = supabase_client.table("repositories").select("id").eq("url", test_repo_url).execute()
        if repo_query.data:
            repo_id = repo_query.data[0]["id"]
            supabase_client.table("repositories").delete().eq("id", repo_id).execute()
            print("[TEST] Database cleanup succeeded.")

        print("\n==================================================")
        print("   ALL HYBRID SEARCH RETRIEVAL TESTS PASSED!")
        print("==================================================")

    asyncio.run(run_test())
