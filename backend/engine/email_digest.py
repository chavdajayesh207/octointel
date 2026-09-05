"""
OctoIntel - Email Digest Engine
Fetches users with active plan + selected topics,
filters news by category, and dispatches personalized HTML digest emails.

Plan Rules:
  Free  → 0 topics, no digest
  Pro   → up to 3 topics, morning digest
  Max   → unlimited topics, morning digest
"""

import json
from datetime import datetime, timedelta
from database import get_db_connection, get_all_news
from routes.email_service import send_news_digest

# ── Topic → DB Category Mapping ────────────────────────────────────────────────
TOPIC_TO_CATEGORIES = {
    'Finance':          ['Finance', 'Markets', 'Economy', 'Business'],
    'Markets':          ['Markets', 'Finance', 'Economy', 'Stocks'],
    'Technology':       ['Technology', 'Tech', 'AI', 'Science'],
    'AI':               ['AI', 'Technology', 'Science'],
    'Crypto':           ['Crypto', 'Cryptocurrency', 'Bitcoin', 'Blockchain'],
    'Geopolitics':      ['Geopolitics', 'World', 'Politics', 'Government'],
    'Sports':           ['Sports', 'Sport'],
    'Health':           ['Health', 'Medical', 'Wellness'],
    'Science':          ['Science', 'Technology', 'Space'],
    'General':          ['General', 'Global News', 'Breaking', 'Top News'],
    'Entertainment':    ['Entertainment', 'Celebrity', 'Culture'],
}

# ── Plan Digest Interval (minutes) ─────────────────────────────────────────────
PLAN_INTERVALS = {
    'pro': 30,
    'max': 15,
}


def _get_eligible_users() -> list:
    """
    Fetch all Pro and Max users who have at least one topic selected
    and are due for a new digest.
    """
    eligible = []
    now = datetime.now()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT id, username, email, subscription_tier, 
                      subscription_topics, last_digest_sent
               FROM users
               WHERE subscription_tier IN ('pro', 'max')
               AND subscription_topics IS NOT NULL
               AND subscription_topics != '[]'
               AND subscription_topics != ''"""
        )
        users = cursor.fetchall()

    for user in users:
        user = dict(user)
        tier = (user.get('subscription_tier') or 'pro').lower()
        interval_min = PLAN_INTERVALS.get(tier, 30)

        # Check if we already sent a digest today
        last_sent_str = user.get('last_digest_sent')
        if last_sent_str:
            try:
                last_sent = datetime.fromisoformat(str(last_sent_str))
                if last_sent.date() == now.date():
                    continue  # already sent today
            except Exception:
                pass  # if unparseable, allow send

        # Only send in the morning window (6 AM to 10 AM)
        if not (6 <= now.hour < 10):
            continue

        # Decode topics
        try:
            topics = json.loads(user['subscription_topics'])
            if not topics:
                continue
            user['_topics'] = topics
            user['_topics_display'] = ', '.join(topics)
        except Exception:
            continue

        eligible.append(user)

    return eligible


def _get_articles_for_topics(topics: list, tier: str) -> list:
    """
    Fetch recent articles that match the user's selected topics.
    Returns top items sorted by octo_score (highest first).
    """
    # Collect all relevant categories for the selected topics
    relevant_categories = set()
    for topic in topics:
        cats = TOPIC_TO_CATEGORIES.get(topic, [topic])
        relevant_categories.update(cats)

    # Look back 24 hours to cover the whole previous day for the morning brief
    hours_back = 24

    all_articles = get_all_news(limit=500, hours=hours_back)

    # Filter by category match (case-insensitive)
    relevant_categories_lower = {c.lower() for c in relevant_categories}
    matched = []
    for art in all_articles:
        cat = (art.get('category') or '').lower()
        if any(rc in cat or cat in rc for rc in relevant_categories_lower):
            # Only show real articles, not [UPGRADE TO PRO] masked ones
            if not art.get('title', '').startswith('[UPGRADE'):
                matched.append(art)

    # Sort by octo_score descending
    matched.sort(key=lambda a: (a.get('octo_score') or 0), reverse=True)

    # Plan limits on article count per digest
    max_articles = 12 if tier == 'max' else 6
    return matched[:max_articles]


def _mark_digest_sent(user_id: int):
    """Update the user's last_digest_sent timestamp."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE users SET last_digest_sent = ? WHERE id = ?',
            (datetime.now().isoformat(), user_id)
        )
        conn.commit()


def send_planned_digests():
    """
    Main digest dispatcher — called by the engine manager scheduler.
    Finds eligible users and sends them their personalized news digest.
    """
    print(f"[Digest] Running digest dispatcher at {datetime.now().strftime('%H:%M:%S')}...")
    eligible = _get_eligible_users()

    if not eligible:
        print("[Digest] No eligible users for digest at this time.")
        return

    sent_count = 0
    for user in eligible:
        try:
            tier = (user.get('subscription_tier') or 'pro').lower()
            topics = user.get('_topics', [])
            articles = _get_articles_for_topics(topics, tier)

            if not articles:
                print(f"[Digest] No matching articles for {user['username']} ({', '.join(topics)})")
                continue

            success = send_news_digest(user=user, articles=articles)
            if success:
                _mark_digest_sent(user['id'])
                sent_count += 1
                print(f"[Digest] ✓ Sent digest to {user['username']} ({user['email']}) — {len(articles)} articles")
            else:
                print(f"[Digest] ✗ Failed to send digest to {user['email']}")

        except Exception as e:
            print(f"[Digest] Error processing user {user.get('username', '?')}: {e}")

    print(f"[Digest] Dispatch complete. Sent to {sent_count}/{len(eligible)} users.")
