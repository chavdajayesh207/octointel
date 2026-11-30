"""
OctoIntel - Flask Backend Application
AI-powered news and weather platform with SQLite database
"""

from flask import Flask, Response, request, send_file
from database import init_db, cleanup_old_news, cleanup_subgenre_orphans
from datetime import timedelta
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

# Path to the actual frontend HTML
FRONTEND_HTML = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'index.html')

def create_app():
    """Application factory for Flask app"""
    app = Flask(__name__)
    app.config['DATABASE'] = os.path.join(os.path.dirname(__file__), 'octointel.db')
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'octointel-platform-super-secret-key-2024-xK9mP2qR')
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = True

    # ── EMAIL CONFIGURATION ──────────────────────────────────────────────────
    # Primary OctoIntel email: octointellive@gmail.com
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = 'octointellive@gmail.com'
    app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')  # Gmail App Password (set in .env)
    app.config['MAIL_DEFAULT_SENDER'] = 'octointellive@gmail.com'

    # Initialize database
    init_db(app.config['DATABASE'])

    # Register routes
    from routes import news_bp, ai_bp, auth_bp
    app.register_blueprint(news_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(auth_bp)

    # ── CORS: reflect the request origin (needed for credentials) ────────────────
    ALLOWED_ORIGINS = {
        'http://localhost:5000',
        'http://127.0.0.1:5000',
        'http://localhost:3000',
        'null',   # file:// pages send "null" as the origin
    }

    @app.after_request
    def add_cors(response):
        origin = request.headers.get('Origin', '')
        if origin in ALLOWED_ORIGINS or not origin:
            response.headers['Access-Control-Allow-Origin'] = origin or '*'
        else:
            response.headers['Access-Control-Allow-Origin'] = 'http://127.0.0.1:5000'
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return response

    @app.before_request
    def handle_preflight():
        if request.method == 'OPTIONS':
            origin = request.headers.get('Origin', '*')
            resp = Response()
            resp.headers['Access-Control-Allow-Origin'] = origin
            resp.headers['Access-Control-Allow-Credentials'] = 'true'
            resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
            resp.headers['Access-Control-Allow-Headers'] = 'Content-Type'
            return resp, 200

    @app.route('/api/static/logo')
    def server_logo():
        logo_path = os.path.join(os.path.dirname(__file__), 'static', 'vox_logo_transparent.png')
        if os.path.exists(logo_path):
            return send_file(logo_path, mimetype='image/png')
        return "Not found", 404

    @app.route('/api/config')
    def server_config():
        """Serve public config (API keys) to the frontend."""
        from flask import jsonify
        return jsonify({
            'success': True,
            'currents': os.environ.get('API_KEY_CURRENTS', ''),
            'gnews': os.environ.get('API_KEY_GNEWS', ''),
            'wnews': os.environ.get('API_KEY_WNEWS', ''),
            'newsapi': os.environ.get('API_KEY_NEWSAPI', ''),
            'thenewsapi': os.environ.get('API_KEY_THENEWSAPI', '')
        }), 200

    @app.route('/')
    def index():
        """Serve the OctoIntel frontend HTML."""
        html_path = os.path.realpath(FRONTEND_HTML)
        if os.path.exists(html_path):
            return send_file(html_path, mimetype='text/html')
        # Fallback info page if HTML not found
        return Response(
            '<h2 style="font-family:sans-serif;padding:2rem">OctoIntel backend running.<br>'
            '<a href="/api/health">/api/health</a></h2>',
            mimetype='text/html'
        )

    # Cleanup old news on each request (keeps DB slim)
    @app.before_request
    def auto_cleanup():  # noqa: F811
        """Run cleanup before each request to remove news older than 1 day"""
        try:
            cleanup_old_news(app.config['DATABASE'], days=1)
            cleanup_subgenre_orphans()
        except Exception as e:
            print(f"Auto-cleanup error: {e}")

    # Start the Octo Intelligence Engine (O.I.E.) background manager
    try:
        from engine.manager import engine_manager
        engine_manager.start()
    except Exception as e:
        print(f"[O.I.E.] Failed to start intelligence engine: {e}")

    # Auto-start background AI summarizer to process any un-analyzed articles
    try:
        from routes.news import start_background_summarization
        start_background_summarization()
        print("[Startup] Background AI summarizer triggered for un-analyzed articles.")
    except Exception as e:
        print(f"[Startup] BG-Summarizer trigger failed: {e}")

    return app


# Create app at module level so gunicorn can find it: gunicorn app:app
app = create_app()

if __name__ == '__main__':
    print("Starting OctoIntel Backend...")
    print("─" * 45)
    print("  🌐  Frontend: http://localhost:5000")
    print("─" * 45)
    print("  POST /api/add_news     - Add news article")
    print("  GET  /api/get_news     - Get all news")
    print("  POST /api/auth/register - Sign up")
    print("  POST /api/auth/login    - Log in")
    print("  POST /api/auth/logout   - Log out")
    print("  GET  /api/auth/me       - Session check")
    print("  POST /api/ai_summary   - AI summary")
    print("  POST /api/tts          - Reporter TTS voice")
    print("  GET  /api/health       - Health check")
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
