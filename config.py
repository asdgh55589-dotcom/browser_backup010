import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Bot Configuration
API_ID = int(os.getenv("API_ID", "0")) or 12345678  # Default placeholder if env is empty
API_HASH = os.getenv("API_HASH", "") or "default_hash"
BOT_TOKEN = os.getenv("BOT_TOKEN", "") or "default_token"

# Admin Configuration
# Replace with your actual Telegram User ID (integer)
ADMIN_ID = int(os.getenv("ADMIN_ID", "0")) 

# Database Path
DATABASE_PATH = "games_database.db"

# Session String for Pyrogram (Optional but recommended for stability on PythonAnywhere)
# You can generate this by running a small script locally using pyrogram.session.string
SESSION_STRING = os.getenv("SESSION_STRING", None)

# Indexing Limits
INDEXING_BATCH_SIZE = 100  # Number of messages to fetch per batch during indexing
SEARCH_RESULTS_PER_PAGE = 5  # Max results per page in search

# Default Channel Info (Will be overridden by DB)
DEFAULT_CHANNEL_INFO = "مرحباً بك في بوت بحث التعريبات والألعاب.\nنحن نجمع أفضل التعريبات العربية للألعاب."
