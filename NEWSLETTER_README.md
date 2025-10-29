# XaviLab VPN Newsletter Feature

This document explains how to set up and use the newsletter signup feature with Flask and Mailgun integration.

## Table of Contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Mailgun Setup](#mailgun-setup)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [API Endpoints](#api-endpoints)
- [Database Schema](#database-schema)
- [Testing](#testing)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)

## Overview

The newsletter feature provides:

- **Double opt-in subscription** flow for GDPR/CCPA compliance
- **Email confirmation** with secure token-based verification
- **Mailgun integration** for reliable email delivery
- **Rate limiting** to prevent abuse
- **Webhook handling** for bounces, complaints, and unsubscribes
- **Subscriber management** with full lifecycle tracking

## Prerequisites

- Python 3.8 or higher
- pip (Python package manager)
- A Mailgun account (free tier available)
- A verified domain or subdomain in Mailgun

## Installation

### 1. Clone the repository (if not already done)

```bash
cd xavilab-vpn
```

### 2. Create a virtual environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
# On Linux/Mac:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your actual configuration
nano .env  # or use your preferred editor
```

## Mailgun Setup

### 1. Create a Mailgun Account

1. Go to [Mailgun](https://www.mailgun.com/) and sign up
2. Verify your email address
3. Choose a region (US or EU)

### 2. Add Your Domain

1. Go to **Sending** → **Domains**
2. Click **Add New Domain**
3. Enter your domain or subdomain (e.g., `mg.xavilab.com`)
4. Follow the DNS setup instructions:
   - Add **SPF** record
   - Add **DKIM** record
   - Add **CNAME** tracking records (optional but recommended)
   - Add **DMARC** record (recommended for better deliverability)

### 3. Verify Domain

Wait for DNS propagation (can take up to 48 hours, usually much faster). Mailgun will verify automatically.

### 4. Get API Credentials

1. Go to **Settings** → **API Keys**
2. Copy your **Private API Key**
3. Note your **Domain name** (e.g., `mg.xavilab.com`)

### 5. Create Mailing List

1. Go to **Sending** → **Mailing Lists**
2. Click **Create Mailing List**
3. Enter:
   - **Address**: `newsletter@mg.xavilab.com` (or your chosen address)
   - **Name**: "XaviLab Newsletter"
   - **Description**: "Main newsletter list"
   - **Access level**: "Members only"

### 6. Set Up Webhooks (Important!)

1. Go to **Sending** → **Webhooks**
2. Select your domain
3. Add webhooks for:
   - **Bounces**: `https://yourdomain.com/newsletter/webhooks/mailgun`
   - **Complaints**: `https://yourdomain.com/newsletter/webhooks/mailgun`
   - **Unsubscribes**: `https://yourdomain.com/newsletter/webhooks/mailgun`

Note: Replace `yourdomain.com` with your actual domain. For local testing, you can use a service like [ngrok](https://ngrok.com/).

## Configuration

Edit your `.env` file with the following settings:

```env
# Flask Configuration
FLASK_ENV=development
SECRET_KEY=generate-a-strong-random-key-here
DEBUG=True
PORT=5000

# Database Configuration
DATABASE_URL=sqlite:///newsletter.db

# Application Configuration
BASE_URL=http://localhost:5000  # Change to your production URL

# Mailgun Configuration
MAILGUN_API_KEY=your-private-api-key-from-mailgun
MAILGUN_DOMAIN=mg.yourdomain.com
MAILGUN_MAILING_LIST=newsletter@mg.yourdomain.com
MAILGUN_FROM_EMAIL=newsletter@yourdomain.com
MAILGUN_FROM_NAME=XaviLab Newsletter
MAILGUN_BASE_URL=https://api.mailgun.net/v3  # Use https://api.eu.mailgun.net/v3 for EU

# CORS Configuration
CORS_ORIGINS=http://localhost:5000
```

### Generating a Secret Key

Use Python to generate a secure secret key:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Running the Application

### Development Mode

```bash
# Make sure virtual environment is activated
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Run the Flask application
python run.py
```

The application will be available at `http://localhost:5000`

### Production Mode

For production, use a production-grade server like Gunicorn:

```bash
# Set environment to production
export FLASK_ENV=production
export DEBUG=False

# Run with Gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 run:app
```

## API Endpoints

### 1. Subscribe to Newsletter

**Endpoint**: `POST /newsletter/subscribe`

**Request Body**:
```json
{
  "email": "user@example.com",
  "first_name": "John"  // optional
}
```

**Success Response** (200):
```json
{
  "message": "Please check your email to confirm your subscription.",
  "status": "confirmation_sent",
  "email": "user@example.com"
}
```

**Error Response** (400/429/500):
```json
{
  "error": "Error message here"
}
```

### 2. Confirm Subscription

**Endpoint**: `GET /newsletter/confirm?token=<confirmation_token>`

Returns an HTML page with success or error message.

### 3. Unsubscribe

**Endpoint**: `GET /newsletter/unsubscribe?token=<unsubscribe_token>`

Returns an HTML page confirming unsubscription.

### 4. Mailgun Webhooks

**Endpoint**: `POST /newsletter/webhooks/mailgun`

Handles webhook events from Mailgun (bounces, complaints, unsubscribes).

## Database Schema

### Subscribers Table

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| email | String(255) | Email address (unique) |
| first_name | String(100) | Subscriber's first name |
| status | String(20) | pending/confirmed/unsubscribed/bounced/complained |
| created_at | DateTime | When subscription was initiated |
| confirmed_at | DateTime | When email was confirmed |
| unsubscribed_at | DateTime | When user unsubscribed |
| source | String(50) | Signup source (e.g., 'website') |
| ip_address | String(45) | IP address at signup |
| user_agent | String(500) | User agent at signup |
| signup_attempts | Integer | Number of signup attempts |
| last_signup_attempt | DateTime | Last signup attempt timestamp |

### Rate Limit Logs Table

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| ip_address | String(45) | IP address |
| action | String(50) | Action performed |
| timestamp | DateTime | When action occurred |

## Testing

### Manual Testing

1. **Test Signup Flow**:
   - Open `http://localhost:5000` in your browser
   - Scroll to the footer
   - Enter your email in the newsletter form
   - Click "Subscribe"
   - Check your email for the confirmation link

2. **Test Confirmation**:
   - Click the confirmation link in the email
   - Verify you see the success page

3. **Test Unsubscribe**:
   - Use the unsubscribe link from the welcome email

### Testing with curl

```bash
# Test subscribe endpoint
curl -X POST http://localhost:5000/newsletter/subscribe \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","first_name":"Test"}'
```

### Testing Webhooks Locally

Use [ngrok](https://ngrok.com/) to expose your local server:

```bash
# In a separate terminal
ngrok http 5000

# Use the ngrok URL in Mailgun webhook settings
# Example: https://abc123.ngrok.io/newsletter/webhooks/mailgun
```

## Deployment

### Environment Setup

1. Set `FLASK_ENV=production`
2. Set `DEBUG=False`
3. Generate a strong `SECRET_KEY`
4. Update `BASE_URL` to your production URL
5. Configure production database (PostgreSQL recommended)

### Production Database

For PostgreSQL:

```env
DATABASE_URL=postgresql://username:password@localhost/newsletter_db
```

Install PostgreSQL adapter:

```bash
pip install psycopg2-binary
```

### Deployment Platforms

#### Heroku

```bash
# Install Heroku CLI
# Login
heroku login

# Create app
heroku create xavilab-vpn

# Add PostgreSQL
heroku addons:create heroku-postgresql:mini

# Set environment variables
heroku config:set SECRET_KEY=your-secret-key
heroku config:set MAILGUN_API_KEY=your-mailgun-key
# ... set other variables

# Deploy
git push heroku main
```

#### DigitalOcean App Platform

1. Connect your GitHub repository
2. Set environment variables in the dashboard
3. Deploy

#### AWS/GCP/Azure

Use Gunicorn with a reverse proxy (nginx) and systemd service.

### Post-Deployment Checklist

- [ ] Verify all environment variables are set
- [ ] Test the newsletter signup flow
- [ ] Configure Mailgun webhooks with production URL
- [ ] Set up monitoring and logging
- [ ] Configure SSL/TLS certificate
- [ ] Test email deliverability
- [ ] Set up database backups

## Troubleshooting

### Common Issues

#### 1. Emails Not Sending

**Symptoms**: Signup works but no email received

**Solutions**:
- Verify Mailgun API key is correct
- Check Mailgun domain is verified
- Check spam folder
- Review Mailgun logs in dashboard
- Verify `MAILGUN_FROM_EMAIL` uses your verified domain

#### 2. "Invalid webhook signature" Error

**Symptoms**: Webhooks fail with 403 error

**Solutions**:
- Verify `MAILGUN_API_KEY` matches your Mailgun account
- Check webhook URL is correct in Mailgun settings
- Ensure webhook requests are coming from Mailgun IPs

#### 3. Database Errors

**Symptoms**: "Table doesn't exist" or similar errors

**Solutions**:
```bash
# Delete the database and recreate it
rm newsletter.db
python run.py  # Tables are created automatically on startup
```

#### 4. Rate Limit Issues

**Symptoms**: Users can't sign up due to rate limiting

**Solutions**:
- Adjust rate limits in `config.py`:
  ```python
  RATE_LIMIT_PER_IP = 10  # Increase from 5
  RATE_LIMIT_PER_EMAIL = 5  # Increase from 3
  ```

#### 5. CORS Errors in Browser

**Symptoms**: Console shows CORS errors

**Solutions**:
- Add your domain to `CORS_ORIGINS` in `.env`
- Example: `CORS_ORIGINS=http://localhost:5000,https://xavilab.com`

### Debugging

Enable detailed logging:

```python
# Add to run.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Getting Help

- Check Mailgun documentation: https://documentation.mailgun.com/
- Review Flask documentation: https://flask.palletsprojects.com/
- Check application logs for detailed error messages

## Security Best Practices

1. **Never commit `.env` file** to version control
2. **Use strong SECRET_KEY** in production
3. **Enable HTTPS** in production (SSL/TLS)
4. **Implement rate limiting** (already included)
5. **Validate webhook signatures** (already implemented)
6. **Keep dependencies updated**: `pip list --outdated`
7. **Use environment variables** for all secrets
8. **Regular security audits**: `pip install safety && safety check`

## Compliance (GDPR/CCPA)

The implementation includes:

- ✅ Double opt-in (explicit consent)
- ✅ Clear consent language
- ✅ Easy unsubscribe mechanism
- ✅ Audit trail (IP address, timestamp, user agent)
- ✅ Data minimization (only collect necessary data)

Additional recommendations:

- Create a Privacy Policy page
- Provide data export functionality
- Implement data deletion upon request
- Keep records of consent

## Next Steps

1. **Customize Email Templates**: Edit templates in `app/mailgun.py`
2. **Add Analytics**: Track open rates, click rates
3. **Create Newsletter Campaigns**: Use Mailgun's campaign features
4. **Add Admin Dashboard**: Manage subscribers
5. **Export Subscribers**: Add CSV export functionality
6. **A/B Testing**: Test different email content

## Support

For issues or questions:

1. Check this README
2. Review application logs
3. Check Mailgun dashboard for email logs
4. Contact your development team

## License

Copyright 2024 XaviLab, LLC. All rights reserved.
