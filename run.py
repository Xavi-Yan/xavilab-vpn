import os
from app import create_app

# Get environment from ENV variable, default to development
env = os.environ.get('FLASK_ENV', 'development')

# Create Flask app
app = create_app(env)

if __name__ == '__main__':
    # Get port from environment or use default
    port = int(os.environ.get('PORT', 5000))

    # Get debug mode from environment
    debug = os.environ.get('DEBUG', 'True').lower() == 'true'

    # Run the app
    app.run(
        host='0.0.0.0',
        port=port,
        debug=debug
    )
