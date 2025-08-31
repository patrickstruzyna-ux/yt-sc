import sqlite3
import os
import json
from datetime import datetime

class DatabaseHandler:
    def __init__(self, db_path="c:\\database\\database.sqlite"):
        # Ensure directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Updated table structure
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS processed_videos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    youtube_id TEXT,
                    youtube_url TEXT,
                    original_video_path TEXT,
                    subtitle_path TEXT,
                    segment_path TEXT,
                    processing_date TIMESTAMP,
                    chat_id TEXT
                )
            ''')
            
            conn.commit()
    
    def add_processed_video(self, youtube_url, youtube_id, original_path, subtitle_path, 
                          segment_path):
        """Add a new processed video entry to the database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO processed_videos (
                    youtube_id,
                    youtube_url,
                    original_video_path,
                    subtitle_path,
                    segment_path,
                    processing_date,
                    chat_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                youtube_id,
                youtube_url,
                original_path,
                subtitle_path,
                segment_path,
                datetime.now().isoformat(),
                None  # chat_id is initially NULL
            ))
            
            conn.commit()
            return cursor.lastrowid

    def get_video_entry(self, entry_id):
        """Get a video entry by its ID."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, youtube_id, youtube_url, original_video_path, 
                       subtitle_path, segment_path, processing_date, chat_id
                FROM processed_videos 
                WHERE id = ?
            ''', (entry_id,))
            return cursor.fetchone()

