import os
from dotenv import load_dotenv

# Load variables from the .env file into the system's environment
load_dotenv()

class Settings:
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# Create a global instance of our settings to use throughout the app
settings = Settings()
