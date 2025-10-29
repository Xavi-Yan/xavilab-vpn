import requests
from flask import current_app, render_template_string


class MailgunService:
    """Service for interacting with Mailgun API"""

    @staticmethod
    def _get_base_url():
        """Get Mailgun API base URL"""
        return current_app.config['MAILGUN_BASE_URL']

    @staticmethod
    def _get_auth():
        """Get Mailgun API authentication"""
        return ('api', current_app.config['MAILGUN_API_KEY'])

    @staticmethod
    def _get_domain():
        """Get Mailgun domain"""
        return current_app.config['MAILGUN_DOMAIN']

    @staticmethod
    def send_email(to_email, subject, html_content, text_content=None):
        """
        Send an email via Mailgun
        Returns: (success, response_data, error_message)
        """
        domain = MailgunService._get_domain()
        url = f"{MailgunService._get_base_url()}/{domain}/messages"

        from_email = current_app.config['MAILGUN_FROM_EMAIL']
        from_name = current_app.config['MAILGUN_FROM_NAME']
        from_full = f"{from_name} <{from_email}>"

        data = {
            'from': from_full,
            'to': to_email,
            'subject': subject,
            'html': html_content,
        }

        if text_content:
            data['text'] = text_content

        try:
            response = requests.post(
                url,
                auth=MailgunService._get_auth(),
                data=data,
                timeout=10
            )
            response.raise_for_status()
            return True, response.json(), None
        except requests.exceptions.RequestException as e:
            return False, None, str(e)

    @staticmethod
    def add_mailing_list_member(email, name=None, subscribed=False, vars=None):
        """
        Add a member to the mailing list
        Returns: (success, response_data, error_message)
        """
        mailing_list = current_app.config['MAILGUN_MAILING_LIST']
        url = f"{MailgunService._get_base_url()}/lists/{mailing_list}/members"

        data = {
            'address': email,
            'subscribed': 'yes' if subscribed else 'no',
        }

        if name:
            data['name'] = name

        if vars:
            data['vars'] = vars

        try:
            response = requests.post(
                url,
                auth=MailgunService._get_auth(),
                data=data,
                timeout=10
            )
            response.raise_for_status()
            return True, response.json(), None
        except requests.exceptions.RequestException as e:
            return False, None, str(e)

    @staticmethod
    def update_mailing_list_member(email, subscribed=None, name=None, vars=None):
        """
        Update a mailing list member
        Returns: (success, response_data, error_message)
        """
        mailing_list = current_app.config['MAILGUN_MAILING_LIST']
        url = f"{MailgunService._get_base_url()}/lists/{mailing_list}/members/{email}"

        data = {}

        if subscribed is not None:
            data['subscribed'] = 'yes' if subscribed else 'no'

        if name is not None:
            data['name'] = name

        if vars is not None:
            data['vars'] = vars

        try:
            response = requests.put(
                url,
                auth=MailgunService._get_auth(),
                data=data,
                timeout=10
            )
            response.raise_for_status()
            return True, response.json(), None
        except requests.exceptions.RequestException as e:
            return False, None, str(e)

    @staticmethod
    def get_mailing_list_member(email):
        """
        Get a mailing list member
        Returns: (success, response_data, error_message)
        """
        mailing_list = current_app.config['MAILGUN_MAILING_LIST']
        url = f"{MailgunService._get_base_url()}/lists/{mailing_list}/members/{email}"

        try:
            response = requests.get(
                url,
                auth=MailgunService._get_auth(),
                timeout=10
            )
            response.raise_for_status()
            return True, response.json(), None
        except requests.exceptions.RequestException as e:
            return False, None, str(e)

    @staticmethod
    def send_confirmation_email(to_email, first_name, confirmation_url):
        """Send double opt-in confirmation email"""
        subject = "Confirm your XaviLab newsletter subscription"

        html_content = render_template_string("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background-color: #4A90E2; color: white; padding: 20px; text-align: center; }
        .content { padding: 30px 20px; background-color: #f9f9f9; }
        .button { display: inline-block; padding: 12px 30px; background-color: #4A90E2; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }
        .footer { padding: 20px; text-align: center; font-size: 12px; color: #666; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Welcome to XaviLab Newsletter!</h1>
        </div>
        <div class="content">
            <p>Hi{{ ' ' + first_name if first_name else '' }},</p>
            <p>Thanks for signing up for the XaviLab newsletter! We're excited to have you on board.</p>
            <p>To complete your subscription, please confirm your email address by clicking the button below:</p>
            <p style="text-align: center;">
                <a href="{{ confirmation_url }}" class="button">Confirm Subscription</a>
            </p>
            <p>Or copy and paste this link into your browser:</p>
            <p style="word-break: break-all; font-size: 12px;">{{ confirmation_url }}</p>
            <p>This link will expire in 48 hours.</p>
            <p>If you didn't sign up for this newsletter, you can safely ignore this email.</p>
        </div>
        <div class="footer">
            <p>&copy; 2025 XaviLab. All rights reserved.</p>
            <p>Secure VPN services for your privacy and protection.</p>
        </div>
    </div>
</body>
</html>
        """, first_name=first_name, confirmation_url=confirmation_url)

        text_content = f"""
Hi{' ' + first_name if first_name else ''},

Thanks for signing up for the XaviLab newsletter! We're excited to have you on board.

To complete your subscription, please confirm your email address by clicking this link:
{confirmation_url}

This link will expire in 48 hours.

If you didn't sign up for this newsletter, you can safely ignore this email.

---
XaviLab - Secure VPN services for your privacy and protection
        """.strip()

        return MailgunService.send_email(to_email, subject, html_content, text_content)

    @staticmethod
    def send_welcome_email(to_email, first_name, unsubscribe_url):
        """Send welcome email after confirmation"""
        subject = "Welcome to XaviLab Newsletter!"

        html_content = render_template_string("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background-color: #4A90E2; color: white; padding: 20px; text-align: center; }
        .content { padding: 30px 20px; background-color: #f9f9f9; }
        .button { display: inline-block; padding: 12px 30px; background-color: #4A90E2; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }
        .feature { margin: 15px 0; padding: 15px; background-color: white; border-radius: 5px; }
        .footer { padding: 20px; text-align: center; font-size: 12px; color: #666; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>You're In!</h1>
        </div>
        <div class="content">
            <p>Hi{{ ' ' + first_name if first_name else '' }},</p>
            <p>Your subscription to the XaviLab newsletter is now confirmed. Thank you for joining our community!</p>

            <h2>What to Expect</h2>
            <div class="feature">
                <strong>Latest VPN Features</strong><br>
                Stay updated on new features and improvements to XaviLab VPN.
            </div>
            <div class="feature">
                <strong>Security Tips</strong><br>
                Learn best practices for online privacy and security.
            </div>
            <div class="feature">
                <strong>Exclusive Offers</strong><br>
                Get early access to special promotions and discounts.
            </div>

            <p style="text-align: center;">
                <a href="https://xavilab.com" class="button">Visit XaviLab</a>
            </p>

            <p>We respect your privacy and will never share your information with third parties.</p>
        </div>
        <div class="footer">
            <p>&copy; 2025 XaviLab. All rights reserved.</p>
            <p><a href="{{ unsubscribe_url }}" style="color: #666;">Unsubscribe</a></p>
        </div>
    </div>
</body>
</html>
        """, first_name=first_name, unsubscribe_url=unsubscribe_url)

        text_content = f"""
Hi{' ' + first_name if first_name else ''},

Your subscription to the XaviLab newsletter is now confirmed. Thank you for joining our community!

What to Expect:
- Latest VPN Features: Stay updated on new features and improvements to XaviLab VPN.
- Security Tips: Learn best practices for online privacy and security.
- Exclusive Offers: Get early access to special promotions and discounts.

Visit XaviLab: https://xavilab.com

We respect your privacy and will never share your information with third parties.

---
Unsubscribe: {unsubscribe_url}
        """.strip()

        return MailgunService.send_email(to_email, subject, html_content, text_content)
