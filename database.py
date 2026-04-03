import sqlite3
from config import DATABASE_PATH, DEFAULT_CHANNEL_INFO

def get_connection():
    """Get a database connection with row factory enabled."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database with required tables and FTS5 virtual table."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Create the main messages table (to store metadata and links)
    # We use a standard table for structured data
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            message_id INTEGER PRIMARY KEY,
            channel_id INTEGER NOT NULL,
            category TEXT NOT NULL, -- 'PC' or 'PS'
            parsed_title TEXT NOT NULL, -- The extracted game title
            text_content TEXT, -- Full text content
            media_type TEXT, -- 'photo', 'video', 'document', 'none'
            post_link TEXT NOT NULL, -- https://t.me/c/.../msg_id
            hashtags TEXT, -- JSON string or comma-separated list
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 2. Create the FTS5 Virtual Table for fast full-text search
    # This table mirrors the content we want to search. 
    # We link it back to the main table using message_id.
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
            parsed_title,
            text_content,
            hashtags,
            content='messages',
            content_rowid='message_id'
        )
    """)

    # 3. Create triggers to keep FTS5 table in sync with the main table
    # Trigger for INSERT
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
            INSERT INTO messages_fts(rowid, parsed_title, text_content, hashtags)
            VALUES (new.message_id, new.parsed_title, new.text_content, new.hashtags);
        END;
    """)

    # Trigger for DELETE
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
            INSERT INTO messages_fts(messages_fts, rowid, parsed_title, text_content, hashtags)
            VALUES('delete', old.message_id, old.parsed_title, old.text_content, old.hashtags);
        END;
    """)

    # Trigger for UPDATE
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

    # Insert default settings if they don't exist
    settings = [
        ('pc_channels', '[]'),  # List of channel IDs for PC
        ('ps_channels', '[]'),  # List of channel IDs for PS
        ('channel_info', DEFAULT_CHANNEL_INFO)
    ]
    
    cursor.executemany("""
        INSERT OR IGNORE INTO admin_settings (key, value) VALUES (?, ?)
    """, settings)

    conn.commit()
    conn.close()
    print("Database initialized successfully with FTS5 support.")

if __name__ == "__main__":
    init_db()
