"""
OctoIntel - Auth Routes
User registration, login, logout, and session management
"""

from flask import request, jsonify, session
from routes import auth_bp
from database import get_db_connection
import hashlib
import os
import re
from datetime import datetime, timedelta
import random
import string

# ── Import OctoIntel Email Service ────────────────────────────────────────────
from routes.email_service import send_welcome_email, send_reset_email


def hash_password(password: str, salt: str = None) -> tuple[str, str]:
    """Hash a password using PBKDF2-HMAC-SHA256 with 600,000 iterations."""
    if salt is None:
        salt = os.urandom(16).hex()
    
    hashed = hashlib.pbkdf2_hmac(
        'sha256', 
        password.encode('utf-8'), 
        salt.encode('utf-8'), 
        600000
    ).hex()
    return hashed, salt


def verify_password(password: str, hashed: str, salt: str) -> bool:
    """Verify a password against its PBKDF2 hash."""
    check, _ = hash_password(password, salt)
    return check == hashed


def is_valid_email(email: str) -> bool:
    """Basic email validation."""
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


# ─── REGISTER ────────────────────────────────────────────────────────────────
@auth_bp.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    gender = (data.get('gender') or 'Other').strip()

    # Detailed Validation
    if not username:
        return jsonify({'success': False, 'error': 'Username is required.'}), 400
    if len(username) < 3 or len(username) > 20:
        return jsonify({'success': False, 'error': 'Username must be between 3 and 20 characters.'}), 400
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return jsonify({'success': False, 'error': 'Username can only contain letters, numbers, and underscores.'}), 400
        
    if not email:
        return jsonify({'success': False, 'error': 'Email is required.'}), 400
    if not is_valid_email(email):
        return jsonify({'success': False, 'error': 'Please enter a valid email address.'}), 400
        
    if not password:
        return jsonify({'success': False, 'error': 'Password is required.'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'error': 'Password must be at least 6 characters.'}), 400


    with get_db_connection() as conn:
        cursor = conn.cursor()

        # Check username uniqueness
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        if cursor.fetchone():
            return jsonify({'success': False, 'error': 'Username already taken.'}), 409

        # Check email uniqueness
        cursor.execute('SELECT id FROM users WHERE email = ?', (email,))
        if cursor.fetchone():
            return jsonify({'success': False, 'error': 'An account with this email already exists.'}), 409

        hashed, salt = hash_password(password)

        # Map gender to premium dummy avatar
        avatar_map = {
            'Male': '/static/avatars/male.png',
            'Female': '/static/avatars/female.png',
            'Other': '/static/avatars/other.png'
        }
        avatar_url = avatar_map.get(gender, '/static/avatars/other.png')

        # Special permission for test user
        tier = 'max' if email.lower() == 'final@test.com' else 'free'

        cursor.execute(
            'INSERT INTO users (username, email, password_hash, salt, gender, avatar_url, subscription_tier) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (username, email, hashed, salt, gender, avatar_url, tier)
        )
        conn.commit()
        user_id = cursor.lastrowid

    # Auto-login after successful registration
    session['user_id'] = user_id
    session['username'] = username
    session['email'] = email
    session['avatar_url'] = avatar_url
    session['subscription_tier'] = tier
    session.permanent = True

    # ── Send Welcome Email (non-blocking background thread) ─────────────────
    try:
        send_welcome_email(username=username, recipient_email=email)
    except Exception as e:
        print(f"[Auth] Welcome email failed (non-critical): {e}")

    return jsonify({
        'success': True,
        'message': f'Welcome to OctoIntel, {username}!',
        'user': {
            'id': user_id, 
            'username': username, 
            'email': email, 
            'avatar_url': avatar_url,
            'subscription_tier': tier
        }
    }), 201


# ─── LOGIN ────────────────────────────────────────────────────────────────────
@auth_bp.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('identifier') or '').strip()  # email or username
    password = data.get('password') or ''

    if not identifier or not password:
        return jsonify({'success': False, 'error': 'Please fill in all fields.'}), 400

    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Allow login by email OR username
        cursor.execute(
            'SELECT * FROM users WHERE email = ? OR username = ?',
            (identifier.lower(), identifier)
        )
        user = cursor.fetchone()

    if not user:
        return jsonify({'success': False, 'error': 'Invalid credentials.'}), 401

    if not verify_password(password, user['password_hash'], user['salt']):
        return jsonify({'success': False, 'error': 'Invalid credentials.'}), 401

    session['user_id'] = user['id']
    session['username'] = user['username']
    session['email'] = user['email']
    session['avatar_url'] = user['avatar_url']
    session['subscription_tier'] = user['subscription_tier']
    session['subscription_topics'] = user['subscription_topics']
    session.permanent = True

    return jsonify({
        'success': True,
        'message': f'Welcome back, {user["username"]}!',
        'user': {
            'id': user['id'], 
            'username': user['username'], 
            'email': user['email'],
            'avatar_url': user['avatar_url'],
            'subscription_tier': user['subscription_tier'],
            'subscription_topics': user['subscription_topics']
        }
    })


# ─── LOGOUT ───────────────────────────────────────────────────────────────────
@auth_bp.route('/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully.'})


# ─── ME (SESSION CHECK) ───────────────────────────────────────────────────────
@auth_bp.route('/auth/me', methods=['GET'])
def me():
    if 'user_id' not in session:
        return jsonify({'logged_in': False})
    return jsonify({
        'logged_in': True,
        'user': {
            'id': session['user_id'],
            'username': session['username'],
            'email': session['email'],
            'avatar_url': session.get('avatar_url'),
            'subscription_tier': session.get('subscription_tier', 'free'),
            'subscription_topics': session.get('subscription_topics')
        }
    })


# ─── SUBSCRIBE ───────────────────────────────────────────────────────────────
@auth_bp.route('/auth/subscribe', methods=['POST'])
def subscribe():
    """Update user subscription tier and topics."""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Please log in to subscribe.'}), 401
    
    data = request.get_json(silent=True) or {}
    tier = data.get('plan', 'free').lower()
    topics = data.get('topics', [])
    platform = data.get('platform', 'email')

    # ── Enforce topic limits per plan ────────────────────────────────────────
    TOPIC_LIMITS = {'free': 0, 'pro': 3, 'max': 999}
    max_topics = TOPIC_LIMITS.get(tier, 0)
    if len(topics) > max_topics:
        topics = topics[:max_topics]
    
    import json
    topics_json = json.dumps(topics)
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE users SET subscription_tier = ?, subscription_topics = ?, subscription_platform = ? WHERE id = ?',
            (tier, topics_json, platform, session['user_id'])
        )
        conn.commit()
        
    # Update current session
    session['subscription_tier'] = tier
    session['subscription_topics'] = topics_json
    
    return jsonify({
        'success': True,
        'message': f'Successfully updated to {tier.upper()} plan!',
        'tier': tier,
        'topics': topics,
        'topics_allowed': max_topics
    })


# ─── FORGOT PASSWORD ──────────────────────────────────────────────────────────
@auth_bp.route('/auth/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()

    if not email:
        return jsonify({'success': False, 'error': 'Please enter your email address.'}), 400

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username FROM users WHERE email = ?', (email,))
        user_record = cursor.fetchone()

        if not user_record:
            return jsonify({'success': False, 'error': 'No account found with that email.'}), 404

        # Generate a 6-digit reset token
        token = ''.join(random.choices(string.digits, k=6))
        expiry = (datetime.now() + timedelta(hours=1)).isoformat()

        cursor.execute(
            'UPDATE users SET reset_token = ?, reset_token_expiry = ? WHERE id = ?',
            (token, expiry, user_record['id'])
        )
        conn.commit()

    # ── Send branded reset email via OctoIntel email service ─────────────────
    sent = send_reset_email(
        recipient_email=email,
        token=token,
        username=user_record['username']
    )
    
    if sent:
        return jsonify({
            'success': True,
            'message': f'A reset code has been sent to {email}. Please check your inbox.'
        })
    else:
        return jsonify({
            'success': False, 
            'error': 'We were unable to send the recovery email. Please try again later.'
        }), 500


# ─── RESET PASSWORD ────────────────────────────────────────────────────────────
@auth_bp.route('/auth/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json(silent=True) or {}
    token = (data.get('token') or '').strip()
    new_password = data.get('new_password') or ''

    if not token or not new_password:
        return jsonify({'success': False, 'error': 'Please provide the token and a new password.'}), 400

    if len(new_password) < 6:
        return jsonify({'success': False, 'error': 'Password must be at least 6 characters.'}), 400

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT id, reset_token_expiry FROM users WHERE reset_token = ?',
            (token,)
        )
        user = cursor.fetchone()

        if not user:
            return jsonify({'success': False, 'error': 'Invalid or expired token.'}), 400

        # Check expiry
        expiry_str = user['reset_token_expiry']
        if expiry_str and datetime.fromisoformat(expiry_str) < datetime.now():
            return jsonify({'success': False, 'error': 'Token has expired.'}), 400

        # Update password
        hashed, salt = hash_password(new_password)
        cursor.execute(
            'UPDATE users SET password_hash = ?, salt = ?, reset_token = NULL, reset_token_expiry = NULL WHERE id = ?',
            (hashed, salt, user['id'])
        )
        conn.commit()

    return jsonify({
        'success': True,
        'message': 'Password has been successfully reset. You can now log in.'
    })
