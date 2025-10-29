from datetime import datetime
from flask import Blueprint, request, jsonify, render_template_string
from app import db
from app.models import Subscriber
from app.utils import (
    validate_email,
    normalize_email,
    generate_confirmation_token,
    verify_confirmation_token,
    generate_unsubscribe_token,
    verify_unsubscribe_token,
    verify_mailgun_webhook,
    check_rate_limit_ip,
    check_rate_limit_email,
    log_rate_limit_attempt,
    get_client_ip,
    get_user_agent,
    build_url
)
from app.mailgun import MailgunService

newsletter_bp = Blueprint('newsletter', __name__)


@newsletter_bp.route('/subscribe', methods=['POST'])
def subscribe():
    """
    Handle newsletter subscription requests
    Validates email, checks rate limits, creates subscriber record, and sends confirmation email
    """
    # Get JSON data
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Invalid request data'}), 400

    email = data.get('email', '').strip()
    first_name = data.get('first_name', '').strip()

    # Validate email
    if not email:
        return jsonify({'error': 'Email is required'}), 400

    if not validate_email(email):
        return jsonify({'error': 'Invalid email format'}), 400

    # Normalize email
    email = normalize_email(email)

    # Get client info
    ip_address = get_client_ip()
    user_agent = get_user_agent()

    # Check IP rate limit
    ip_allowed, ip_attempts = check_rate_limit_ip(
        ip_address,
        request.app.config['RATE_LIMIT_PER_IP']
    )
    if not ip_allowed:
        return jsonify({
            'error': 'Too many signup attempts. Please try again later.',
            'retry_after': 3600  # 1 hour in seconds
        }), 429

    # Check email rate limit
    email_allowed, email_attempts = check_rate_limit_email(
        email,
        request.app.config['RATE_LIMIT_PER_EMAIL']
    )
    if not email_allowed:
        return jsonify({
            'error': 'This email has been used too many times. Please try again later.',
            'retry_after': 86400  # 24 hours in seconds
        }), 429

    # Check if subscriber already exists
    subscriber = Subscriber.query.filter_by(email=email).first()

    if subscriber:
        # Update existing subscriber
        if subscriber.status == 'confirmed':
            return jsonify({
                'message': 'You are already subscribed to our newsletter!',
                'status': 'already_subscribed'
            }), 200

        # If pending, resend confirmation
        subscriber.signup_attempts += 1
        subscriber.last_signup_attempt = datetime.utcnow()
        if first_name:
            subscriber.first_name = first_name
        subscriber.ip_address = ip_address
        subscriber.user_agent = user_agent
    else:
        # Create new subscriber
        subscriber = Subscriber(
            email=email,
            first_name=first_name,
            status='pending',
            source='website',
            ip_address=ip_address,
            user_agent=user_agent
        )
        db.session.add(subscriber)

    # Save to database
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Database error. Please try again.'}), 500

    # Log rate limit attempt
    log_rate_limit_attempt(ip_address, 'subscribe')

    # Generate confirmation token
    token = generate_confirmation_token(email)
    confirmation_url = build_url('/newsletter/confirm', token=token)

    # Send confirmation email
    success, response, error = MailgunService.send_confirmation_email(
        email,
        first_name,
        confirmation_url
    )

    if not success:
        # Log error but don't expose to user
        print(f"Failed to send confirmation email to {email}: {error}")
        return jsonify({
            'error': 'Failed to send confirmation email. Please try again later.'
        }), 500

    # Add to Mailgun mailing list (unsubscribed initially)
    mg_success, mg_response, mg_error = MailgunService.add_mailing_list_member(
        email,
        name=first_name,
        subscribed=False,
        vars={'source': 'website', 'signup_date': datetime.utcnow().isoformat()}
    )

    if not mg_success:
        # Log error but continue - we can sync later
        print(f"Failed to add {email} to Mailgun list: {mg_error}")

    return jsonify({
        'message': 'Please check your email to confirm your subscription.',
        'status': 'confirmation_sent',
        'email': email
    }), 200


@newsletter_bp.route('/confirm', methods=['GET'])
def confirm():
    """
    Handle email confirmation
    Verifies token and activates subscription
    """
    token = request.args.get('token')
    if not token:
        return render_error_page('Missing confirmation token')

    # Verify token
    email, error = verify_confirmation_token(token)
    if error:
        return render_error_page(error)

    # Find subscriber
    subscriber = Subscriber.query.filter_by(email=email).first()
    if not subscriber:
        return render_error_page('Subscriber not found')

    # Check if already confirmed
    if subscriber.status == 'confirmed':
        return render_success_page(
            'Already Confirmed',
            f"You're already subscribed to our newsletter!",
            subscriber.first_name
        )

    # Update subscriber status
    subscriber.status = 'confirmed'
    subscriber.confirmed_at = datetime.utcnow()

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return render_error_page('Database error. Please try again.')

    # Update Mailgun mailing list
    mg_success, mg_response, mg_error = MailgunService.update_mailing_list_member(
        email,
        subscribed=True
    )

    if not mg_success:
        # Log error but continue
        print(f"Failed to update {email} in Mailgun list: {mg_error}")

    # Generate unsubscribe link
    unsubscribe_token = generate_unsubscribe_token(email)
    unsubscribe_url = build_url('/newsletter/unsubscribe', token=unsubscribe_token)

    # Send welcome email
    welcome_success, welcome_response, welcome_error = MailgunService.send_welcome_email(
        email,
        subscriber.first_name,
        unsubscribe_url
    )

    if not welcome_success:
        # Log error but continue
        print(f"Failed to send welcome email to {email}: {welcome_error}")

    return render_success_page(
        'Subscription Confirmed!',
        "Thank you for confirming your subscription. You'll start receiving our newsletter soon!",
        subscriber.first_name
    )


@newsletter_bp.route('/unsubscribe', methods=['GET'])
def unsubscribe():
    """
    Handle unsubscribe requests
    """
    token = request.args.get('token')
    if not token:
        return render_error_page('Missing unsubscribe token')

    # Verify token
    email, error = verify_unsubscribe_token(token)
    if error:
        return render_error_page(error)

    # Find subscriber
    subscriber = Subscriber.query.filter_by(email=email).first()
    if not subscriber:
        return render_error_page('Subscriber not found')

    # Check if already unsubscribed
    if subscriber.status == 'unsubscribed':
        return render_success_page(
            'Already Unsubscribed',
            "You have already unsubscribed from our newsletter.",
            subscriber.first_name
        )

    # Update subscriber status
    subscriber.status = 'unsubscribed'
    subscriber.unsubscribed_at = datetime.utcnow()

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return render_error_page('Database error. Please try again.')

    # Update Mailgun mailing list
    mg_success, mg_response, mg_error = MailgunService.update_mailing_list_member(
        email,
        subscribed=False
    )

    if not mg_success:
        # Log error but continue
        print(f"Failed to unsubscribe {email} in Mailgun list: {mg_error}")

    return render_success_page(
        'Unsubscribed',
        "You have been successfully unsubscribed from our newsletter. We're sorry to see you go!",
        subscriber.first_name
    )


@newsletter_bp.route('/webhooks/mailgun', methods=['POST'])
def mailgun_webhook():
    """
    Handle Mailgun webhooks for bounces, complaints, and unsubscribes
    """
    # Verify webhook signature
    signature_data = request.form.get('signature', {})
    if isinstance(signature_data, str):
        # Parse signature from form data
        token = request.form.get('token')
        timestamp = request.form.get('timestamp')
        signature = request.form.get('signature')
    else:
        # Get from JSON
        data = request.get_json()
        if not data or 'signature' not in data:
            return jsonify({'error': 'Invalid webhook data'}), 400
        token = data['signature'].get('token')
        timestamp = data['signature'].get('timestamp')
        signature = data['signature'].get('signature')

    if not verify_mailgun_webhook(token, timestamp, signature):
        return jsonify({'error': 'Invalid webhook signature'}), 403

    # Get event data
    event_data = request.get_json() if request.is_json else request.form.to_dict()
    event_type = event_data.get('event')
    recipient = event_data.get('recipient')

    if not event_type or not recipient:
        return jsonify({'error': 'Missing event data'}), 400

    # Normalize email
    recipient = normalize_email(recipient)

    # Find subscriber
    subscriber = Subscriber.query.filter_by(email=recipient).first()
    if not subscriber:
        # Log but don't error
        print(f"Webhook received for unknown subscriber: {recipient}")
        return jsonify({'status': 'ok'}), 200

    # Handle different event types
    if event_type == 'bounced' or event_type == 'failed':
        subscriber.status = 'bounced'
        print(f"Email bounced: {recipient}")

    elif event_type == 'complained':
        subscriber.status = 'complained'
        subscriber.unsubscribed_at = datetime.utcnow()
        print(f"Complaint received: {recipient}")

    elif event_type == 'unsubscribed':
        subscriber.status = 'unsubscribed'
        subscriber.unsubscribed_at = datetime.utcnow()
        print(f"Unsubscribed via Mailgun: {recipient}")

    # Save changes
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Failed to process webhook for {recipient}: {e}")
        return jsonify({'error': 'Database error'}), 500

    return jsonify({'status': 'ok'}), 200


def render_success_page(title, message, first_name=None):
    """Render a success page"""
    html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} - XaviLab</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            max-width: 500px;
            width: 100%;
            padding: 40px;
            text-align: center;
        }
        .icon {
            width: 80px;
            height: 80px;
            margin: 0 auto 20px;
            background: #4CAF50;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .icon::before {
            content: '✓';
            color: white;
            font-size: 48px;
            font-weight: bold;
        }
        h1 {
            color: #333;
            margin-bottom: 15px;
            font-size: 28px;
        }
        p {
            color: #666;
            line-height: 1.6;
            margin-bottom: 30px;
            font-size: 16px;
        }
        .button {
            display: inline-block;
            padding: 12px 30px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            text-decoration: none;
            border-radius: 5px;
            font-weight: 600;
            transition: transform 0.2s;
        }
        .button:hover {
            transform: translateY(-2px);
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="icon"></div>
        <h1>{{ title }}</h1>
        <p>{{ message }}</p>
        <a href="/" class="button">Return to Homepage</a>
    </div>
</body>
</html>
    """
    return render_template_string(html, title=title, message=message, first_name=first_name)


def render_error_page(error_message):
    """Render an error page"""
    html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Error - XaviLab</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            max-width: 500px;
            width: 100%;
            padding: 40px;
            text-align: center;
        }
        .icon {
            width: 80px;
            height: 80px;
            margin: 0 auto 20px;
            background: #f44336;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .icon::before {
            content: '✕';
            color: white;
            font-size: 48px;
            font-weight: bold;
        }
        h1 {
            color: #333;
            margin-bottom: 15px;
            font-size: 28px;
        }
        p {
            color: #666;
            line-height: 1.6;
            margin-bottom: 30px;
            font-size: 16px;
        }
        .button {
            display: inline-block;
            padding: 12px 30px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            text-decoration: none;
            border-radius: 5px;
            font-weight: 600;
            transition: transform 0.2s;
        }
        .button:hover {
            transform: translateY(-2px);
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="icon"></div>
        <h1>Oops!</h1>
        <p>{{ error_message }}</p>
        <a href="/" class="button">Return to Homepage</a>
    </div>
</body>
</html>
    """
    return render_template_string(html, error_message=error_message)
