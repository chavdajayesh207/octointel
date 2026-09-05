"""
OctoIntel - AI Routes
Powered by Ollama (llama3.2:3b) for summarization
Powered by edge-tts (Microsoft) for free high-quality TTS
No paid API keys needed!
"""

import re
import asyncio
import httpx
import edge_tts
from flask import jsonify, request, Response
from routes import ai_bp
from database import get_all_news, get_news_by_id, find_duplicate_news, update_news_ai
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

# ── Local AI Config ───────────────────────────────────────────────────────────
OLLAMA_URL   = 'http://localhost:11434'
OLLAMA_MODEL = 'llama3.2:3b' # Fast and great for JSON extraction

# ── edge-tts voices ────────────────────────────────────────────────────────────
# Microsoft Guy — One of the most natural news/narration voices
TTS_VOICE = 'en-US-GuyNeural'


# ── Full Article Fetcher ───────────────────────────────────────────────────────
def fetch_full_article(url: str) -> str:
    """Scrape the full article text from a URL using httpx + BeautifulSoup."""
    if not url or not url.startswith('http'):
        return ''
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
        if resp.status_code != 200:
            return ''
        if not BS4_AVAILABLE:
            # Fallback: basic regex strip
            text = re.sub(r'<[^>]+>', ' ', resp.text)
            return re.sub(r'\s+', ' ', text).strip()[:6000]
        soup = BeautifulSoup(resp.text, 'html.parser')
        # Remove noise elements
        for tag in soup(['script', 'style', 'nav', 'header', 'footer',
                         'aside', 'form', 'iframe', 'noscript', 'figure']):
            tag.decompose()
        # Prefer article/main body
        body = (
            soup.find('article') or
            soup.find('main') or
            soup.find(class_=re.compile(r'article|content|story|body|post', re.I)) or
            soup.body
        )
        if not body:
            return ''
        paragraphs = body.find_all(['p', 'h1', 'h2', 'h3'])
        text = ' '.join(p.get_text(separator=' ', strip=True) for p in paragraphs)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:3500]
    except Exception as e:
        print(f'[ArticleFetch] Failed to fetch {url}: {e}')
        return ''


# ── local fallback (instant, no network) ──────────────────────────────────────
def local_summarize(text, max_sentences=2):
    """Score-based sentence extraction — used when Ollama is unavailable."""
    if not text or len(text.strip()) < 20:
        return {
            'summary': text[:200] + '...' if len(text) > 200 else text,
            'bullets': [],
            'key_phrases': []
        }
    text = text.strip()
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 18]
    if not sentences:
        return {
            'summary': text[:200] + '...' if len(text) > 200 else text,
            'bullets': [],
            'key_phrases': []
        }
    scored = []
    for i, sent in enumerate(sentences):
        score = max(0, 10 - i) * 1.5
        l = len(sent)
        if 40 <= l <= 200:
            score += 5
        elif l > 200:
            score += 2
        if re.search(r'\b\d[\d,.%$]+', sent):
            score += 4
        if re.search(
            r'\b(announced|confirmed|revealed|signed|launched|approved|rejected|'
            r'surged|dropped|beat|won|lost|agreed|said|warned|called|urged)\b',
            sent, re.I
        ):
            score += 3
        score += min(len(re.findall(r'\b[A-Z][a-z]{2,}\b', sent)), 4)
        scored.append((score, i, sent))
    scored.sort(key=lambda x: -x[0])
    top2    = sorted(scored[:max_sentences], key=lambda x: x[1])
    summary = ' '.join(x[2] for x in top2)
    bullets = [
        (s[:107] + '...') if len(s) > 110 else s
        for _, _, s in scored[max_sentences:max_sentences + 4]
    ][:3]
    key_phrases = list(dict.fromkeys(
        re.findall(r'\b[A-Z][a-z]+(?: [A-Z][a-z]+)+|\b\d[\d,.%$]+\b', text)
    ))[:6]
    return {
        'summary': summary or text[:200] + '...',
        'bullets': bullets,
        'key_phrases': key_phrases,
        'impact': 'Medium',
        'sentiment': 'Neutral',
        'action': 'Watch',
        'sectors': []
    }




# ── Ollama summarization ───────────────────────────────────────────────────────
def ollama_summarize(content, title=''):
    """
    Call local Ollama to produce a focused 3-section intelligence briefing.
    Returns JSON-like dict with key structured fields.
    """
    prompt = (
        "You are OctoIntel, an elite AI news intelligence system.\n\n"
        "Your job is to convert raw news into a highly focused, 3-section intelligence briefing.\n\n"
        "Analyze the news below and return ONLY valid JSON in the exact structure provided.\n\n"
        "-------------------------------------\n\n"
        "{\n"
        "  \"executive_briefing\": \"A concise, professional 2-3 sentence paragraph summarizing the event. "
        "Cover WHAT happened, WHO is involved, and WHY it matters. Do not repeat sentences.\",\n\n"
        "  \"key_developments\": [\n"
        "    \"Point 1: Detailed factual statement of a key event or statistic\",\n"
        "    \"Point 2: Supporting detail or quote context\",\n"
        "    \"Point 3: Another distinct key fact\"\n"
        "  ],\n\n"
        "  \"outlook\": \"A cohesive 1-2 sentence outlook explaining the broader implications or what to watch next.\",\n\n"
        "  \"affected_sectors\": [\"SectorName1\", \"SectorName2\"],\n"
        "  \"exposure\": \"Who or what is most impacted (specific companies, industries, regions, or groups)\",\n"
        "  \"risk_level\": \"High | Medium | Low\",\n\n"
        "  \"signal\": {\n"
        "    \"action\": \"Buy | Sell | Watch\",\n"
        "    \"confidence\": 0,\n"
        "    \"reason\": \"Concise reasoning behind this action signal\"\n"
        "  },\n\n"
        "  \"octointel_score\": 0\n"
        "}\n\n"
        "-------------------------------------\n\n"
        "STRICT RULES:\n\n"
        "1. Output MUST be valid JSON only (no extra text, no markdown backticks outside of content, no explanation).\n"
        "2. \"key_developments\" MUST contain 3 to 5 distinct points. Do not force 5 if the article is short.\n"
        "3. DO NOT repeat or copy sentences word-for-word between 'executive_briefing', 'key_developments', and 'outlook'. Every single sentence in the JSON output must be unique and phrased differently.\n"
        "4. DO NOT use placeholder values like \"sector1\", \"sector2\", \"sector3\", \"SectorName1\", or \"SectorName2\". Identify actual industries/sectors affected (e.g. \"Government\", \"Education\", \"Technology\", \"Finance\", \"Energy\") or return an empty list `[]`.\n"
        "5. Be SPECIFIC: use names, numbers, percentages, dates, and locations from the text.\n"
        "6. Write in an authoritative, Bloomberg-style tone.\n"
        "7. If uncertain, lower confidence instead of guessing.\n"
        "8. \"octointel_score\" must reflect overall importance/market impact (0–100).\n\n"
        "-------------------------------------\n\n"
        f"News:\nTITLE: {title}\n"
        f"ARTICLE SOURCE: {content[:3500]}"
    )
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f'{OLLAMA_URL}/api/generate',
                json={
                    'model': OLLAMA_MODEL, 
                    'prompt': prompt, 
                    'stream': False, 
                    'format': 'json',
                    'options': {'temperature': 0.3}
                }
            )
        if resp.status_code != 200:
            return None
        
        import json
        data = json.loads(resp.json().get('response', '{}'))
        
        signal = data.get('signal', {})
        
        # Clean up any lazy placeholders the model might still return
        sectors = data.get('affected_sectors', [])
        clean_sectors = [s for s in sectors if s.lower() not in ['sector1', 'sector2', 'sector3', 'sectorname1', 'sectorname2']]
        
        return {
            'summary': data.get('executive_briefing', ''),
            'bullets': data.get('key_developments', [])[:7],
            'outlook': data.get('outlook', ''),
            'impact': data.get('risk_level', 'Medium'),
            'sentiment': 'Neutral',
            'action': signal.get('action', 'Watch'),
            'sectors': clean_sectors,
            'confidence': signal.get('confidence', 70),
            'reasoning': signal.get('reason', ''),
            'exposure': data.get('exposure', ''),
            'score': data.get('octointel_score', 0)
        }
    except Exception as e:
        print(f'[Ollama] Intelligence parsing error: {e}')
    return None


def generate_ai_summary(content, title=''):
    """Strategy: Try local Ollama first, fallback to offline sentence scorer."""
    if not content or len(content.strip()) < 10:
        return {'summary': 'Content too short to analyze.', 'bullets': [], 'key_phrases': []}

    # 1. Try local Ollama (Zero cost)
    result = ollama_summarize(content, title)
    if result: return result

    # 2. Last resort local scorer (Instant, completely offline)
    full_text = f"{title}. {content}" if title else content
    return local_summarize(full_text)


# ── edge-tts async helper ──────────────────────────────────────────────────────
async def _edge_tts_bytes(text: str, voice: str) -> bytes:
    # rate: +5% Energetic but clear delivery; pitch: +0Hz Natural inflection
    communicate = edge_tts.Communicate(text, voice, rate='+5%', pitch='+0Hz')
    chunks = []
    async for chunk in communicate.stream():
        if chunk['type'] == 'audio':
            chunks.append(chunk['data'])
    return b''.join(chunks)


# ── Routes ─────────────────────────────────────────────────────────────────────

@ai_bp.route('/ai_summary', methods=['POST'])
def api_ai_summary():
    """
    Generate AI summary using Ollama.
    Falls back to local scorer if Ollama is offline.
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    news_id = data.get('news_id')
    content = data.get('content', '').strip()
    title   = data.get('title', '').strip()
    url     = data.get('url', '').strip()
    db_article = None
    import json

    # 1. Attempt to find existing article in the database to check cache
    try:
        if news_id:
            db_article = get_news_by_id(news_id)
        else:
            found_id = find_duplicate_news(title, url)
            if found_id:
                db_article = get_news_by_id(found_id)
                news_id = found_id
    except Exception as e:
        print(f"[CacheCheck] DB check failed: {e}")

    # 2. If already analyzed, return cached results immediately
    if db_article and db_article.get('ai_summary'):
        print(f"[CacheHit] Returning cached AI analysis for article: {db_article['title']}")
        bullets = []
        if db_article.get('ai_bullets'):
            try:
                bullets = json.loads(db_article['ai_bullets'])
            except:
                bullets = [b.strip() for b in db_article['ai_bullets'].split('\n') if b.strip()]
        
        sectors = []
        if db_article.get('ai_sectors'):
            sectors = [s.strip() for s in db_article['ai_sectors'].split(',') if s.strip()]

        return jsonify({
            'success': True,
            'summary':        db_article.get('ai_summary', ''),
            'bullets':        bullets,
            'outlook':        db_article.get('ai_outlook', ''),
            'key_phrases':    [],
            'impact':         db_article.get('ai_impact', 'Medium'),
            'sentiment':      db_article.get('ai_sentiment', 'Neutral'),
            'action':         db_article.get('ai_action', 'Watch'),
            'sectors':        sectors,
            'confidence':     db_article.get('ai_confidence', 70),
            'reasoning':      db_article.get('ai_reasoning', ''),
            'exposure':       db_article.get('ai_exposure', ''),
            'score':          db_article.get('octo_score', 0)
        }), 200

    # 3. If not cached, fetch full text and generate analysis
    full_text = ''
    if url:
        print(f'[OctoIntel] Fetching full article from: {url}')
        full_text = fetch_full_article(url)
        if full_text:
            print(f'[OctoIntel] Fetched {len(full_text)} chars from URL')

    if len(full_text) > len(content):
        content = full_text

    if not content:
        return jsonify({'error': 'content is required'}), 400

    try:
        result = generate_ai_summary(content, title)
        
        # 4. Save results back to the database if we have a valid article row
        if news_id:
            try:
                update_news_ai(
                    news_id=news_id,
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
                print(f"[CacheSave] Cached AI analysis to DB for news_id: {news_id}")
            except Exception as db_err:
                print(f"[CacheSave] Failed to save AI analysis cache: {db_err}")
                
        return jsonify({
            'success': True,
            'summary':        result.get('summary', ''),
            'bullets':        result.get('bullets', []),
            'outlook':        result.get('outlook', ''),
            'key_phrases':    result.get('key_phrases', []),
            'impact':         result.get('impact', 'Medium'),
            'sentiment':      result.get('sentiment', 'Neutral'),
            'action':         result.get('action', 'Watch'),
            'sectors':        result.get('sectors', []),
            'confidence':     result.get('confidence', 70),
            'reasoning':      result.get('reasoning', ''),
            'exposure':       result.get('exposure', ''),
            'score':          result.get('score', 0)
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/ai_summarize_batch', methods=['POST'])
def api_ai_summarize_batch():
    """Batch summarize multiple articles."""
    data = request.get_json()
    if not data or 'articles' not in data:
        return jsonify({'error': 'No articles provided'}), 400

    results = []
    for article in data['articles']:
        content = article.get('content', '').strip()
        title   = article.get('title', '').strip()
        result  = generate_ai_summary(content, title)
        results.append({
            'title':       title,
            'summary':     result.get('summary', ''),
            'bullets':     result.get('bullets', []),
            'key_phrases': result.get('key_phrases', []),
            'impact':      result.get('impact', 'Medium'),
            'sentiment':   result.get('sentiment', 'Neutral'),
            'action':      result.get('action', 'Watch'),
            'sectors':     result.get('sectors', []),
            'confidence':  result.get('confidence', 70),
            'reasoning':   result.get('reasoning', ''),
            'score':       result.get('score', 0)
        })

    return jsonify({'success': True, 'count': len(results), 'results': results}), 200


@ai_bp.route('/tts', methods=['POST'])
def api_tts():
    """
    Free high-quality TTS via edge-tts (Microsoft Edge voices).
    Returns audio/mpeg stream — no API key required.
    """
    data = request.get_json()
    if not data or not data.get('text'):
        return jsonify({'error': 'text is required'}), 400

    text  = data['text'].strip()[:4500]
    voice = data.get('voice', TTS_VOICE)

    try:
        # Robust way to run async in sync Flask route
        try:
            # Try to get the existing loop
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            if loop.is_running():
                # If loop is running (e.g. in some server environments), 
                # we need to run this in a thread or use another strategy.
                # For Flask, usually it's not running in the main thread's loop.
                import threading
                result_container = []
                def run_in_thread():
                    new_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(new_loop)
                    communicate = edge_tts.Communicate(text, voice, rate='+30%', pitch='+0Hz')
                    
                    async def get_audio_bytes():
                        chunks = []
                        async for chunk in communicate.stream():
                            if chunk['type'] == 'audio':
                                chunks.append(chunk['data'])
                        return b''.join(chunks)
                        
                    result_container.append(new_loop.run_until_complete(get_audio_bytes()))
                    new_loop.close()
                
                t = threading.Thread(target=run_in_thread)
                t.start()
                t.join()
                audio = result_container[0] if result_container else None
            else:
                audio = loop.run_until_complete(_edge_tts_bytes(text, voice))
        except Exception as e:
            print(f"[TTS Error] {e}")
            return jsonify({'error': f"TTS Generation failed: {str(e)}"}), 500

        if not audio:
            return jsonify({'error': 'TTS returned empty audio'}), 500

        return Response(
            audio,
            mimetype='audio/mpeg',
            headers={
                'Content-Disposition': 'inline',
                'Cache-Control':       'no-cache',
            }
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/chat', methods=['POST'])
def api_chat():
    """
    OctoAI News Assistant — powered by Ollama llama3.2:3b.
    Accepts a conversation history and returns the next assistant reply.
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    messages = data.get('messages', [])
    if not messages:
        return jsonify({'error': 'messages is required'}), 400

    # Fetch latest 20 news articles for real-time assistant context
    db_news = []
    try:
        db_news = get_all_news(limit=25)
    except Exception as e:
        print(f"[Chat] Failed to fetch news context from DB: {e}")

    news_context = ""
    if db_news:
        news_context = "\n\nCURRENT NEWS CONTEXT (Use this real-time news to answer questions about latest headlines/events):\n"
        for i, art in enumerate(db_news):
            desc = art.get('description', '') or ''
            news_context += f"- [{art.get('category', 'News')}] Title: {art['title']} | Summary: {desc[:150]}\n"

    system_msg = (
        'You are OctoIntel, an elite news assistant and analytical bot on the OctoIntel platform. '
        'RULES:\n'
        '1. Only discuss news, current events, politics, business, sports, technology, health, stock market, entertainment, science. For non-news queries, politely refuse by saying: "I can only discuss news topics."\n'
        '2. Always present your response in a highly structured, point-wise format. Avoid long paragraphs.\n'
        '3. Start with a bold header "**SUMMARY:**" followed by a concise 1-2 sentence summary of the news or response.\n'
        '4. Use a bold header like "**KEY DETAILS:**" or "**ANALYSIS:**" followed by a clean bulleted list (using "-") of the key facts, implications, or figures.\n'
        '5. Keep your tone professional, concise, and analytical, like an editor at Bloomberg.\n'
        '6. Always end your response with: "OctoIntel — here to connect you to the world."'
        f'{news_context}'
    )

    chat_messages = [{'role': 'system', 'content': system_msg}] + messages

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f'{OLLAMA_URL}/api/chat',
                json={
                    'model': OLLAMA_MODEL,
                    'messages': chat_messages,
                    'stream': False,
                }
            )
        if resp.status_code != 200:
            return jsonify({'error': f'Ollama returned {resp.status_code}'}), 502

        reply = resp.json().get('message', {}).get('content', '').strip()
        if not reply:
            return jsonify({'error': 'Empty response from Ollama'}), 502

        return jsonify({'success': True, 'reply': reply}), 200

    except httpx.TimeoutException:
        return jsonify({'error': 'Ollama timed out. Make sure it is running.'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/health', methods=['GET'])
def api_health():
    """Health check — reports Ollama status."""
    ollama_ok = False
    try:
        r = httpx.get(f'{OLLAMA_URL}/api/tags', timeout=3.0)
        ollama_ok = r.status_code == 200
    except Exception:
        pass

    return jsonify({
        'success':      True,
        'status':       'healthy',
        'ollama':       ollama_ok,
        'ollama_model': OLLAMA_MODEL,
        'tts':          'edge-tts (Microsoft, free)',
        'message':      'Powered by Ollama + edge-tts — 100% free',
    }), 200
