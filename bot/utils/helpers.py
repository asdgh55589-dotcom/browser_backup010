"""
Utility functions for text processing, pagination, and data handling.
"""

import re
import json
from typing import List, Tuple, Optional, Dict, Any


def parse_post_content(text: str) -> Tuple[str, List[str]]:
    """
    Analyze the post text to extract the title and hashtags.
    
    Expected Title Format:
    🎮 اسم اللعبة: [Name]
    👾 اسم بالعربي: [Name]
    
    Returns:
        tuple: (parsed_title, list_of_hashtags)
    """
    if not text:
        return "عنوان غير معروف", []

    lines = text.split('\n')
    title_lines = []
    hashtags = []

    found_game_line = False
    found_arabic_line = True

    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if "🎮" in line and ("اسم اللعبة" in line or ":" in line):
            title_lines.append(line)
            found_game_line = True
        elif "👾" in line and ("اسم بالعربي" in line or ":" in line):
            title_lines.append(line)
            found_arabic_line = True
        
        if found_game_line and found_arabic_line:
            break
        elif len(title_lines) >= 2:
            break
            
    if len(title_lines) < 2:
        clean_lines = [l.strip() for l in lines if l.strip()]
        title_lines = clean_lines[:2]

    parsed_title = "\n".join(title_lines) if title_lines else "عنوان غير معروف"

    hashtag_pattern = r"#(\w+)"
    found_tags = re.findall(hashtag_pattern, text)
    hashtags = list(set([f"#{tag}" for tag in found_tags]))

    return parsed_title, hashtags


def format_post_link(channel_id: int, message_id: int, is_public: bool = False) -> str:
    """
    Generate a valid Telegram post link.
    
    Args:
        channel_id: Can be negative for private channels/supergroups
        message_id: The message ID
        is_public: Whether the channel is public
        
    Returns:
        str: Telegram post URL
    """
    if str(channel_id).startswith("-100"):
        clean_id = str(channel_id)[4:]
        return f"https://t.me/c/{clean_id}/{message_id}"
    elif channel_id < 0:
        clean_id = str(channel_id).replace("-", "")
        return f"https://t.me/c/{clean_id}/{message_id}"
    else:
        return f"https://t.me/c/{channel_id}/{message_id}"


def paginate_results(
    results: List[Dict[str, Any]], 
    page: int, 
    per_page: int
) -> Tuple[List[Dict[str, Any]], int, int]:
    """
    Paginate a list of results.
    
    Args:
        results: List of result dictionaries
        page: Current page number (1-indexed)
        per_page: Number of items per page
        
    Returns:
        tuple: (current_page_results, total_pages, total_count)
    """
    total_count = len(results)
    total_pages = (total_count + per_page - 1) // per_page
    
    if page < 1:
        page = 1
    if page > total_pages and total_pages > 0:
        page = total_pages
        
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    
    return results[start_index:end_index], total_pages, total_count


def get_media_type(message) -> str:
    """
    Determine the media type of a Pyrogram message object.
    
    Args:
        message: Pyrogram Message object
        
    Returns:
        str: Media type ('photo', 'video', 'document', 'audio', 'none')
    """
    if message.photo:
        return "photo"
    elif message.video:
        return "video"
    elif message.document:
        return "document"
    elif message.audio:
        return "audio"
    else:
        return "none"


def safe_json_dumps(obj: Any) -> str:
    """Safely dump an object to a JSON string."""
    try:
        return json.dumps(obj, ensure_ascii=False)
    except Exception:
        return "[]"


def safe_json_loads(s: str) -> Any:
    """Safely load a JSON string."""
    try:
        return json.loads(s)
    except Exception:
        return []


def truncate_text(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Truncate text to a maximum length.
    
    Args:
        text: Text to truncate
        max_length: Maximum length
        suffix: Suffix to add when truncated
        
    Returns:
        str: Truncated text
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix
