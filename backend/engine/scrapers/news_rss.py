"""
Octo Intelligence Engine - News RSS Scraper
Fetches global news from high-quality RSS feeds.
"""

import feedparser
import time

FEEDS = {
    'Reuters Top News': 'https://news.google.com/rss/search?q=when:24h+allinurl:reuters.com&hl=en-US&gl=US&ceid=US:en',
    'BBC World': 'http://feeds.bbci.co.uk/news/rss.xml',
    'CNN Top Stories': 'http://rss.cnn.com/rss/edition.rss'
}

def fetch_global_news():
    """Fetch news from configured RSS feeds."""
    raw_news = []
    
    for source_name, url in FEEDS.items():
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:10]: # Top 10 from each
                raw_news.append({
                    'title': entry.get('title'),
                    'description': entry.get('description'),
                    'url': entry.get('link'),
                    'source': source_name,
                    'image': entry.get('media_content', [{}])[0].get('url') if 'media_content' in entry else None,
                    'published_at': entry.get('published')
                })
        except Exception as e:
            print(f"[Scraper] News RSS Error ({source_name}): {e}")
            
    return raw_news
