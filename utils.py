import re
import json
from typing import List, Tuple, Optional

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

    # Extract first two lines for the title if they match the pattern or just take first two non-empty
    # We look specifically for the emoji patterns mentioned
    found_game_line = False
    found_arabic_line = False

    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Check for specific game title patterns
        if "🎮" in line and ("اسم اللعبة" in line or ":" in line):
            title_lines.append(line)
            found_game_line = True
        elif "👾" in line and ("اسم بالعربي" in line or ":" in line):
            title_lines.append(line)
            found_arabic_line = True
        
        # Stop adding to title if we have both or if we hit a line that isn't part of the header
        if found_game_line and found_arabic_line:
            break
        elif len(title_lines) >= 2:
            break
            
    # Fallback: If specific patterns aren't found, take the first two non-empty lines
    if len(title_lines) < 2:
        clean_lines = [l.strip() for l in lines if l.strip()]
        title_lines = clean_lines[:2]

    parsed_title = "\n".join(title_lines) if title_lines else "عنوان غير معروف"

    # Extract Hashtags using Regex
    # Matches # followed by Arabic, English, numbers, or underscores
    hashtag_pattern = r"#(\w+)"
    found_tags = re.findall(hashtag_pattern, text)
    
    # Clean and unique hashtags
    hashtags = list(set([f"#{tag}" for tag in found_tags]))

    return parsed_title, hashtags

def format_post_link(channel_id: int, message_id: int, is_public: bool = False) -> str:
    """
    Generate a valid Telegram post link.
    channel_id: Can be negative for private channels/supergroups (e.g., -100123456789)
    """
    # If channel_id is negative (common for supergroups via API), remove the -100 prefix for the URL
    # Format: https://t.me/c/chat_id_without_-100/message_id
    if str(channel_id).startswith("-100"):
        clean_id = str(channel_id)[4:] # Remove -100
        return f"https://t.me/c/{clean_id}/{message_id}"
    elif channel_id < 0:
        # Handle other negative IDs if necessary, though -100 is standard for supergroups
        clean_id = str(channel_id).replace("-", "")
        return f"https://t.me/c/{clean_id}/{message_id}"
    else:
        # Public username based links usually require the username, not ID. 
        # Assuming we are dealing with private channels linked via ID here.
        return f"https://t.me/c/{channel_id}/{message_id}"

def paginate_results(results: List[dict], page: int, per_page: int) -> Tuple[List[dict], int, int]:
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
    """Determine the media type of a Pyrogram message object."""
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

def safe_json_dumps(obj: List[str]) -> str:
    """Safely dump a list to a JSON string."""
    try:
        return json.dumps(obj)
    except Exception:
        return "[]"

def safe_json_loads(s: str) -> List[str]:
    """Safely load a JSON string to a list."""
    try:
        return json.loads(s)
    except Exception:
        return []
