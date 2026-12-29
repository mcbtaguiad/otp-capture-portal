#!/usr/bin/python
import os
from werkzeug.security import generate_password_hash

BUSINESS_NAME = os.environ.get("BUSINESS_NAME", "Guest Wi-Fi")
WIFI_SSID = os.environ.get("WIFI_SSID", "Guest Free Wifi")


# Admin credentials
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME")
ADMIN_PASSWORD_HASH = generate_password_hash(
    os.environ.get("ADMIN_PASSWORD", "")
)

# Flask secret key
secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-to-a-long-random-secret"
)


# Authentication backend
# Available: "totp" or "voucher"
AUTH_MODE = os.environ.get("AUTH_MODE", "totp").lower()


# Web portal configuration
web = {
    "port": 8000,
}


# OTP verification configuration
otp = {
    "username": "hotspot",
    "password": "password",
    "pam_service": "otpspot",
    "enabled": True,
}


# Static voucher configuration
voucher = {
    # SQLite database
    "database": os.environ.get(
        "VOUCHER_DB",
        "/otpspot/db/vouchers.db"
    ),

    "single_use": True,
    "bind_mac": False,
    "expiration_days": 30,
}


# HTML template locale
language = {
    'title': os.environ.get("BUSINESS_NAME", "Swamp Coffee") + ' Guest Login',
    'welcome_message': 'Please call staff for Voucher',
    'otp_placeholder': 'Voucher',
    'register_button': 'Connect',
    'registering_message': 'Connecting...',
    'registered_successfully': 'Connected',
    'error_banner': 'ERROR',
    'error_invalid_parameter': 'Missing required parameter',
    'error_invalid_otp': 'Invalid voucher provided',
    'error_term': 'Please accept the Terms of Use before connecting.'
}


# Admin login locale
languagelogin = {
    "welcome_message": "Don’t share credentials with non-employees.",
    "errorBanner": "Error",
    "errorEmptyFields": "Please enter both username and password.",
    "loggingIn": "Logging in...",
    "loginSuccess": "Login successful!",
    "loginFailed": "Invalid username or password.",
    "connectButton": "Login"
}

