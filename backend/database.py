"""
OctoIntel - Database Module
SQLite database with news table and 3-day retention auto-cleanup
"""

import sqlite3
import re
from datetime import datetime, timedelta
from contextlib import contextmanager

DATABASE_PATH = None

def get_db_path():
    """Get the database path, defaulting to octointel.db in the app directory"""
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'octointel.db')

def normalize_text(text):
    """
    Lowercase, remove punctuation, and collapse whitespace for robust matching.
    Helps catch "Breaking News: Title!" vs "breaking news title"
    """
    if not text:
        return ""
    # Remove non-alphanumeric except spaces
    text = re.sub(r'[^\w\s]', '', text.lower())
    # Collapse multiple spaces
    return " ".join(text.split())

def init_db(db_path=None):
    """
    Initialize the SQLite database.
    Creates the 'news' and 'users' tables if they don't exist.
    """
    if db_path is None:
        db_path = get_db_path()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create news table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT,
            description TEXT,
            source TEXT,
            url TEXT,
            image TEXT,
            category TEXT,
            ai_impact TEXT,
            ai_sentiment TEXT,
            ai_action TEXT,
            ai_sectors TEXT,
            ai_confidence INTEGER,
            ai_reasoning TEXT,
            ai_exposure TEXT,
            octo_score INTEGER,
            trend_intensity TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # ── Non-destructive migrations: add columns that may be missing in older DBs ──
    existing_cols = {row[1] for row in cursor.execute('PRAGMA table_info(news)').fetchall()}
    migrations = [
        ('ai_impact',      'TEXT'),
        ('ai_sentiment',   'TEXT'),
        ('ai_action',      'TEXT'),
        ('ai_sectors',     'TEXT'),
        ('ai_confidence',  'INTEGER'),
        ('ai_reasoning',   'TEXT'),
        ('ai_exposure',    'TEXT'),
        ('octo_score',      'INTEGER'),
        ('trend_intensity','TEXT'),
        ('ai_summary',     'TEXT'),
        ('ai_bullets',     'TEXT'),
        ('ai_outlook',     'TEXT'),
    ]
    for col_name, col_type in migrations:
        if col_name not in existing_cols:
            cursor.execute(f'ALTER TABLE news ADD COLUMN {col_name} {col_type}')
            print(f'[DB] Migration (news): added column {col_name}')

    # ── Non-destructive migrations for users table ──
    user_cols = {row[1] for row in cursor.execute('PRAGMA table_info(users)').fetchall()}
    if user_cols: # Only migrate if table exists
        user_migrations = [
            ('subscription_tier',     'TEXT DEFAULT "free"'),
            ('subscription_topics',   'TEXT'),
            ('subscription_platform', 'TEXT DEFAULT "email"'),
            ('last_digest_sent',      'TIMESTAMP'),   # tracks last email digest time
            ('telegram_chat_id',      'TEXT'),        # Linked user's Telegram chat id
            ('telegram_username',     'TEXT'),        # User's Telegram username
        ]
        for col_name, col_type in user_migrations:
            if col_name not in user_cols:
                cursor.execute(f'ALTER TABLE users ADD COLUMN {col_name} {col_type}')
                print(f'[DB] Migration (users): added column {col_name}')

    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            gender TEXT,
            avatar_url TEXT,
            subscription_tier TEXT DEFAULT 'free',
            subscription_topics TEXT,
            subscription_platform TEXT DEFAULT 'email',
            last_digest_sent TIMESTAMP,
            telegram_chat_id TEXT,
            telegram_username TEXT,
            reset_token TEXT,
            reset_token_expiry TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create subgenre_cache table for dashboard panels
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subgenre_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            genre TEXT NOT NULL,
            sub_genre TEXT NOT NULL,
            news_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(genre, sub_genre, news_id)
        )
    ''')

    conn.commit()
    conn.close()
    print(f"Database initialized at: {db_path}")

def reset_database(db_path=None):
    """Drop all tables and re-initialize the database."""
    if db_path is None:
        db_path = get_db_path()
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS news")
    cursor.execute("DROP TABLE IF EXISTS users")
    conn.commit()
    conn.close()
    init_db(db_path)
    print("Database has been reset successfully.")


@contextmanager
def get_db_connection(db_path=None):
    """
    Context manager for database connections.
    Automatically handles closing and error handling.
    """
    if db_path is None:
        db_path = get_db_path()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Enable column access by name
    try:
        yield conn
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def add_news(title, content=None, description=None, source=None, url=None, image=None, category=None,
             ai_impact=None, ai_sentiment=None, ai_action=None, ai_sectors=None,
             ai_confidence=None, ai_reasoning=None, ai_exposure=None,
             octo_score=None, trend_intensity=None,
             ai_summary=None, ai_bullets=None, ai_outlook=None,
             db_path=None, check_duplicates=True):
    """
    Add a news article to the database, with optional deduplication.
    """
    if check_duplicates:
        duplicate_id = find_duplicate_news(title, url, db_path)
        if duplicate_id:
            return duplicate_id

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO news (title, content, description, source, url, image, category,
                             ai_impact, ai_sentiment, ai_action, ai_sectors,
                             ai_confidence, ai_reasoning, ai_exposure,
                             octo_score, trend_intensity, ai_summary, ai_bullets, ai_outlook)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (title, content, description, source, url, image, category,
              ai_impact, ai_sentiment, ai_action, ai_sectors,
              ai_confidence, ai_reasoning, ai_exposure,
              octo_score, trend_intensity, ai_summary, ai_bullets, ai_outlook))
        new_id = cursor.lastrowid
        conn.commit()
    
    # Auto-assign to sub-genres
    try:
        assign_subgenres(new_id, title, description, category, db_path)
    except Exception as e:
        print(f"[SubGenre] Classification error: {e}")
    
    return new_id

def update_news_ai(news_id, ai_summary=None, ai_bullets=None, ai_outlook=None,
                   ai_impact=None, ai_sentiment=None, ai_action=None, ai_sectors=None,
                   ai_confidence=None, ai_reasoning=None, ai_exposure=None,
                   octo_score=None, content=None, db_path=None):
    """
    Update an existing news article's AI analysis fields in the database.
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE news
            SET ai_summary = ?,
                ai_bullets = ?,
                ai_outlook = ?,
                ai_impact = ?,
                ai_sentiment = ?,
                ai_action = ?,
                ai_sectors = ?,
                ai_confidence = ?,
                ai_reasoning = ?,
                ai_exposure = ?,
                octo_score = ?,
                content = COALESCE(?, content)
            WHERE id = ?
        ''', (ai_summary, ai_bullets, ai_outlook, ai_impact, ai_sentiment,
              ai_action, ai_sectors, ai_confidence, ai_reasoning, ai_exposure,
              octo_score, content, news_id))
        conn.commit()

def find_duplicate_news(title, url, db_path=None):
    """
    Checks for an existing news article by URL or Title.
    Title check is normalized to catch slight variations.
    """
    if db_path is None:
        db_path = get_db_path()
    
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        
        # 1. Direct URL match (fastest)
        if url:
            cursor.execute('SELECT id FROM news WHERE url = ? LIMIT 1', (url,))
            row = cursor.fetchone()
            if row:
                return row['id']
        
        # 2. Normalized title match
        if title:
            # We fetch recent titles to check for similarity
            # Check last 500 articles to keep it performant
            cursor.execute('SELECT id, title FROM news ORDER BY created_at DESC LIMIT 500')
            target_norm = normalize_text(title)
            if not target_norm:
                return None
                
            rows = cursor.fetchall()
            for row in rows:
                if normalize_text(row['title']) == target_norm:
                    return row['id']
                    
    return None

def url_exists(url, db_path=None):
    """Check if a news article with the given URL already exists in the database."""
    if not url:
        return False
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM news WHERE url = ? LIMIT 1', (url,))
        return cursor.fetchone() is not None

def get_all_news(category=None, limit=500, hours=None, db_path=None):
    """
    Get news articles from the database.

    Args:
        category: Optional category filter
        limit: Maximum number of articles to return (default: 500)
        hours: If set, only return articles from the last N hours
        db_path: Optional custom database path

    Returns:
        List of news articles as dictionaries
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()

        time_filter = ''
        params = []
        if hours:
            time_filter = "AND created_at >= datetime('now', '-{} hours')".format(int(hours))

        if category:
            cursor.execute(f'''
                SELECT * FROM news
                WHERE category = ? {time_filter}
                ORDER BY created_at DESC
                LIMIT ?
            ''', (category, limit))
        else:
            cursor.execute(f'''
                SELECT * FROM news
                WHERE 1=1 {time_filter}
                ORDER BY created_at DESC
                LIMIT ?
            ''', (limit,))

        rows = cursor.fetchall()
        return [dict(row) for row in rows]

def get_news_by_id(news_id, db_path=None):
    """
    Get a specific news article by ID.

    Args:
        news_id: The article ID
        db_path: Optional custom database path

    Returns:
        News article as dictionary or None
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM news WHERE id = ?', (news_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def delete_news(news_id, db_path=None):
    """
    Delete a specific news article by ID.

    Args:
        news_id: The article ID to delete
        db_path: Optional custom database path
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM news WHERE id = ?', (news_id,))
        conn.commit()

def cleanup_old_news(db_path=None, days=1):
    """
    Delete all news articles older than the specified number of days.
    This is the automatic cleanup function for 3-day retention policy.

    Args:
        db_path: Optional custom database path
        days: Number of days to retain (default: 3)

    Returns:
        Number of deleted articles
    """
    if db_path is None:
        db_path = get_db_path()

    cutoff_date = datetime.now() - timedelta(days=days)

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            DELETE FROM news
            WHERE created_at < ?
        ''', (cutoff_date.isoformat(),))
        conn.commit()
        deleted_count = cursor.rowcount
        if deleted_count > 0:
            print(f"Cleanup: Deleted {deleted_count} old news articles (older than {days} days)")
        return deleted_count

def get_news_count(db_path=None):
    """
    Get the total count of news articles in the database.

    Args:
        db_path: Optional custom database path

    Returns:
        Total count of articles
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM news')
        row = cursor.fetchone()
        return row['count'] if row else 0

def search_news(query, db_path=None):
    """
    Search news articles by title or content.

    Args:
        query: Search query string
        db_path: Optional custom database path

    Returns:
        List of matching articles
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        search_pattern = f'%{query}%'
        cursor.execute('''
            SELECT * FROM news
            WHERE title LIKE ? OR content LIKE ? OR description LIKE ?
            ORDER BY created_at DESC
        ''', (search_pattern, search_pattern, search_pattern))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

# ─── SUB-GENRE CACHING SYSTEM ─────────────────────────────────────────────────

SUBGENRE_MAP = {
    'World': {
        'Top Stories': ['global', 'world', 'international', 'breaking', 'geopolitic'],
        'Politics': ['politic', 'election', 'government', 'parliament', 'congress', 'democrat', 'republican', 'vote', 'minister', 'president'],
        'Economy': ['economy', 'gdp', 'inflation', 'trade', 'tariff', 'import', 'export', 'recession', 'economic'],
        'Global Affairs': ['affair', 'diplomacy', 'treaty', 'alliance', 'nato', 'united nations', 'summit', 'sanction'],
        'USA': ['usa', 'united states', 'america', 'washington', 'white house', 'trump', 'biden', 'u.s.'],
        'India': ['india', 'modi', 'delhi', 'mumbai', 'rupee', 'bjp', 'indian'],
    },
    'Technology & AI': {
        'AI Intelligence': ['ai', 'artificial intelligence', 'machine learning', 'deep learning', 'neural', 'llm', 'chatgpt', 'openai', 'gemini', 'claude', 'gpt'],
        'Gadgets': ['gadget', 'device', 'phone', 'laptop', 'tablet', 'iphone', 'samsung', 'apple', 'pixel', 'wearable'],
        'Cybersecurity': ['cyber', 'hack', 'breach', 'malware', 'ransomware', 'phishing', 'vulnerability', 'security threat'],
        'Startups': ['startup', 'unicorn', 'funding', 'venture', 'seed round', 'series a', 'series b', 'ipo filing'],
        'Software': ['software', 'app', 'update', 'release', 'developer', 'code', 'programming', 'api', 'open source'],
    },
    'Business & Finance': {
        'Stock Market': ['stock', 'nasdaq', 'dow', 's&p', 'nyse', 'share', 'ipo', 'trading', 'wall street', 'rally'],
        'Finance': ['finance', 'bank', 'loan', 'credit', 'invest', 'fund', 'wealth', 'portfolio', 'interest rate', 'fed'],
        'Companies': ['company', 'corporate', 'ceo', 'merger', 'acquisition', 'revenue', 'profit', 'earning', 'quarterly'],
        'Crypto': ['crypto', 'bitcoin', 'ethereum', 'blockchain', 'token', 'defi', 'nft', 'binance', 'solana', 'altcoin'],
        'Real Estate': ['real estate', 'housing', 'property', 'mortgage', 'rent', 'home price', 'commercial property'],
    },
    'Sports': {
        'Cricket': ['cricket', 'ipl', 'odi', 'test match', 'wicket', 'bcci', 'icc', 'batsman', 'bowler'],
        'Football': ['football', 'soccer', 'fifa', 'premier league', 'champions league', 'goal', 'manchester', 'barcelona', 'real madrid', 'la liga'],
        'Formula 1': ['formula 1', 'f1', 'grand prix', 'verstappen', 'hamilton', 'ferrari', 'mclaren', 'red bull racing'],
        'Tennis': ['tennis', 'wimbledon', 'us open', 'french open', 'australian open', 'djokovic', 'nadal', 'sinner'],
        'Basketball': ['basketball', 'nba', 'lebron', 'curry', 'lakers', 'celtics', 'dunk', 'playoffs'],
    },
    'Entertainment': {
        'Movies': ['movie', 'film', 'box office', 'cinema', 'director', 'actor', 'actress', 'oscar', 'sequel', 'marvel'],
        'TV & OTT': ['tv', 'television', 'netflix', 'disney+', 'hbo', 'streaming', 'series', 'ott', 'amazon prime', 'hulu'],
        'Music': ['music', 'song', 'album', 'concert', 'tour', 'billboard', 'grammy', 'spotify', 'rapper', 'pop'],
        'Celebrities': ['celebrity', 'star', 'fame', 'scandal', 'paparazzi', 'influencer', 'viral', 'kardashian', 'taylor swift'],
        'Gaming': ['gaming', 'game', 'playstation', 'xbox', 'nintendo', 'esports', 'gamer', 'steam', 'ps5', 'fortnite'],
    },
}

def assign_subgenres(news_id, title, description=None, category=None, db_path=None):
    """
    Automatically assign an article to matching sub-genres.
    Called after every article insertion.
    Keeps max 10 articles per sub-genre (auto-cleanup).
    """
    if not title:
        return
    
    text = f"{title} {description or ''} {category or ''}".lower()
    
    for genre, subs in SUBGENRE_MAP.items():
        for sub_name, keywords in subs.items():
            if any(kw in text for kw in keywords):
                try:
                    with get_db_connection(db_path) as conn:
                        cursor = conn.cursor()
                        # Insert (ignore if duplicate)
                        cursor.execute('''
                            INSERT OR IGNORE INTO subgenre_cache (genre, sub_genre, news_id)
                            VALUES (?, ?, ?)
                        ''', (genre, sub_name, news_id))
                        
                        # Auto-cleanup: keep only latest 10 per sub-genre
                        cursor.execute('''
                            DELETE FROM subgenre_cache
                            WHERE genre = ? AND sub_genre = ? AND id NOT IN (
                                SELECT id FROM subgenre_cache
                                WHERE genre = ? AND sub_genre = ?
                                ORDER BY created_at DESC
                                LIMIT 10
                            )
                        ''', (genre, sub_name, genre, sub_name))
                        
                        conn.commit()
                except Exception as e:
                    print(f"[SubGenre] Error assigning {sub_name}: {e}")


def get_subgenre_articles(genre, sub_genre=None, limit=10, db_path=None):
    """
    Get cached articles for a genre's sub-genres.
    If sub_genre is None, returns all sub-genres for the genre.
    
    Returns:
        Dict with sub_genre names as keys and lists of article dicts as values
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        
        if sub_genre:
            cursor.execute('''
                SELECT n.*, sc.sub_genre FROM subgenre_cache sc
                JOIN news n ON sc.news_id = n.id
                WHERE sc.genre = ? AND sc.sub_genre = ?
                ORDER BY sc.created_at DESC
                LIMIT ?
            ''', (genre, sub_genre, limit))
            rows = cursor.fetchall()
            return {sub_genre: [dict(row) for row in rows]}
        else:
            # Get all sub-genres for this genre
            cursor.execute('''
                SELECT n.*, sc.sub_genre FROM subgenre_cache sc
                JOIN news n ON sc.news_id = n.id
                WHERE sc.genre = ?
                ORDER BY sc.sub_genre, sc.created_at DESC
            ''', (genre,))
            rows = cursor.fetchall()
            
            result = {}
            for row in rows:
                d = dict(row)
                sg = d.pop('sub_genre')
                if sg not in result:
                    result[sg] = []
                if len(result[sg]) < limit:
                    result[sg].append(d)
            return result


def cleanup_subgenre_orphans(db_path=None):
    """Remove subgenre_cache entries whose news articles have been deleted."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            DELETE FROM subgenre_cache
            WHERE news_id NOT IN (SELECT id FROM news)
        ''')
        conn.commit()
        deleted = cursor.rowcount
        if deleted > 0:
            print(f"[SubGenre] Cleaned {deleted} orphaned cache entries")
        return deleted
