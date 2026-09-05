"""
Octo Intelligence Engine - Crypto Scout
Fetches crypto/blockchain intelligence from top feeds.
"""

import feedparser

CRYPTO_FEEDS = {
    'CoinDesk': 'https://www.coindesk.com/arc/outboundfeeds/rss/',
    'Decrypt': 'https://decrypt.co/feed'
}

def fetch_crypto_intelligence():
    """Fetch intelligence from crypto feeds."""
    raw_intelligence = []
    
    for source, url in CRYPTO_FEEDS.items():
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:10]:
                raw_intelligence.append({
                    'title': entry.get('title'),
                    'description': entry.get('description'),
                    'url': entry.get('link'),
                    'source': source,
                    'category': 'Crypto'
                })
        except Exception as e:
            print(f"[Scraper] Crypto Error ({source}): {e}")
            
    return raw_intelligence
