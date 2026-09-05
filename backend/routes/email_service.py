"""
OctoIntel - Email Service
Primary sender: octointellive@gmail.com
Handles: Welcome emails, Password Reset emails, News Digest emails
"""

import smtplib
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# ── OctoIntel Brand Constants ─────────────────────────────────────────────────
BRAND_NAME      = "OctoIntel"
BRAND_SUBTITLE  = "AI-Powered Intelligence, Delivered to You"
BRAND_COLOR     = "#e8192c"
BRAND_EMAIL     = "octointellive@gmail.com"
BRAND_SITE      = "http://localhost:5000"

# ── SMTP Config (loaded from Flask app.config at send time) ───────────────────
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT   = 587

# ──────────────────────────────────────────────────────────────────────────────
# BASE HTML LAYOUT
# ──────────────────────────────────────────────────────────────────────────────
def _base_html(content_html: str) -> str:
    """Wrap email content in the branded OctoIntel base layout."""
    year = datetime.now().year
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{BRAND_NAME}</title>
</head>
<body style="margin:0;padding:0;background-color:#07070d;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#07070d;padding:24px 0;">
    <tr>
      <td align="center">
        <table width="600" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;width:100%;background:#0c0c15;border-radius:16px;overflow:hidden;border:1px solid rgba(255,255,255,0.06);box-shadow:0 32px 80px rgba(0,0,0,0.6);">

          <!-- HEADER BANNER -->
          <tr>
            <td style="background:linear-gradient(135deg,#0c0c15 0%,#11111c 100%);border-bottom:3px solid {BRAND_COLOR};padding:36px 40px;text-align:center;">
              <!-- Brand Name -->
              <div style="margin-bottom:8px;">
                <span style="display:inline-block;background:{BRAND_COLOR};color:#fff;font-family:Georgia,serif;font-size:32px;font-weight:900;padding:4px 14px 6px;border-radius:5px;letter-spacing:-0.02em;line-height:1.2;">{BRAND_NAME}</span>
              </div>
              <!-- Subtitle -->
              <p style="margin:0;color:rgba(255,255,255,0.4);font-size:11px;font-weight:600;letter-spacing:0.22em;text-transform:uppercase;">{BRAND_SUBTITLE}</p>
            </td>
          </tr>

          <!-- MAIN CONTENT -->
          <tr>
            <td style="padding:40px;">
              {content_html}
            </td>
          </tr>

          <!-- FOOTER -->
          <tr>
            <td style="background:#070710;border-top:1px solid rgba(255,255,255,0.05);padding:24px 40px;text-align:center;">
              <p style="margin:0 0 8px;color:rgba(255,255,255,0.25);font-size:11px;letter-spacing:0.08em;">
                &copy; {year} {BRAND_NAME} &nbsp;&bull;&nbsp; AI-Powered Intelligence Platform
              </p>
              <p style="margin:0;color:rgba(255,255,255,0.15);font-size:10px;">
                This email was sent from <a href="mailto:{BRAND_EMAIL}" style="color:{BRAND_COLOR};text-decoration:none;">{BRAND_EMAIL}</a>
                &nbsp;&bull;&nbsp;
                <a href="{BRAND_SITE}" style="color:rgba(255,255,255,0.3);text-decoration:none;">Visit OctoIntel</a>
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


# ──────────────────────────────────────────────────────────────────────────────
# SMTP SENDER (CORE)
# ──────────────────────────────────────────────────────────────────────────────
def _send_email(to_email: str, subject: str, html_body: str, plain_body: str = '') -> bool:
    """Low-level SMTP sender using octointellive@gmail.com."""
    try:
        msg = MIMEMultipart('alternative')
        msg['From']    = f"{BRAND_NAME} <{BRAND_EMAIL}>"
        msg['To']      = to_email
        msg['Subject'] = subject
        msg['Reply-To'] = BRAND_EMAIL

        if plain_body:
            msg.attach(MIMEText(plain_body, 'plain', 'utf-8'))
        msg.attach(MIMEText(html_body, 'html', 'utf-8'))

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(BRAND_EMAIL, 'wgoh shhm exzb rrxq')
            server.send_message(msg)

        print(f"[Email] ✓ Sent '{subject}' to {to_email}")
        return True

    except Exception as e:
        print(f"[Email] ✗ Failed to send '{subject}' to {to_email}: {e}")
        return False


def _send_async(to_email: str, subject: str, html_body: str, plain_body: str = ''):
    """Fire-and-forget: send email in a background thread (non-blocking)."""
    thread = threading.Thread(
        target=_send_email,
        args=(to_email, subject, html_body, plain_body),
        daemon=True
    )
    thread.start()


# ──────────────────────────────────────────────────────────────────────────────
# 1. WELCOME EMAIL
# ──────────────────────────────────────────────────────────────────────────────
def send_welcome_email(username: str, recipient_email: str):
    """Send a premium branded welcome email to a newly registered user."""
    subject = f"Welcome to OctoIntel, {username}! 🐙"

    content_html = f"""
      <!-- Greeting -->
      <h1 style="margin:0 0 8px;color:#eeeef5;font-family:Georgia,serif;font-size:26px;font-weight:800;letter-spacing:-0.02em;">
        Welcome aboard, <span style="color:{BRAND_COLOR};">{username}</span>! 🎉
      </h1>
      <p style="margin:0 0 32px;color:rgba(180,180,210,0.7);font-size:13px;letter-spacing:0.02em;">
        Your intelligence briefing starts now.
      </p>

      <!-- Divider -->
      <div style="height:1px;background:linear-gradient(90deg,transparent,rgba(232,25,44,0.4),transparent);margin-bottom:32px;"></div>

      <!-- Main Message -->
      <p style="margin:0 0 18px;color:#c8c8e0;font-size:15px;line-height:1.8;text-align:center;">
        Thank you for connecting with <strong style="color:#eeeef5;">{BRAND_NAME}</strong> — your prime source for AI-powered news intelligence.
      </p>
      <p style="margin:0 0 32px;color:#c8c8e0;font-size:15px;line-height:1.8;text-align:center;">
        You now have access to real-time global news, deep AI insights, and market analysis tailored precisely to your profile.
      </p>

      <!-- Feature Cards -->
      <table width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-bottom:32px;">
        <tr>
          <td width="33%" style="padding:0 6px 0 0;vertical-align:top;">
            <div style="background:rgba(232,25,44,0.06);border:1px solid rgba(232,25,44,0.2);border-radius:10px;padding:18px 14px;text-align:center;">
              <div style="font-size:24px;margin-bottom:8px;">⚡</div>
              <p style="margin:0 0 4px;color:#eeeef5;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;">Real-Time</p>
              <p style="margin:0;color:rgba(180,180,210,0.6);font-size:11px;line-height:1.4;">Live breaking news as it happens</p>
            </div>
          </td>
          <td width="33%" style="padding:0 3px;vertical-align:top;">
            <div style="background:rgba(78,142,247,0.06);border:1px solid rgba(78,142,247,0.2);border-radius:10px;padding:18px 14px;text-align:center;">
              <div style="font-size:24px;margin-bottom:8px;">🤖</div>
              <p style="margin:0 0 4px;color:#eeeef5;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;">AI Analysis</p>
              <p style="margin:0;color:rgba(180,180,210,0.6);font-size:11px;line-height:1.4;">Deep intelligence on every story</p>
            </div>
          </td>
          <td width="33%" style="padding:0 0 0 6px;vertical-align:top;">
            <div style="background:rgba(0,200,150,0.06);border:1px solid rgba(0,200,150,0.2);border-radius:10px;padding:18px 14px;text-align:center;">
              <div style="font-size:24px;margin-bottom:8px;">📊</div>
              <p style="margin:0 0 4px;color:#eeeef5;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;">Market Intel</p>
              <p style="margin:0;color:rgba(180,180,210,0.6);font-size:11px;line-height:1.4;">Signals, scores & sector impact</p>
            </div>
          </td>
        </tr>
      </table>

      <!-- CTA Button -->
      <div style="text-align:center;margin-bottom:32px;">
        <a href="{BRAND_SITE}" style="display:inline-block;background:{BRAND_COLOR};color:#fff;font-size:13px;font-weight:700;padding:13px 32px;border-radius:8px;text-decoration:none;letter-spacing:0.06em;text-transform:uppercase;box-shadow:0 4px 18px rgba(232,25,44,0.4);">
          Launch OctoIntel →
        </a>
      </div>

      <!-- Divider -->
      <div style="height:1px;background:rgba(255,255,255,0.06);margin-bottom:24px;"></div>

      <!-- Sign off -->
      <p style="margin:0;color:rgba(180,180,210,0.5);font-size:13px;line-height:1.7;">
        Stay sharp,<br>
        <strong style="color:#eeeef5;">The OctoIntel Team</strong><br>
        <span style="color:{BRAND_COLOR};font-size:11px;letter-spacing:0.12em;text-transform:uppercase;">AI · Intelligence · World</span>
      </p>
    """

    plain_body = f"""Welcome to OctoIntel, {username}!

Thank you for joining OctoIntel — the AI-powered news intelligence platform.

You now have access to real-time global news, AI-powered insights, market signals, and crypto intelligence.

Get started: {BRAND_SITE}

Stay sharp,
The OctoIntel Team
"""
    _send_async(recipient_email, subject, _base_html(content_html), plain_body)


# ──────────────────────────────────────────────────────────────────────────────
# 2. PASSWORD RESET EMAIL
# ──────────────────────────────────────────────────────────────────────────────
def send_reset_email(recipient_email: str, token: str, username: str) -> bool:
    """Send a branded password reset email with large 6-digit token display."""
    subject = "Your OctoIntel Password Reset Code"

    content_html = f"""
      <!-- Title -->
      <h1 style="margin:0 0 8px;color:#eeeef5;font-family:Georgia,serif;font-size:24px;font-weight:800;letter-spacing:-0.02em;">
        Password Reset Request
      </h1>
      <p style="margin:0 0 32px;color:rgba(180,180,210,0.6);font-size:13px;">
        Hi <strong style="color:#eeeef5;">{username}</strong>, we received a request to reset your OctoIntel password.
      </p>

      <!-- Divider -->
      <div style="height:1px;background:linear-gradient(90deg,transparent,rgba(232,25,44,0.4),transparent);margin-bottom:32px;"></div>

      <!-- Token Display -->
      <p style="margin:0 0 14px;color:rgba(180,180,210,0.6);font-size:12px;text-align:center;text-transform:uppercase;letter-spacing:0.14em;">
        Your One-Time Reset Code
      </p>
      <div style="text-align:center;margin-bottom:12px;">
        <div style="display:inline-block;background:rgba(232,25,44,0.08);border:2px solid rgba(232,25,44,0.35);border-radius:12px;padding:20px 40px;">
          <span style="font-family:'Courier New',monospace;font-size:42px;font-weight:900;color:{BRAND_COLOR};letter-spacing:0.22em;">{token}</span>
        </div>
      </div>
      <p style="margin:0 0 32px;color:rgba(180,180,210,0.4);font-size:11px;text-align:center;font-style:italic;">
        ⏰ This code expires in <strong style="color:#f0a500;">1 hour</strong>
      </p>

      <!-- Instructions -->
      <div style="background:rgba(78,142,247,0.06);border-left:3px solid rgba(78,142,247,0.5);border-radius:0 8px 8px 0;padding:16px 20px;margin-bottom:32px;">
        <p style="margin:0;color:#c8c8e0;font-size:13px;line-height:1.7;">
          Enter this code in the password reset form on the OctoIntel website to set a new password. 
          Do not share this code with anyone.
        </p>
      </div>

      <!-- Security Warning -->
      <div style="background:rgba(240,165,0,0.06);border:1px solid rgba(240,165,0,0.2);border-radius:8px;padding:14px 18px;margin-bottom:32px;">
        <p style="margin:0;color:rgba(240,165,0,0.8);font-size:12px;line-height:1.6;">
          🔒 <strong>Security Notice:</strong> If you did not request this password reset, please ignore this email. 
          Your account remains secure and no changes have been made.
        </p>
      </div>

      <!-- Divider -->
      <div style="height:1px;background:rgba(255,255,255,0.06);margin-bottom:24px;"></div>

      <!-- Sign off -->
      <p style="margin:0;color:rgba(180,180,210,0.5);font-size:13px;line-height:1.7;">
        Stay secure,<br>
        <strong style="color:#eeeef5;">The OctoIntel Security Team</strong>
      </p>
    """

    plain_body = f"""Password Reset Request — OctoIntel

Hi {username},

Your one-time reset code is: {token}

This code expires in 1 hour.

If you did not request this, please ignore this email.

The OctoIntel Team
"""
    return _send_email(recipient_email, subject, _base_html(content_html), plain_body)


# ──────────────────────────────────────────────────────────────────────────────
# 3. NEWS DIGEST EMAIL
# ──────────────────────────────────────────────────────────────────────────────

# Category → display label mapping
CATEGORY_LABELS = {
    'Finance':      '💰 Finance',
    'Markets':      '📈 Markets',
    'Technology':   '💻 Technology',
    'AI':           '🤖 AI',
    'Crypto':       '₿ Crypto',
    'Geopolitics':  '🌐 Geopolitics',
    'World':        '🌍 World',
    'Sports':       '⚽ Sports',
    'Health':       '🏥 Health',
    'Science':      '🔬 Science',
    'General':      '📰 General',
    'Global News':  '🌏 Global News',
    'Entertainment':'🎬 Entertainment',
}

# Impact badge colors
IMPACT_STYLES = {
    'High':   ('rgba(232,25,44,0.15)', 'rgba(232,25,44,0.5)', '#ff4d5e'),
    'Medium': ('rgba(240,165,0,0.12)',  'rgba(240,165,0,0.4)',  '#f0a500'),
    'Low':    ('rgba(0,200,150,0.12)',  'rgba(0,200,150,0.4)',  '#00c896'),
}

def _article_card_html(article: dict, index: int) -> str:
    """Render a single article as a styled email card."""
    title        = article.get('title', 'Untitled')[:120]
    source       = article.get('source', 'Unknown Source')
    category     = article.get('category', 'General')
    cat_label    = CATEGORY_LABELS.get(category, f'📄 {category}')
    description  = article.get('description') or ''
    if description and len(description) > 200:
        description = description[:197] + '...'
    ai_impact    = article.get('ai_impact', 'Medium')
    octo_score   = article.get('octo_score') or article.get('vox_score') or ''
    article_url  = article.get('url') or BRAND_SITE

    bg_col, border_col, text_col = IMPACT_STYLES.get(ai_impact, IMPACT_STYLES['Medium'])
    score_html = ''
    if octo_score:
        score_html = f'<span style="background:rgba(232,25,44,0.1);border:1px solid rgba(232,25,44,0.25);color:{BRAND_COLOR};font-size:10px;font-weight:800;padding:2px 8px;border-radius:4px;margin-left:6px;">SCORE {octo_score}</span>'

    read_btn = ''
    if article_url and article_url != '#':
        read_btn = f'<a href="{article_url}" style="display:inline-block;background:{BRAND_COLOR};color:#fff;font-size:10px;font-weight:700;padding:6px 14px;border-radius:6px;text-decoration:none;letter-spacing:0.06em;text-transform:uppercase;">Read →</a>'

    desc_html = ''
    if description:
        desc_html = f'<p style="margin:0 0 12px;color:rgba(180,180,210,0.65);font-size:12px;line-height:1.7;">{description}</p>'

    return f"""
    <div style="background:#11111c;border:1px solid rgba(255,255,255,0.06);border-radius:10px;padding:18px;margin-bottom:12px;border-left:3px solid {BRAND_COLOR};">
      <!-- Category + Impact -->
      <div style="margin-bottom:8px;">
        <span style="color:{BRAND_COLOR};font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:0.12em;">{cat_label}</span>
        <span style="background:{bg_col};border:1px solid {border_col};color:{text_col};font-size:9px;font-weight:800;padding:2px 7px;border-radius:4px;margin-left:8px;text-transform:uppercase;">{ai_impact} IMPACT</span>
        {score_html}
      </div>
      <!-- Title -->
      <h3 style="margin:0 0 8px;color:#eeeef5;font-family:Georgia,serif;font-size:15px;font-weight:700;line-height:1.4;letter-spacing:-0.01em;">{title}</h3>
      <!-- Description -->
      {desc_html}
      <!-- Footer -->
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="color:rgba(180,180,210,0.35);font-size:10px;font-family:monospace;">{source}</span>
        {read_btn}
      </div>
    </div>"""


def send_news_digest(user: dict, articles: list) -> bool:
    """
    Send a personalized news digest email to a Pro/Max subscriber.
    Articles should already be filtered by the user's selected topics.
    """
    if not articles:
        return False

    username    = user.get('username', 'Subscriber')
    to_email    = user.get('email')
    tier        = (user.get('subscription_tier') or 'pro').upper()
    topics_list = user.get('_topics_display', 'Your Selected Topics')
    now_str     = datetime.now().strftime('%A, %B %d %Y · %H:%M')

    if not to_email:
        return False

    subject = f"🐙 OctoIntel Intelligence Briefing — {datetime.now().strftime('%b %d, %H:%M')}"

    # Build article cards
    cards_html = ''
    for i, art in enumerate(articles[:12]):  # max 12 per digest
        cards_html += _article_card_html(art, i)

    tier_badge_color = '#4e8ef7' if tier == 'PRO' else BRAND_COLOR

    content_html = f"""
      <!-- Briefing Header -->
      <div style="margin-bottom:28px;">
        <div style="margin-bottom:4px;">
          <span style="background:{tier_badge_color};color:#fff;font-size:9px;font-weight:800;padding:3px 10px;border-radius:4px;text-transform:uppercase;letter-spacing:0.1em;">{tier} PLAN</span>
          <span style="color:rgba(180,180,210,0.4);font-size:10px;margin-left:10px;font-family:monospace;">{now_str}</span>
        </div>
        <h1 style="margin:8px 0 4px;color:#eeeef5;font-family:Georgia,serif;font-size:22px;font-weight:800;letter-spacing:-0.02em;">
          Your Intelligence Briefing
        </h1>
        <p style="margin:0;color:rgba(180,180,210,0.5);font-size:12px;">
          Personalized for <strong style="color:#eeeef5;">{username}</strong> · Topics: <em style="color:{BRAND_COLOR};">{topics_list}</em>
        </p>
      </div>

      <!-- Divider -->
      <div style="height:1px;background:linear-gradient(90deg,{BRAND_COLOR},rgba(232,25,44,0.1),transparent);margin-bottom:28px;"></div>

      <!-- Stats Bar -->
      <div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.05);border-radius:8px;padding:12px 18px;margin-bottom:24px;text-align:center;">
        <span style="color:rgba(180,180,210,0.5);font-size:11px;">
          📡 <strong style="color:#eeeef5;">{len(articles)}</strong> intelligence items curated ·
          🤖 AI-analyzed · 
          ⚡ Real-time data
        </span>
      </div>

      <!-- Articles -->
      {cards_html}

      <!-- CTA -->
      <div style="text-align:center;margin:28px 0 24px;">
        <a href="{BRAND_SITE}" style="display:inline-block;background:{BRAND_COLOR};color:#fff;font-size:13px;font-weight:700;padding:13px 32px;border-radius:8px;text-decoration:none;letter-spacing:0.06em;text-transform:uppercase;box-shadow:0 4px 18px rgba(232,25,44,0.4);">
          View Full Intelligence Dashboard →
        </a>
      </div>

      <!-- Divider -->
      <div style="height:1px;background:rgba(255,255,255,0.06);margin-bottom:20px;"></div>

      <p style="margin:0;color:rgba(180,180,210,0.35);font-size:11px;text-align:center;line-height:1.6;">
        You're receiving this because you have a <strong style="color:{tier_badge_color};">{tier} Plan</strong> subscription.<br>
        Manage your topics and preferences at <a href="{BRAND_SITE}" style="color:{BRAND_COLOR};text-decoration:none;">OctoIntel</a>.
      </p>
    """

    return _send_email(to_email, subject, _base_html(content_html))
