import os
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables from .env file
load_dotenv()

# Read Supabase credentials from environment variables
SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")

def get_supabase_client() -> Client:
    """
    Initialize and return the official Supabase client instance.
    Validates that SUPABASE_URL and SUPABASE_KEY are properly configured.
    """
    if not SUPABASE_URL or not SUPABASE_KEY or SUPABASE_URL.startswith("https://your-project-id"):
        # Graceful warning / check for missing or placeholder credentials
        print("Warning: SUPABASE_URL or SUPABASE_KEY is missing or using placeholder values.")
    
    return create_client(SUPABASE_URL, SUPABASE_KEY)

# Singleton Supabase client instance used across the application
supabase: Client = get_supabase_client()
