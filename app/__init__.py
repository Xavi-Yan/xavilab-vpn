from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from config import config

db = SQLAlchemy()


def create_app(config_name='default'):
    """Application factory pattern"""
    app = Flask(__name__, static_folder='..', static_url_path='')
    app.config.from_object(config[config_name])

    # Initialize extensions
    db.init_app(app)
    CORS(app, origins=app.config['CORS_ORIGINS'])

    # Register blueprints
    from app.routes import newsletter_bp
    app.register_blueprint(newsletter_bp, url_prefix='/newsletter')

    # Serve static files
    @app.route('/')
    def index():
        return app.send_static_file('index.html')

    # Create database tables
    with app.app_context():
        db.create_all()

    return app
