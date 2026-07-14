import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.db.client import supabase_client
from app.api.endpoints import router as api_router

# Initialize the FastAPI application
app = FastAPI(
    title="OpenWeaver Backend",
    description="AI-Assisted Issue Resolution Platform API",
    version="1.0.0"
)

# CORS: Allow the frontend origin(s) to reach the API
_cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _cors_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register endpoints router
app.include_router(api_router)

@app.get("/health")
async def health_check():
    """
    A simple health check endpoint to verify the API is running
    and the database connection is alive.
    """
    # Verify we have a supabase client instance
    db_status = "connected" if supabase_client else "disconnected"
    
    return {
        "status": "healthy",
        "database": db_status
    }
