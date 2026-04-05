"""
Indexing service for bulk channel history indexing.
"""

import asyncio
import logging
from pyrogram import Client
from pyrogram.errors import FloodWait, ChannelPrivate

from bot.models.database import DatabaseManager
from bot.utils.helpers import parse_post_content, format_post_link, get_media_type, safe_json_dumps
from bot.config import INDEXING_BATCH_SIZE

logger = logging.getLogger(__name__)


class IndexingService:
    """Service for indexing channel message history."""
    
    def __init__(self, client: Client):
        self.client = client
        self.batch_size = INDEXING_BATCH_SIZE
    
    async def index_channel_history(self, channel_id: int, category: str):
        """
        Index the history of a specific channel.
        Fetches messages in batches and stores them in the database.
        """
        logger.info(f"Starting indexing for channel {channel_id} ({category})...")
        
        try:
            offset_id = 0
            added_count = 0
            skipped_count = 0
            
            while True:
                messages_added_in_batch = False
                
                async for message in self.client.get_chat_history(
                    channel_id, 
                    limit=self.batch_size, 
                    offset_id=offset_id
                ):
                    if DatabaseManager.message_exists(message.id):
                        skipped_count += 1
                        continue
                    
                    text = message.text or message.caption or ""
                    parsed_title, hashtags = parse_post_content(text)
                    media_type = get_media_type(message)
                    post_link = format_post_link(channel_id, message.id)
                    
                    message_data = {
                        'message_id': message.id,
                        'channel_id': channel_id,
                        'category': category,
                        'parsed_title': parsed_title,
                        'text_content': text,
                        'media_type': media_type,
                        'post_link': post_link,
                        'hashtags': safe_json_dumps(hashtags)
                    }
                    
                    try:
                        DatabaseManager.insert_message(message_data)
                        added_count += 1
                        messages_added_in_batch = True
                    except Exception as e:
                        logger.error(f"Error inserting message {message.id}: {e}")
                    
                    offset_id = message.id
                
                if not messages_added_in_batch:
                    break
                
                logger.info(f"Batch processed. Added: {added_count}, Skipped: {skipped_count}. Continuing...")
                await asyncio.sleep(1)
            
            logger.info(f"Finished indexing channel {channel_id}. Total Added: {added_count}, Skipped: {skipped_count}")
            
        except ChannelPrivate:
            logger.error(f"Cannot access channel {channel_id}. Make sure the bot/user is a member.")
        except FloodWait as e:
            logger.warning(f"FloodWait: Sleeping for {e.value} seconds...")
            await asyncio.sleep(e.value)
            await self.index_channel_history(channel_id, category)
        except Exception as e:
            logger.error(f"Unexpected error indexing {channel_id}: {e}")
    
    async def start_indexing(self):
        """Main function to trigger indexing for all configured channels."""
        pc_channels = DatabaseManager.get_channel_settings('pc')
        ps_channels = DatabaseManager.get_channel_settings('ps')
        
        logger.info(f"Channels to index - PC: {pc_channels}, PS: {ps_channels}")
        
        for ch_id in pc_channels:
            await self.index_channel_history(ch_id, "PC")
        
        for ch_id in ps_channels:
            await self.index_channel_history(ch_id, "PS")
        
        logger.info("Indexing completed.")
