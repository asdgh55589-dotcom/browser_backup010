import asyncio
import logging
from pyrogram import Client, enums
from pyrogram.errors import FloodWait, ChannelPrivate
from database import get_connection
from utils import parse_post_content, format_post_link, get_media_type, safe_json_dumps
from config import API_ID, API_HASH, SESSION_STRING, INDEXING_BATCH_SIZE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def index_channel_history(app: Client, channel_id: int, category: str):
    """
    Index the history of a specific channel.
    Fetches messages in batches and stores them in the database.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    logger.info(f"Starting indexing for channel {channel_id} ({category})...")
    
    try:
        # Get the last indexed message ID to avoid re-indexing everything
        cursor.execute(
            "SELECT MAX(message_id) FROM messages WHERE channel_id = ?", 
            (channel_id,)
        )
        result = cursor.fetchone()
        last_indexed_id = result[0] if result and result[0] else 0
        
        logger.info(f"Last indexed ID for {channel_id}: {last_indexed_id}")
        
        # Fetch messages starting from the last indexed + 1
        # We iterate upwards (newest first) or downwards? 
        # Usually history indexing goes backwards from newest to oldest, 
        # but to keep IDs sequential, let's fetch from last_indexed_id + 1 upwards.
        # However, Telegram API fetches are usually offset-based from the top.
        # Strategy: Fetch recent messages, check if we have them.
        
        # Better approach for full history: Iterate from latest down to 1.
        # But since we might have gaps, let's just grab the latest batch and check existence.
        
        offset_id = 0 # Start from the very latest
        limit = INDEXING_BATCH_SIZE
        added_count = 0
        skipped_count = 0
        
        while True:
            messages_added_in_batch = False
            
            async for message in app.get_chat_history(channel_id, limit=limit, offset_id=offset_id):
                # Check if already exists
                cursor.execute("SELECT 1 FROM messages WHERE message_id = ?", (message.id,))
                if cursor.fetchone():
                    skipped_count += 1
                    # Since we are going backwards (newest first), if we hit an existing one, 
                    # we can technically stop IF we assume no gaps. But gaps exist.
                    # So we continue until we hit a block of existing ones or limit.
                    continue
                
                # Process message
                text = message.text or message.caption or ""
                parsed_title, hashtags = parse_post_content(text)
                media_type = get_media_type(message)
                post_link = format_post_link(channel_id, message.id)
                
                try:
                    cursor.execute("""
                        INSERT INTO messages (message_id, channel_id, category, parsed_title, text_content, media_type, post_link, hashtags)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (message.id, channel_id, category, parsed_title, text, media_type, post_link, safe_json_dumps(hashtags)))
                    added_count += 1
                    messages_added_in_batch = True
                except Exception as e:
                    logger.error(f"Error inserting message {message.id}: {e}")
                
                # Update offset for next iteration (we want messages older than this one)
                offset_id = message.id
            
            # Commit every batch
            conn.commit()
            
            if not messages_added_in_batch or len([m async for m in app.get_chat_history(channel_id, limit=1, offset_id=offset_id)]) == 0:
                # If we didn't add anything or reached the end of chat
                break
                
            logger.info(f"Batch processed. Added: {added_count}, Skipped: {skipped_count}. Continuing...")
            
            # Small delay to avoid hitting rate limits hard during indexing
            await asyncio.sleep(1)
            
    except ChannelPrivate:
        logger.error(f"Cannot access channel {channel_id}. Make sure the bot is an admin or user client is a member.")
    except FloodWait as e:
        logger.warning(f"FloodWait: Sleeping for {e.value} seconds...")
        await asyncio.sleep(e.value)
        # Recursive call to resume after sleep (simplified handling)
        await index_channel_history(app, channel_id, category)
    except Exception as e:
        logger.error(f"Unexpected error indexing {channel_id}: {e}")
    finally:
        conn.close()
        logger.info(f"Finished indexing channel {channel_id}. Total Added: {added_count}, Skipped: {skipped_count}")

async def start_indexing(app: Client):
    """Main function to trigger indexing for all configured channels."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Fetch PC channels
    cursor.execute("SELECT value FROM admin_settings WHERE key = 'pc_channels'")
    pc_res = cursor.fetchone()
    pc_channels = []
    if pc_res:
        import json
        try: pc_channels = json.loads(pc_res[0])
        except: pass

    # Fetch PS channels
    cursor.execute("SELECT value FROM admin_settings WHERE key = 'ps_channels'")
    ps_res = cursor.fetchone()
    ps_channels = []
    if ps_res:
        import json
        try: ps_channels = json.loads(ps_res[0])
        except: pass
    
    conn.close()
    
    logger.info(f"Channels to index - PC: {pc_channels}, PS: {ps_channels}")
    
    for ch_id in pc_channels:
        await index_channel_history(app, ch_id, "PC")
        
    for ch_id in ps_channels:
        await index_channel_history(app, ch_id, "PS")

if __name__ == "__main__":
    # Standalone execution for testing indexing
    app = Client(
        "indexer_session",
        api_id=API_ID,
        api_hash=API_HASH,
        session_string=SESSION_STRING
    )
    
    async def main():
        await app.start()
        await start_indexing(app)
        await app.stop()
        
    asyncio.run(main())
