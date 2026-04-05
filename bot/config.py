"""
Configuration module for the bot.
Loads environment variables and defines application settings.
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Application configuration class."""
    
    # Bot Configuration
    API_ID = int(os.getenv("API_ID", "0")) or 12345678
    API_HASH = os.getenv("API_HASH", "") or "default_hash"
    BOT_TOKEN = os.getenv("BOT_TOKEN", "") or "default_token"
    
    # Admin Configuration
    ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
    
    # Database Path
    DATABASE_PATH = "data/games_database.db"
    
    # Session String for Pyrogram
    SESSION_STRING = os.getenv("SESSION_STRING", None)
    
    # Indexing Limits
    INDEXING_BATCH_SIZE = 100
    SEARCH_RESULTS_PER_PAGE = 5
    
    # Default Channel Info
    DEFAULT_CHANNEL_INFO = (
        "مرحباً بك في بوت بحث التعريبات والألعاب.\n"
        "نحن نجمع أفضل التعريبات العربية للألعاب."
    )
    
    @classmethod
    def validate(cls):
        """Validate critical configuration values."""
        if cls.API_ID == 12345678:
            raise ValueError("API_ID not configured properly")
        if cls.API_HASH == "default_hash":
            raise ValueError("API_HASH not configured properly")
        if cls.BOT_TOKEN == "default_token":
            raise ValueError("BOT_TOKEN not configured properly")
        if cls.ADMIN_ID == 0:
            raise ValueError("ADMIN_ID not configured properly")


# Export config values for backward compatibility
API_ID = Config.API_ID
API_HASH = Config.API_HASH
BOT_TOKEN = Config.BOT_TOKEN
ADMIN_ID = Config.ADMIN_ID
DATABASE_PATH = Config.DATABASE_PATH
SESSION_STRING = Config.SESSION_STRING
INDEXING_BATCH_SIZE = Config.INDEXING_BATCH_SIZE
SEARCH_RESULTS_PER_PAGE = Config.SEARCH_RESULTS_PER_PAGE
DEFAULT_CHANNEL_INFO = Config.DEFAULT_CHANNEL_INFO
