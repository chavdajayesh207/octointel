import os
import requests
import urllib.parse
from database import add_news
import feedparser
from bs4 import BeautifulSoup

def clean_html(raw_html):
    if not raw_html: return ""
    try:
        soup = BeautifulSoup(raw_html, "html.parser")
        return soup.get_text(separator=" ").strip()
    except:
        return raw_html

def fetch_dynamic_subgenre(subgenre_name, limit=10):
    """
    Fetches news for a specific sub-genre using NewsAPI, GNews, or Google News RSS.
    Cleans HTML and inserts directly into the database.
    """
    print(f"[DynamicFetcher] Fetching real-time news for sub-genre: {subgenre_name}")
    added_count = 0
    
    # 1. Try NewsAPI
    newsapi_key = os.environ.get('API_KEY_NEWSAPI')
    if newsapi_key:
        try:
            url = f"https://newsapi.org/v2/everything?q={urllib.parse.quote(subgenre_name)}&language=en&sortBy=publishedAt&apiKey={newsapi_key}"
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                data = res.json()
                articles = data.get('articles', [])
                for a in articles:
                    if added_count >= limit: break
                    if not a.get('title') or not a.get('url'): continue
                    if a.get('title') == '[Removed]': continue
                    
                    article_id = add_news(
                        title=a.get('title'),
                        content=a.get('content', ''),
                        description=clean_html(a.get('description', '')),
                        source=a.get('source', {}).get('name', 'NewsAPI'),
                        url=a.get('url'),
                        image=a.get('urlToImage'),
                        category=subgenre_name,
                        check_duplicates=True
                    )
                    if article_id: added_count += 1
                if added_count > 0:
                    print(f"[DynamicFetcher] Added {added_count} articles via NewsAPI")
                    return added_count
        except Exception as e:
            print(f"[DynamicFetcher] NewsAPI failed: {e}")

    # 2. Try GNews API
    gnews_key = os.environ.get('API_KEY_GNEWS')
    if gnews_key and added_count == 0:
        try:
            url = f"https://gnews.io/api/v4/search?q={urllib.parse.quote(subgenre_name)}&lang=en&max={limit}&apikey={gnews_key}"
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                data = res.json()
                articles = data.get('articles', [])
                for a in articles:
                    if added_count >= limit: break
                    if not a.get('title') or not a.get('url'): continue
                    
                    article_id = add_news(
                        title=a.get('title'),
                        content=a.get('content', ''),
                        description=clean_html(a.get('description', '')),
                        source=a.get('source', {}).get('name', 'GNews'),
                        url=a.get('url'),
                        image=a.get('image'),
                        category=subgenre_name,
                        check_duplicates=True
                    )
                    if article_id: added_count += 1
                if added_count > 0:
                    print(f"[DynamicFetcher] Added {added_count} articles via GNews")
                    return added_count
        except Exception as e:
            print(f"[DynamicFetcher] GNews API failed: {e}")

    # 3. Fallback to Google News RSS
    if added_count == 0:
        try:
            query = urllib.parse.quote(subgenre_name)
            url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
            feed = feedparser.parse(url)
            
            for entry in feed.entries:
                if added_count >= limit: break
                
                title = entry.get('title')
                link = entry.get('link')
                raw_desc = entry.get('description', '')
                
                # Extract image from HTML description if media_content is not present
                image = entry.get('media_content', [{}])[0].get('url') if 'media_content' in entry else None
                if not image and raw_desc:
                    try:
                        soup = BeautifulSoup(raw_desc, 'html.parser')
                        img_tag = soup.find('img')
                        if img_tag and img_tag.get('src'):
                            image = img_tag['src']
                    except:
                        pass
                
                description = clean_html(raw_desc)
                source = entry.get('source', {}).get('title', 'Google News')
                
                # Fallback image search if still no image
                if not image:
                    image = f"https://images.unsplash.com/photo-1585829365295-ab7cd400c167?ixlib=rb-1.2.1&auto=format&fit=crop&w=1200&q=80"
                    
                article_id = add_news(
                    title=title,
                    content='',
                    description=description,
                    source=source,
                    url=link,
                    image=image,
                    category=subgenre_name,
                    check_duplicates=True
                )
                if article_id: added_count += 1
            print(f"[DynamicFetcher] Added {added_count} articles via Google News RSS")
        except Exception as e:
            print(f"[DynamicFetcher] RSS fallback failed: {e}")

    return added_count
