"""
Handler registration module.
Registers all bot handlers with the Pyrogram client.
"""

import logging
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineQuery

from bot.handlers.commands import (
    handle_start,
    handle_admin,
    handle_callback,
    handle_text_message,
    handle_inline_query,
)
from bot.services.channel_listener import ChannelListener

logger = logging.getLogger(__name__)


def register_handlers(app: Client):
    """Register all bot handlers."""
    
    # Command handlers
    @app.on_message(filters.command("start") & filters.private)
    async def start_handler(client: Client, message: Message):
        await handle_start(client, message)
    
    @app.on_message(filters.command("admin") & filters.private)
    async def admin_handler(client: Client, message: Message):
        await handle_admin(client, message)
    
    # Callback query handler
    @app.on_callback_query()
    async def callback_handler(client: Client, query: CallbackQuery):
        await handle_callback(client, query)
    
    # Text message handler (for search and admin input)
    @app.on_message(filters.private & filters.text)
    async def text_handler(client: Client, message: Message):
        await handle_text_message(client, message)
    
    # Inline query handler
    @app.on_inline_query()
    async def inline_handler(client: Client, query: InlineQuery):
        await handle_inline_query(client, query)
    
    # Channel message listener (for real-time indexing)
    channel_listener = ChannelListener()
    
    @app.on_message(filters.channel)
    async def channel_handler(client: Client, message: Message):
        await channel_listener.handle_channel_message(client, message)
    
    logger.info("All handlers registered successfully.")
