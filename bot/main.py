"""
Main entry point for the Telegram Search Bot.
"""

import logging
from pyrogram import Client

from bot.config import Config, API_ID, API_HASH, BOT_TOKEN, SESSION_STRING, DATABASE_PATH
from bot.models.database import DatabaseManager
from bot.handlers import register_handlers

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_bot() -> Client:
    """Create and configure the Pyrogram Client."""
    return Client(
        "games_search_bot",
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=BOT_TOKEN,
        session_string=SESSION_STRING
    )


def main():
    """Main entry point."""
    try:
        # Validate configuration
        Config.validate()
        
        # Initialize database
        logger.info("Initializing database...")
        DatabaseManager.init_db()
        
        # Create bot client
        logger.info("Creating bot client...")
        app = create_bot()
        
        # Register handlers
        logger.info("Registering handlers...")
        register_handlers(app)
        
        # Start the bot
        logger.info("Starting bot...")
        app.run()
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file and ensure all required variables are set.")
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        raise


if __name__ == "__main__":
    main()
