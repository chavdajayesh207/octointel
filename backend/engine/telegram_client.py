"""
OctoIntel - Telegram Notification Client
Delivers real-time AI news intelligence and trading signals directly to Telegram.
"""

import httpx

TELEGRAM_BOT_TOKEN = "8835885854:AAEkZRff2s1I0z2-fUGvWhFk7LNyTLdsL2E"
# Note: You can broadcast to a channel by its public username (e.g. '@yourchannel')
# or to a private chat/group by its unique numerical chat ID.
# Let's set a default channel or chat.
# To start, we'll try to retrieve the chat_id from Flask app context or use a default channel.
# If you create a channel, you can make the bot an admin and set the chat_id to the '@channelname'.
# For now, let's use a placeholder channel or a fallback config so users can customize it.
DEFAULT_CHAT_ID = "@octointel_alerts" 

def send_telegram_alert(item, chat_id=None):
    """
    Sends a beautifully structured Bloomberg-style markdown intelligence summary
    to the designated Telegram chat/channel.
    """
    target_chat = chat_id or DEFAULT_CHAT_ID
    if not target_chat:
        print("[Telegram Client] No chat_id configured. Skipping alert.")
        return False

    title = item.get('title', 'Breaking Intelligence Alert')
    summary = item.get('description', '')  # The processed item stores the AI summary under 'description'
    action = item.get('ai_action', 'Watch')
    confidence = item.get('ai_confidence', 70)
    score = item.get('octo_score', 50)
    sectors = item.get('ai_sectors', 'General')
    impact = item.get('ai_impact', 'Medium')
    source = item.get('source', 'OctoIntel')
    url = item.get('url', 'http://localhost:5000')

    # Format sentiment/signal indicator emoji
    indicator = "🔵"
    if action == "Buy":
        indicator = "🟢"
    elif action == "Sell":
        indicator = "🔴"

    # Elegant Bloomberg-style markdown message layout
    message = (
        f"🚨 *OCTOINTEL ALERT* | *Score: {score}/100*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📣 *{title}*\n\n"
        f"📝 *AI Intelligence Summary:*\n{summary}\n\n"
        f"{indicator} *Signal:* `{action}` (Confidence: {confidence}%)\n"
        f"📊 *Impact:* {impact} | *Sectors:* {sectors}\n"
        f"📰 *Source:* {source}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🌐 [Open OctoIntel Dashboard]({url})"
    )

    url_endpoint = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": target_chat,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": False
    }

    try:
        # Increase timeout to keep it stable
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url_endpoint, json=payload)
        if resp.status_code == 200:
            print(f"[Telegram Client] Alert successfully sent to {target_chat}")
            return True
        else:
            print(f"[Telegram Client] Telegram API returned code {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        print(f"[Telegram Client] Network error sending alert to Telegram: {e}")
        return False
