import os
from datetime import timedelta


class Config:
    """Base configuration"""

    # Secret key for signing tokens
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'

    # Database configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///newsletter.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Mailgun configuration
    MAILGUN_API_KEY = os.environ.get('MAILGUN_API_KEY')
    MAILGUN_DOMAIN = os.environ.get('MAILGUN_DOMAIN')
    MAILGUN_MAILING_LIST = os.environ.get('MAILGUN_MAILING_LIST')
    MAILGUN_BASE_URL = os.environ.get('MAILGUN_BASE_URL', 'https://api.mailgun.net/v3')
    MAILGUN_FROM_EMAIL = os.environ.get('MAILGUN_FROM_EMAIL', 'newsletter@yourdomain.com')
    MAILGUN_FROM_NAME = os.environ.get('MAILGUN_FROM_NAME', 'XaviLab Newsletter')

    # Application configuration
    BASE_URL = os.environ.get('BASE_URL', 'http://localhost:5000')

    # Token expiry (48 hours)
    CONFIRMATION_TOKEN_EXPIRY = timedelta(hours=48)

    # Rate limiting
    RATE_LIMIT_PER_IP = 5  # signups per hour
    RATE_LIMIT_PER_EMAIL = 3  # signups per day

    # CORS
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '*').split(',')


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    TESTING = False


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    TESTING = False


class TestingConfig(Config):
    """Testing configuration"""
    DEBUG = True
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///test_newsletter.db'


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
