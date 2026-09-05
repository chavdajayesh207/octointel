"""
OctoIntel - News Routes
REST API endpoints for news operations
"""

from flask import jsonify, request
from routes import news_bp
from database import add_news, get_all_news, cleanup_old_news, get_news_count, url_exists, get_subgenre_articles, cleanup_subgenre_orphans, SUBGENRE_MAP
from engine.scrapers.dynamic_fetcher import fetch_dynamic_subgenre
import threading
import time
import json
from routes.ai import generate_ai_summary, fetch_full_article
from database import update_news_ai

_bg_lock = threading.Lock()
_bg_thread = None

def _bg_summarize_worker():
    """
    Continuous background worker that processes ALL un-summarized articles.
    Runs in a loop until there are no more articles without AI summaries.
    """
    processed = 0
    while True:
        try:
            from database import get_db_connection
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id, title, url, content, description 
                    FROM news 
                    WHERE ai_summary IS NULL OR ai_summary = ''
                    ORDER BY created_at DESC 
                    LIMIT 5
                ''')
                rows = cursor.fetchall()
                articles = [dict(row) for row in rows]
        except Exception as e:
            print(f"[BG-Summarizer] Failed to read database queue: {e}")
            return

        if not articles:
            print(f"[BG-Summarizer] All caught up! Processed {processed} articles total.")
            return  # Nothing left to process

        for art in articles:
            content = art.get('content') or art.get('description') or ''
            url = art.get('url')
            
            # Pre-fetch full article if content is missing or too short
            if url and (not content or len(content) < 300):
                print(f"[BG-Summarizer] Fetching full article text from: {url}")
                fetched = fetch_full_article(url)
                if fetched:
                    content = fetched

            if not content or len(content.strip()) < 20:
                # Mark as processed with empty summary to avoid re-processing
                try:
                    update_news_ai(news_id=art['id'], ai_summary='(No content available)')
                except:
                    pass
                continue
                
            try:
                print(f"[BG-Summarizer] Analyzing: {art['title'][:50]}...")
                result = generate_ai_summary(content, art['title'])
                if result and result.get('summary'):
                    update_news_ai(
                        news_id=art['id'],
                        ai_summary=result.get('summary', ''),
                        ai_bullets=json.dumps(result.get('bullets', [])),
                        ai_outlook=result.get('outlook', ''),
                        ai_impact=result.get('impact', 'Medium'),
                        ai_sentiment=result.get('sentiment', 'Neutral'),
                        ai_action=result.get('action', 'Watch'),
                        ai_sectors=','.join(result.get('sectors', [])),
                        ai_confidence=result.get('confidence', 70),
                        ai_reasoning=result.get('reasoning', ''),
                        ai_exposure=result.get('exposure', ''),
                        octo_score=result.get('score', 0),
                        content=content
                    )
                    processed += 1
                    print(f"[BG-Summarizer] ✓ Saved AI analysis for: {art['title'][:50]} ({processed} done)")
                else:
                    # Mark as processed to avoid infinite retry
                    update_news_ai(news_id=art['id'], ai_summary='(Analysis failed)')
                time.sleep(1)  # Brief pause between articles
            except Exception as ex:
                print(f"[BG-Summarizer] Failed to analyze {art['title'][:40]}: {ex}")
                time.sleep(2)

        # Brief pause between batches to avoid overloading CPU
        time.sleep(3)

def start_background_summarization():
    global _bg_thread
    with _bg_lock:
        if _bg_thread is None or not _bg_thread.is_alive():
            _bg_thread = threading.Thread(target=_bg_summarize_worker, name="BG-Summarizer")
            _bg_thread.daemon = True
            _bg_thread.start()
            print("[BG-Summarizer] Background thread started.")

@news_bp.route('/add_news', methods=['POST'])
def api_add_news():
    """
    Add a news article to the database.

    Request JSON:
    {
        "title": "Article title",
        "content": "Full article content",
        "description": "Short description",
        "source": "News source name",
        "url": "Article URL",
        "image": "Image URL",
        "category": "Category"
    }

    Returns:
        JSON with success status and article ID
    """
    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        title = data.get('title')
        if not title:
            return jsonify({'error': 'Title is required'}), 400

        # Add article to database (automatically checks for duplicates)
        article_id = add_news(
            title=title,
            content=data.get('content'),
            description=data.get('description'),
            source=data.get('source'),
            url=data.get('url'),
            image=data.get('image'),
            category=data.get('category')
        )

        # Trigger background pre-summarization worker
        start_background_summarization()

        return jsonify({
            'success': True,
            'message': 'News article processed',
            'article_id': article_id
        }), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@news_bp.route('/get_news', methods=['GET'])
def api_get_news():
    """
    Get all news articles from the database.

    Query Parameters:
        - cat: Filter by category (optional)
        - limit: Maximum articles to return (optional, default: 100)

    Returns:
        JSON with list of news articles
    """
    try:
        category = request.args.get('cat')
        limit = request.args.get('limit', 500, type=int)
        hours = request.args.get('hours', None, type=int)

        articles = get_all_news(category=category, limit=limit, hours=hours)

        # ── NEWS DELAY LOGIC (5-7m) ──────────────────────────────────────────
        # Check user tier from session
        from flask import session
        user_tier = session.get('subscription_tier', 'free') if 'user_id' in session else 'free'
        
        filtered_articles = []
        if user_tier == 'free':
            from datetime import datetime, timedelta
            # If guest or free tier, hide anything newer than 7 minutes
            delay_threshold = datetime.utcnow() - timedelta(minutes=7)
            
            for article in articles:
                # SQLite TIMESTAMP is usually stored in UTC
                try:
                    created_at = datetime.fromisoformat(article['created_at'])
                    if created_at <= delay_threshold:
                        filtered_articles.append(article)
                    else:
                        # Optional: masking the content instead of hiding
                        article['title'] = "[UPGRADE TO PRO] " + article['title']
                        article['description'] = "This is a real-time Pro insight. Upgrade to view instantly."
                        article['content'] = ""
                        article['url'] = "#"
                        article['is_delayed'] = True
                        filtered_articles.append(article)
                except:
                    filtered_articles.append(article) # Fallback if date parsing fails
        else:
            filtered_articles = articles

        # Convert datetime objects to strings for JSON serialization
        for article in filtered_articles:
            if article.get('created_at'):
                article['created_at'] = str(article['created_at'])

        return jsonify({
            'success': True,
            'count': len(filtered_articles),
            'articles': filtered_articles,
            'tier_info': user_tier
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@news_bp.route('/get_news/<int:news_id>', methods=['GET'])
def api_get_news_by_id(news_id):
    """
    Get a specific news article by ID.

    Args:
        news_id: Article ID

    Returns:
        JSON with article details
    """
    try:
        from database import get_news_by_id
        article = get_news_by_id(news_id)

        if not article:
            return jsonify({'error': 'Article not found'}), 404

        if article.get('created_at'):
            article['created_at'] = str(article['created_at'])

        return jsonify({
            'success': True,
            'article': article
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@news_bp.route('/cleanup', methods=['GET'])
def api_cleanup():
    """
    Manually trigger cleanup of old news articles.
    Removes all articles older than 7 days.

    Returns:
        JSON with number of deleted articles
    """
    try:
        from database import cleanup_old_news
        deleted_count = cleanup_old_news()

        return jsonify({
            'success': True,
            'message': f'Cleanup complete. Deleted {deleted_count} old articles.',
            'deleted_count': deleted_count
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@news_bp.route('/news_count', methods=['GET'])
def api_news_count():
    """
    Get the total count of news articles in the database.

    Returns:
        JSON with count
    """
    try:
        count = get_news_count()
        return jsonify({
            'success': True,
            'count': count
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@news_bp.route('/batch_add_news', methods=['POST'])
def api_batch_add_news():
    """
    Add multiple news articles at once.

    Request JSON:
    {
        "articles": [
            {"title": "...", "description": "...", ...},
            {"title": "...", "description": "...", ...}
        ]
    }

    Returns:
        JSON with success count
    """
    try:
        data = request.get_json()

        if not data or 'articles' not in data:
            return jsonify({'error': 'No articles provided'}), 400

        articles = data['articles']
        added_count = 0

        for article in articles:
            # add_news now handles deduplication by URL AND Title
            # Use find_duplicate_news directly here to count skips if desired
            from database import find_duplicate_news
            if find_duplicate_news(article.get('title'), article.get('url')):
                continue # skip duplicate
                
            add_news(
                title=article.get('title', 'Untitled'),
                content=article.get('content'),
                description=article.get('description'),
                source=article.get('source'),
                url=article.get('url'),
                image=article.get('image'),
                category=article.get('category'),
                check_duplicates=False # Already checked above
            )
            added_count += 1

        # Trigger background pre-summarization worker
        if added_count > 0:
            start_background_summarization()

        return jsonify({
            'success': True,
            'message': f'Processed {len(articles)} articles. Added {added_count} new ones.',
            'added_count': added_count
        }), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@news_bp.route('/subgenre', methods=['GET'])
def api_subgenre_articles():
    """
    Get cached sub-genre articles for dashboard panels.
    
    Query Parameters:
        - genre: Main genre (World, Technology & AI, Business & Finance, Sports, Entertainment)
        - sub: Optional specific sub-genre name
        - limit: Max articles per sub-genre (default: 10)
    
    Returns:
        JSON with sub-genre articles grouped by sub-genre name
    """
    try:
        genre = request.args.get('genre')
        sub = request.args.get('sub')
        limit = request.args.get('limit', 10, type=int)
        
        if not genre:
            return jsonify({'error': 'genre parameter is required'}), 400
        
        articles = get_subgenre_articles(genre=genre, sub_genre=sub, limit=limit)
        
        # Check if we need to fetch missing sub-genre articles dynamically
        if genre in SUBGENRE_MAP:
            needs_refetch = False
            subgenres_to_check = [sub] if sub else SUBGENRE_MAP[genre].keys()
            
            for sub_name in subgenres_to_check:
                current_count = len(articles.get(sub_name, []))
                if current_count < limit:
                    # Dynamically fetch missing articles for this sub-genre
                    print(f"[{genre}] Sub-genre '{sub_name}' has only {current_count} articles. Fetching dynamically...")
                    added = fetch_dynamic_subgenre(sub_name, limit)
                    if added > 0:
                        needs_refetch = True
            
            # Reload articles if we added new ones
            if needs_refetch:
                articles = get_subgenre_articles(genre=genre, sub_genre=sub, limit=limit)
        
        # Convert datetime objects to strings for JSON serialization
        for sub_name, art_list in articles.items():
            for article in art_list:
                if article.get('created_at'):
                    article['created_at'] = str(article['created_at'])
        
        return jsonify({
            'success': True,
            'genre': genre,
            'subgenres': articles
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── MANUAL DIGEST TRIGGER ────────────────────────────────────────────────────
@news_bp.route('/send-digest', methods=['POST', 'GET'])
def api_send_digest():
    """
    Manually trigger the email digest for all eligible Pro/Max users.
    Useful for testing and admin purposes.
    """
    try:
        from engine.email_digest import send_planned_digests
        import threading
        thread = threading.Thread(target=send_planned_digests, daemon=True)
        thread.start()
        return jsonify({
            'success': True,
            'message': 'Email digest dispatch started in background. Check server logs for details.'
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
