#!/bin/bash
set -e

PYTHON="python3"

CONFIG_MOUNT="/config"
GAUTH_DIR="/otpspot/data"
OTSPOT_DIR="/otpspot"

if [ "$1" = "otpspot" ]; then

    # Load OTPSpot configuration
    if [ -f "$CONFIG_MOUNT/config.py" ]; then
        echo "[otpspot] Loading configuration file..."
        cp -f "$CONFIG_MOUNT/config.py" "$OTSPOT_DIR/config.py"
    else
        mkdir -p "$CONFIG_MOUNT"
        cp -f "$OTSPOT_DIR/config.py" "$CONFIG_MOUNT/config.py"
    fi

    # Voucher-only authentication
    if [ "${AUTH_MODE:-totp}" = "voucher" ]; then

        echo "[otpspot] Voucher authentication enabled."
        echo "[otpspot] Skipping Google Authenticator and PAM setup."

        # Initialize voucher database
        echo "[otpspot] Initializing voucher database..."
        cd "$OTSPOT_DIR"
        $PYTHON generate_vouchers.py --init-db

    else

        # TOTP authentication
        mkdir -p "$GAUTH_DIR"

        if [ -f "$GAUTH_DIR/.google_authenticator" ]; then
            echo "[otpspot] Loading Google Authenticator configuration..."
            cp -f "$GAUTH_DIR/.google_authenticator" /root/
            chown root:root /root/.google_authenticator
            chmod 400 /root/.google_authenticator
        else
            echo "[otpspot] Google Authenticator configuration not found."
            echo "[otpspot] Running configuration wizard..."
            google-authenticator -t -l OTPSpot
            cp /root/.google_authenticator "$GAUTH_DIR/.google_authenticator"
            echo "[otpspot] Configuration saved. Restart the container."
            exit 1
        fi

        echo "[otpspot] Setting root password..."
        echo -e "password\npassword" | passwd root

        # Configure PAM username
        sed -i 's/"username": "hotspot"/"username": "root"/' "$OTSPOT_DIR/config.py"
    fi

    # Log to stdout
    sed -i "s/filename=base_dir+'\/otpspot.log',//" "$OTSPOT_DIR/otpspot.py"

    echo "[otpspot] Starting OTPSpot..."

    exec gunicorn \
        --worker-class gthread \
        --workers 2 \
        --threads 1 \
        --bind 0.0.0.0:8000 \
        --chdir "$OTSPOT_DIR" \
        wsgi:app
fi

exec "$@"


