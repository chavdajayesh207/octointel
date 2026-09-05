"""
Octo Intelligence Engine - Finance Scout
Fetches market intelligence from Yahoo Finance.
"""

import yfinance as yf

TICKERS = ['SPY', 'QQQ', 'BTC-USD', 'ETH-USD', 'NVDA', 'TSLA', 'AAPL', 'GC=F']

def fetch_market_intelligence():
    """Fetch recent news for key tickers."""
    raw_intelligence = []
    
    for symbol in TICKERS:
        try:
            ticker = yf.Ticker(symbol)
            # yfinance returns a list of news dictionaries
            news = ticker.news
            for item in news[:5]:
                raw_intelligence.append({
                    'title': item.get('title'),
                    'url': item.get('link'),
                    'source': f"Yahoo Finance ({symbol})",
                    'image': item.get('thumbnail', {}).get('resolutions', [{}])[0].get('url'),
                    'description': f"Market update for {symbol}."
                })
        except Exception as e:
            print(f"[Scraper] Finance Error ({symbol}): {e}")
            
    return raw_intelligence
