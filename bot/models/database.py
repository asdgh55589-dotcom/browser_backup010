"""
Database models and connection management.
Handles SQLite database operations with FTS5 support.
"""

import sqlite3
from typing import Optional, List, Dict, Any
from bot.config import DATABASE_PATH, DEFAULT_CHANNEL_INFO


def get_connection() -> sqlite3.Connection:
    """Get a database connection with row factory enabled."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class DatabaseManager:
    """Manages database operations and schema."""
    
    @staticmethod
    def init_db() -> None:
        """Initialize the database with required tables and FTS5 virtual table."""
        conn = get_connection()
        cursor = conn.cursor()

        # 1. Create the main messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                message_id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                parsed_title TEXT NOT NULL,
                text_content TEXT,
                media_type TEXT,
                post_link TEXT NOT NULL,
                hashtags TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Create the FTS5 Virtual Table for fast full-text search
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                parsed_title,
                text_content,
                hashtags,
                content='messages',
                content_rowid='message_id'
            )
        """)

        # 3. Create triggers to keep FTS5 table in sync
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
                INSERT INTO messages_fts(rowid, parsed_title, text_content, hashtags)
                VALUES (new.message_id, new.parsed_title, new.text_content, new.hashtags);
            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
                INSERT INTO messages_fts(messages_fts, rowid, parsed_title, text_content, hashtags)
                VALUES('delete', old.message_id, old.parsed_title, old.text_content, old.hashtags);
            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS messages_au AFTER UPDATE ON messages BEGIN
                INSERT INTO messages_fts(messages_fts, rowid, parsed_title, text_content, hashtags)
                VALUES('delete', old.message_id, old.parsed_title, old.text_content, old.hashtags);
                INSERT INTO messages_fts(rowid, parsed_title, text_content, hashtags)
                VALUES (new.message_id, new.parsed_title, new.text_content, new.hashtags);
            END;
        """)

        # 4. Create admin_settings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        # Insert default settings
        settings = [
            ('pc_channels', '[]'),
            ('ps_channels', '[]'),
            ('channel_info', DEFAULT_CHANNEL_INFO)
        ]
        
        cursor.executemany("""
            INSERT OR IGNORE INTO admin_settings (key, value) VALUES (?, ?)
        """, settings)

        conn.commit()
        conn.close()
        print("Database initialized successfully with FTS5 support.")

    @staticmethod
    def get_channel_settings(channel_type: str) -> List[int]:
        """Get channel IDs for a specific type (pc or ps)."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT value FROM admin_settings WHERE key = ?",
            (f'{channel_type}_channels',)
        )
        result = cursor.fetchone()
        conn.close()
        
        if result:
            import json
            try:
                return json.loads(result[0])
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    @staticmethod
    def update_channel_settings(channel_type: str, channel_ids: List[int]) -> None:
        """Update channel IDs for a specific type."""
        import json
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "UPDATE admin_settings SET value = ? WHERE key = ?",
            (json.dumps(channel_ids), f'{channel_type}_channels')
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_channel_info() -> str:
        """Get the channel info text."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT value FROM admin_settings WHERE key = 'channel_info'")
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else DEFAULT_CHANNEL_INFO

    @staticmethod
    def update_channel_info(info_text: str) -> None:
        """Update the channel info text."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "UPDATE admin_settings SET value = ? WHERE key = 'channel_info'",
            (info_text,)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def search_messages(query: str, category: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Search messages using FTS5."""
        conn = get_connection()
        cursor = conn.cursor()
        
        fts_query = query.replace('"', '""')
        
        sql = """
            SELECT m.message_id, m.parsed_title, m.post_link, m.category 
            FROM messages_fts fts
            JOIN messages m ON fts.rowid = m.message_id
            WHERE fts MATCH ? AND m.category = ?
            ORDER BY rank
            LIMIT ?
        """
        cursor.execute(sql, (fts_query, category, limit))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results

    @staticmethod
    def search_by_tag(tag: str, limit: int = 200) -> List[Dict[str, Any]]:
        """Search messages by hashtag."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT message_id, parsed_title, post_link, category 
            FROM messages 
            WHERE hashtags LIKE ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (f'%"{tag}"%', limit))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results

    @staticmethod
    def get_popular_tags(limit: int = 20) -> List[tuple]:
        """Get popular hashtags from recent messages."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT hashtags FROM messages ORDER BY created_at DESC LIMIT 200")
        rows = cursor.fetchall()
        conn.close()
        
        import json
        all_tags = {}
        for row in rows:
            tags = json.loads(row[0]) if row[0] else []
            for tag in tags:
                all_tags[tag] = all_tags.get(tag, 0) + 1
        
        sorted_tags = sorted(all_tags.items(), key=lambda x: x[1], reverse=True)[:limit]
        return sorted_tags

    @staticmethod
    def message_exists(message_id: int) -> bool:
        """Check if a message exists in the database."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT 1 FROM messages WHERE message_id = ?", (message_id,))
        result = cursor.fetchone()
        conn.close()
        
        return result is not None

    @staticmethod
    def insert_message(message_data: Dict[str, Any]) -> None:
        """Insert or update a message in the database."""
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO messages 
                (message_id, channel_id, category, parsed_title, text_content, media_type, post_link, hashtags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                message_data['message_id'],
                message_data['channel_id'],
                message_data['category'],
                message_data['parsed_title'],
                message_data['text_content'],
                message_data['media_type'],
                message_data['post_link'],
                message_data['hashtags']
            ))
            conn.commit()
        except Exception as e:
            raise e
        finally:
            conn.close()


# Backward compatibility functions
init_db = DatabaseManager.init_db
get_connection = get_connection
