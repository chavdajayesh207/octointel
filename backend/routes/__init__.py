"""
OctoIntel - Routes Package
Contains all API route blueprints
"""

from flask import Blueprint

# Create blueprints
news_bp = Blueprint('news', __name__, url_prefix='/api')
ai_bp = Blueprint('ai', __name__, url_prefix='/api')
auth_bp = Blueprint('auth', __name__, url_prefix='/api')

# Import route modules to register them with the blueprints
from routes import news, ai, auth
