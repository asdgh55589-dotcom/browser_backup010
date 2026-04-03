"""
Main entry point for AniBot Premium.
Initializes bot, database, and all handlers.
"""
import asyncio
import logging
from telegram import Update, BotCommand
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    InlineQueryHandler,
    ContextTypes,
    filters
)

from config import settings
from database.session import init_db, close_db
from handlers.commands import setup_command_handlers
from handlers.callbacks import setup_callback_handlers
from handlers.inline import setup_inline_handlers
from handlers.voice import setup_voice_handlers
from handlers.admin import setup_admin_handlers
from middlewares.error_handler import ErrorHandlerMiddleware, RateLimitMiddleware
from services.scheduler import scheduler_service
from keyboards.reply import get_main_menu


# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, settings.log_level.upper()),
    handlers=[
        logging.FileHandler(settings.log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


async def start_bot():
    """Initialize and start the bot."""
    
    # Initialize database
    logger.info("Initializing database...")
    await init_db()
    logger.info("Database initialized successfully!")
    
    # Build application
    # تم تصحيح الخطأ هنا عبر إزالة علامة = واستخدام الطريقة الصحيحة لبناء التطبيق
    application = (
        ApplicationBuilder()
        .token(settings.telegram_bot_token)
        .drop_pending_updates(True)  # Skip pending updates on startup
        .build()
    )
    
    # Add middlewares
    application.add_handler(ErrorHandlerMiddleware())
    application.add_handler(RateLimitMiddleware())
    
    # Setup handlers
    logger.info("Setting up command handlers...")
    setup_command_handlers(application)
    
    logger.info("Setting up callback handlers...")
    setup_callback_handlers(application)
    
    logger.info("Setting up inline handlers...")
    setup_inline_handlers(application)
    
    if settings.enable_voice_search:
        logger.info("Setting up voice handlers...")
        setup_voice_handlers(application)
    
    if settings.enable_admin_panel and settings.admin_ids_set:
        logger.info("Setting up admin handlers...")
        setup_admin_handlers(application)
    
    # Setup error handler
    application.add_error_handler(global_error_handler)
    
    # Set bot commands
    await set_bot_commands(application.bot)
    
    # Start scheduler
    logger.info("Starting scheduler...")
    await scheduler_service.start()
    
    # Start bot
    logger.info("Starting bot...")
    
    if settings.is_webhook_mode:
        # Webhook mode for production
        await application.bot.set_webhook(
            url=f"{settings.webhook_host}{settings.webhook_path}",
            allowed_updates=['message', 'callback_query', 'inline_query']
        )
        logger.info(f"Webhook set to {settings.webhook_host}{settings.webhook_path}")
        
        # Run webhook server
        application.run_webhook(
            listen='0.0.0.0',
            port=settings.webhook_port,
            url_path=settings.webhook_path,
            webhook_url=f"{settings.webhook_host}{settings.webhook_path}"
        )
    else:
        # Polling mode for development
        logger.info("Running in polling mode...")
        await application.start()
        # تحديد التحديثات المسموحة يتم هنا في نسخة V20+
        await application.updater.start_polling(allowed_updates=['message', 'callback_query', 'inline_query'])
        
        # Keep running
        while True:
            await asyncio.sleep(1)


async def stop_bot():
    """Cleanup and stop the bot."""
    logger.info("Stopping bot...")
    
    # Stop scheduler
    await scheduler_service.stop()
    
    # Close database connections
    await close_db()
    
    logger.info("Bot stopped successfully!")


async def global_error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Global error handler for uncaught exceptions."""
    logger.error(f"Exception while handling an update: {context.error}")
    
    # Notify user if possible
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ An unexpected error occurred.\n"
                "Please try again later."
            )
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")


async def set_bot_commands(bot):
    """Set bot command menu."""
    commands = [
        BotCommand("start", "🚀 Start the bot"),
        BotCommand("search", "🔍 Search for anime/manga"),
        BotCommand("favorites", "⭐ View your favorites"),
        BotCommand("random", "🎲 Get random recommendation"),
        BotCommand("trending", "🔥 See what's trending"),
        BotCommand("seasonal", "📺 Current season anime"),
        BotCommand("calendar", "📅 Airing schedule"),
        BotCommand("settings", "⚙️ Bot settings"),
        BotCommand("help", "❓ Help & information"),
        BotCommand("profile", "👤 Your profile stats")
    ]
    
    if settings.enable_admin_panel and settings.admin_ids_set:
        commands.append(BotCommand("admin", "🔧 Admin panel"))
    
    await bot.set_my_commands(commands)


async def post_init(application):
    """Post-initialization hook."""
    logger.info("Bot is ready! Press Ctrl+C to exit.")


if __name__ == "__main__":
    try:
        logger.info("=" * 50)
        logger.info("🤖 AniBot Premium Starting...")
        logger.info("=" * 50)
        
        asyncio.run(start_bot())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        asyncio.run(stop_bot())
