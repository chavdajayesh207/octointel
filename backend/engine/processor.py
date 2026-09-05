import time
import json
from collections import Counter
from routes.ai import generate_ai_summary, fetch_full_article

class IntelligenceProcessor:
    def __init__(self):
        self.categories = {
            'Crypto': ['bitcoin', 'crypto', 'eth', 'blockchain', 'token', 'binance', 'coin'],
            'Finance': ['stock', 'market', 'nasdaq', 'fed', 'interest', 'inflation', 'economy', 'yield'],
            'Geopolitics': ['war', 'conflict', 'treaty', 'sanction', 'president', 'government', 'un', 'border'],
            'AI': ['artificial intelligence', 'ollama', 'nvidia', 'openai', 'llm', 'machine learning']
        }
        self.topic_history = [] # Last 100 topics for trend detection
        self.max_history = 100
        self.category_memory = {} # Memory of last article per category for context

    def calculate_octo_score(self, impact, confidence, trend_intensity):
        """
        Octo Score = (Impact * 0.4) + (Confidence * 0.3) + (Trend_Intensity * 0.3)
        """
        impact_map = {'High': 90, 'Medium': 50, 'Low': 20}
        trend_map = {'High': 95, 'Medium': 60, 'Low': 20}
        
        iv = impact_map.get(impact, 50)
        try:
            cv = int(confidence) if confidence is not None else 70
        except (ValueError, TypeError):
            cv = 70
        tv = trend_map.get(trend_intensity, 30)
        
        return int((iv * 0.4) + (cv * 0.3) + (tv * 0.3))

    def detect_trends(self, category, title):
        """Simple frequency-based trend detection."""
        words = [w.lower() for w in title.split() if len(w) > 4]
        self.topic_history.extend(words)
        if len(self.topic_history) > self.max_history:
            self.topic_history = self.topic_history[-self.max_history:]
            
        counts = Counter(self.topic_history)
        match_count = sum(counts[w] for w in words)
        
        if match_count > 8: return "High"
        if match_count > 3: return "Medium"
        return "Low"

    def categorize(self, title, content):
        """Simple keyword-based categorization."""
        text = f"{title} {content}".lower()
        for cat, keywords in self.categories.items():
            if any(k in text for k in keywords):
                return cat
        return "General"

    def process_item(self, raw_item):
        """Processes a raw news item into elite structured intelligence."""
        title = (raw_item.get('title') or '').strip()
        base_content = raw_item.get('content') or raw_item.get('description') or ''
        url = raw_item.get('url') or ''
        
        if not title or len(title) < 5 or not base_content:
            return None

        category = raw_item.get('category') or self.categorize(title, base_content)
        
        # 1. Scrape full article in background
        full_text = ''
        if url:
            print(f"[O.I.E. Processor] Scraping full text for: {title[:40]}...")
            full_text = fetch_full_article(url)
            
        final_content = full_text if len(full_text) > len(base_content) else base_content

        # Memory Check: Get previous context for this category
        prev_context = self.category_memory.get(category, "")
        input_content = final_content
        if prev_context:
            input_content = f"CONTEXT: Last news in this category: {prev_context}\n\nCURRENT ARTICLE: {final_content}"

        # Generate Elite AI Analysis
        ai_result = generate_ai_summary(input_content, title)
        
        # Trend Intensity calculation
        trend_intensity = self.detect_trends(category, title)
        
        # Calculate proprietary Octo Score
        confidence = ai_result.get('confidence', 70)
        impact = ai_result.get('impact', 'Medium')
        octo_score = self.calculate_octo_score(impact, confidence, trend_intensity)

        # Update Memory
        self.category_memory[category] = title
        
        return {
            'title': title,
            'description': ai_result.get('summary', final_content[:200]),
            'content': final_content,
            'source': raw_item.get('source', 'O.I.E. Elite Intelligence'),
            'url': raw_item.get('url'),
            'image': raw_item.get('image'),
            'category': category,
            'ai_impact': impact,
            'ai_sentiment': ai_result.get('sentiment', 'Neutral'),
            'ai_action': ai_result.get('action', 'Watch'),
            'ai_sectors': ",".join(ai_result.get('sectors', [])) if isinstance(ai_result.get('sectors'), list) else ai_result.get('sectors', ''),
            'ai_confidence': confidence,
            'ai_reasoning': ai_result.get('reasoning', ''),
            'octo_score': octo_score,
            'trend_intensity': trend_intensity,
            'ai_summary': ai_result.get('summary', ''),
            'ai_bullets': json.dumps(ai_result.get('bullets', [])) if isinstance(ai_result.get('bullets'), list) else json.dumps([]),
            'ai_outlook': ai_result.get('outlook', '')
        }

# Global instance
processor = IntelligenceProcessor()
