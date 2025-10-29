import re
import hashlib
import hmac
from datetime import datetime, timedelta
from urllib.parse import urlencode
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from flask import current_app, request
from app.models import RateLimitLog
from app import db


def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def normalize_email(email):
    """Normalize email to lowercase"""
    return email.lower().strip()


def generate_confirmation_token(email):
    """Generate a signed confirmation token"""
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt='email-confirmation')


def verify_confirmation_token(token, max_age=None):
    """
    Verify confirmation token and return email
    Returns: (email, error_message)
    """
    if max_age is None:
        max_age = current_app.config['CONFIRMATION_TOKEN_EXPIRY'].total_seconds()

    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = serializer.loads(token, salt='email-confirmation', max_age=max_age)
        return email, None
    except SignatureExpired:
        return None, 'Confirmation link has expired'
    except BadSignature:
        return None, 'Invalid confirmation link'


def generate_unsubscribe_token(email):
    """Generate a signed unsubscribe token"""
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt='unsubscribe')


def verify_unsubscribe_token(token):
    """
    Verify unsubscribe token and return email
    Returns: (email, error_message)
    """
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        # No max_age for unsubscribe links - they should work forever
        email = serializer.loads(token, salt='unsubscribe')
        return email, None
    except (SignatureExpired, BadSignature):
        return None, 'Invalid unsubscribe link'


def verify_mailgun_webhook(token, timestamp, signature):
    """
    Verify Mailgun webhook signature
    Returns: True if valid, False otherwise
    """
    api_key = current_app.config['MAILGUN_API_KEY']
    if not api_key:
        return False

    # Concatenate timestamp and token
    value = f'{timestamp}{token}'

    # Create HMAC signature
    h = hmac.new(
        key=api_key.encode('utf-8'),
        msg=value.encode('utf-8'),
        digestmod=hashlib.sha256
    )

    # Compare signatures
    return hmac.compare_digest(signature, h.hexdigest())


def check_rate_limit_ip(ip_address, limit_per_hour):
    """
    Check if IP has exceeded rate limit
    Returns: (is_allowed, attempts_count)
    """
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)

    # Count recent attempts from this IP
    count = RateLimitLog.query.filter(
        RateLimitLog.ip_address == ip_address,
        RateLimitLog.action == 'subscribe',
        RateLimitLog.timestamp > one_hour_ago
    ).count()

    return count < limit_per_hour, count


def check_rate_limit_email(email, limit_per_day):
    """
    Check if email has exceeded rate limit
    Returns: (is_allowed, attempts_count)
    """
    from app.models import Subscriber

    one_day_ago = datetime.utcnow() - timedelta(days=1)

    # Check subscriber's recent attempts
    subscriber = Subscriber.query.filter_by(email=email).first()
    if subscriber and subscriber.last_signup_attempt > one_day_ago:
        attempts = subscriber.signup_attempts
        return attempts < limit_per_day, attempts

    return True, 0


def log_rate_limit_attempt(ip_address, action='subscribe'):
    """Log a rate limit attempt"""
    log_entry = RateLimitLog(ip_address=ip_address, action=action)
    db.session.add(log_entry)
    db.session.commit()


def get_client_ip():
    """Get client IP address from request"""
    # Check for proxy headers
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr


def get_user_agent():
    """Get user agent from request"""
    return request.headers.get('User-Agent', '')[:500]  # Limit length


def build_url(path, **params):
    """Build a full URL with query parameters"""
    base_url = current_app.config['BASE_URL']
    url = f"{base_url}{path}"
    if params:
        url += '?' + urlencode(params)
    return url
