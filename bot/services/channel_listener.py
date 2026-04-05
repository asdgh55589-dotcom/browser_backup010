"""
Channel listener service for real-time message indexing.
"""

import logging
from pyrogram import Client, filters
from pyrogram.types import Message

from bot.models.database import DatabaseManager
from bot.utils.helpers import parse_post_content, format_post_link, get_media_type, safe_json_dumps

logger = logging.getLogger(__name__)


class ChannelListener:
    """Handles incoming channel messages for indexing."""
    
    def __init__(self):
        self._pc_channels = []
        self._ps_channels = []
        self._load_channels()
    
    def _load_channels(self):
        """Load channel settings from database."""
        self._pc_channels = DatabaseManager.get_channel_settings('pc')
        self._ps_channels = DatabaseManager.get_channel_settings('ps')
        logger.info(f"Loaded channels - PC: {self._pc_channels}, PS: {self._ps_channels}")
    
    async def handle_channel_message(self, client: Client, message: Message):
        """
        Listen to new messages in channels where the bot is present.
        Indexes messages from configured channels.
        """
        # Reload channels periodically to pick up admin changes
        if message.id % 100 == 0:  # Every 100 messages
            self._load_channels()
        
        category = None
        if message.chat.id in self._pc_channels:
            category = "PC"
        elif message.chat.id in self._ps_channels:
            category = "PS"
        
        if category:
            await self._index_message(message, category)
    
    async def _index_message(self, message: Message, category: str):
        """Index a single message."""
        try:
            text = message.text or message.caption or ""
            parsed_title, hashtags = parse_post_content(text)
            media_type = get_media_type(message)
            post_link = format_post_link(message.chat.id, message.id)
            
            message_data = {
                'message_id': message.id,
                'channel_id': message.chat.id,
                'category': category,
                'parsed_title': parsed_title,
                'text_content': text,
                'media_type': media_type,
                'post_link': post_link,
                'hashtags': safe_json_dumps(hashtags)
            }
            
            DatabaseManager.insert_message(message_data)
            logger.info(f"Indexed new message {message.id} from {message.chat.id}")
            
        except Exception as e:
            logger.error(f"Error indexing message {message.id}: {e}")
