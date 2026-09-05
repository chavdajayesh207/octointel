"""
Octo Intelligence Engine - Storage Manager
Handles MongoDB Atlas for raw data/deduplication and SQLite for web-ready articles.
"""

import hashlib
import os
import sqlite3
from datetime import datetime, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv
from database import add_news, get_db_path

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
MONGO_URI = os.environ.get("MONGO_URI", "mongodb+srv://210305105108_db_user:DQZKUXdKiN2lCpv9@cluster0.u9plso6.mongodb.net/?appName=Cluster0")
DB_NAME = "octo_intelligence"
COLLECTION_RAW = "raw_intelligence"
COLLECTION_DEDUP = "dedup_history"

class StorageManager:
    def __init__(self):
        try:
            self.mongo_client = MongoClient(MONGO_URI)
            self.mongo_db = self.mongo_client[DB_NAME]
            self.raw_col = self.mongo_db[COLLECTION_RAW]
            self.dedup_col = self.mongo_db[COLLECTION_DEDUP]
            # Ensure indexes for performance
            self.dedup_col.create_index("hash", unique=True)
            print("[Storage] connected to MongoDB Atlas.")
        except Exception as e:
            print(f"[Storage] MongoDB connection error: {e}")
            self.mongo_db = None

    def generate_hash(self, title, url):
        """Generate SHA-256 hash of title and URL to prevent duplicates."""
        base = f"{title or ''}|{url or ''}".strip().lower()
        return hashlib.sha256(base.encode()).hexdigest()

    def is_duplicate(self, title, url):
        """Check if the article exists in the deduplication history."""
        if self.mongo_db is not None:
            article_hash = self.generate_hash(title, url)
            try:
                exists = self.dedup_col.find_one({"hash": article_hash})
                if exists is not None:
                    return True
            except Exception as e:
                print(f"[Storage] MongoDB query error: {e}")
        
        # Fallback: check SQLite database for duplicate
        from database import find_duplicate_news
        return find_duplicate_news(title, url) is not None

    def save_raw(self, data):
        """Save raw intelligence data to MongoDB."""
        if self.mongo_db is None:
            return
        
        data['ingested_at'] = datetime.utcnow()
        try:
            self.raw_col.insert_one(data)
        except Exception as e:
            print(f"[Storage] Error saving raw data: {e}")

    def cleanup_old_raw_data(self, days=1):
        """Delete raw intelligence items older than the specified days."""
        if self.mongo_db is None:
            return
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        try:
            result = self.raw_col.delete_many({"ingested_at": {"$lt": cutoff}})
            if result.deleted_count > 0:
                print(f"[Storage] Cleaned up {result.deleted_count} old raw items from MongoDB.")
        except Exception as e:
            print(f"[Storage] MongoDB cleanup error: {e}")

    def save_processed(self, article):
        """
        Save processed intelligence to SQLite (for frontend) 
        and record hash in MongoDB (for dedup).
        """
        # 1. Save to SQLite for immediate frontend display
        try:
            article_id = add_news(
                title=article.get('title'),
                content=article.get('content'),
                description=article.get('description'),
                source=article.get('source'),
                url=article.get('url'),
                image=article.get('image'),
                category=article.get('category'),
                ai_impact=article.get('ai_impact'),
                ai_sentiment=article.get('ai_sentiment'),
                ai_action=article.get('ai_action'),
                ai_sectors=article.get('ai_sectors'),
                ai_confidence=article.get('ai_confidence'),
                ai_reasoning=article.get('ai_reasoning'),
                octo_score=article.get('octo_score'),
                trend_intensity=article.get('trend_intensity'),
                ai_summary=article.get('ai_summary'),
                ai_bullets=article.get('ai_bullets'),
                ai_outlook=article.get('ai_outlook'),
                check_duplicates=False # We handle dedup ourselves
            )
        except Exception as e:
            print(f"[Storage] SQLite save error: {e}")
            return None

        # 2. Record hash in MongoDB to prevent future duplicates
        if self.mongo_db is not None:
            article_hash = self.generate_hash(article.get('title'), article.get('url'))
            try:
                self.dedup_col.insert_one({
                    "hash": article_hash,
                    "title": article.get('title'),
                    "url": article.get('url'),
                    "saved_at": datetime.utcnow()
                })
            except Exception as e:
                # Might trigger if another worker inserted it simultaneously
                print(f"[Storage] Dedup record error (likely duplicate): {e}")

        return article_id

# Global instance
storage = StorageManager()
