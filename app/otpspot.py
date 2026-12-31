#!/usr/bin/python
from flask import Flask, request, send_from_directory, render_template, render_template_string, jsonify, url_for, session, flash, redirect, session
import os
import subprocess
import datetime
import os.path
import logging
import pyotp
import qrcode
from io import BytesIO
import base64
import time
from functools import wraps
import sqlite3
from werkzeug.security import check_password_hash
import secrets
import hashlib
import csv
from flask import send_file
# version
version = "2.0"

# variables
base_dir = os.path.abspath(os.path.dirname(__file__))
web_folder = base_dir+"/web"
use_reloader = False

# load configuration file
if os.path.isfile(base_dir+'/config_custom.py'):
    import config_custom
    config = config_custom
else:
    import config

# define the web application
app = Flask(__name__, template_folder=web_folder)
app.secret_key = config.secret_key

# logging.basicConfig(filename=base_dir+'/otpspot.log', level=logging.DEBUG)

# render index if no page name is provided


def get_admin_destination():
    mode = getattr(config, "AUTH_MODE", "totp").lower()

    if mode == "voucher":
        return url_for("voucher_page")

    return url_for("token_page")


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def root(path):
    return render_template("index.html", title=config.language["title"], welcome_message=config.language["welcome_message"], otp_placeholder=config.language["otp_placeholder"], register_button=config.language["register_button"], registering_message=config.language["registering_message"], registered_successfully=config.language["registered_successfully"], error_banner=config.language["error_banner"], error_invalid_parameter=config.language["error_invalid_parameter"], error_invalid_otp=config.language["error_invalid_otp"], error_term=config.language["error_term"])

# return favicon
@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(base_dir, 'images'), "favicon.ico")

# static folder (web)
@app.route('/web/<path:filename>')
def static_page(filename):
    return send_from_directory(web_folder, filename)

@app.route("/data/<path:filename>")
def config_static(filename):
    return send_from_directory("data", filename)



# register a new client
@app.route('/register')
def register():
    otp = mac = ip = tok = gatewayname = None
    if "otp" in request.args:
        otp = request.args.get("otp")
    if "mac" in request.args:
        mac = request.args.get("mac")
    if "ip" in request.args:
        ip = request.args.get("ip")
    if "tok" in request.args:
        tok = request.args.get("tok")
    if "gatewayname" in request.args:
        gatewayname = request.args.get("gatewayname")
    if otp is None or mac is None or ip is None or tok is None or gatewayname is None:
        return "1"
    # otp_valid = verify_otp(otp)
    otp_valid = verify_access_code(otp, mac)
    logging.info('['+datetime.datetime.now().isoformat()+'] '+str(gatewayname) +
                 ' '+str(ip)+' '+str(mac)+' '+str(tok)+': '+str(otp_valid))
    # if config.otp["enabled"] and not otp_valid:
    #     return "2"
    if not otp_valid:
        return "2"
    return "0"


###### login ######

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash("Please log in to access this page.")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/admin")
def index():
    if "username" in session:
        return redirect(get_admin_destination())

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        if request.is_json:
            data = request.get_json(silent=True) or {}

            username = data.get("username", "").strip()
            password = data.get("password", "")

            if not username or not password:
                return jsonify({
                    "status": "fail",
                    "message": config.languagelogin["errorEmptyFields"]
                }), 400

            if (
                username == config.ADMIN_USERNAME and
                check_password_hash(config.ADMIN_PASSWORD_HASH, password)
            ):
                session["username"] = username

                return jsonify({
                    "status": "success",
                    "message": config.languagelogin["loginSuccess"],
                    "redirect": get_admin_destination()
                })

            return jsonify({
                "status": "fail",
                "message": config.languagelogin["loginFailed"]
            }), 401

        # Non-AJAX fallback
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if (
            username == config.ADMIN_USERNAME and
            check_password_hash(config.ADMIN_PASSWORD_HASH, password)
        ):
            session["username"] = username
            return redirect(get_admin_destination())

        return render_template(
            "login.html",
            **config.languagelogin,
            error_message=config.languagelogin["loginFailed"]
        )

    return render_template("login.html", **config.languagelogin)

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You’ve been logged out.", "info")
    return redirect(url_for("login"))


##### token #####

def get_totp_secret():
    try:
        with open("data/.google_authenticator") as f:
            first_line = f.readline().strip()
            return first_line
    except Exception as e:
        app.logger.error(f"Failed to read TOTP secret: {e}")
        return None



@app.route("/token")
@login_required
def token_page():
    secret = request.args.get("secret") or get_totp_secret()
    return render_template("token.html", secret=secret)


@app.route("/totp")
@login_required
def totp_api():
    secret = request.args.get("secret") or get_totp_secret()

    if not secret:
        return jsonify({"error": "TOTP secret not available"}), 500

    totp = pyotp.TOTP(secret)
    code = totp.now()

    period = totp.interval
    now = int(time.time())
    next_update = (now // period + 1) * period

    img = qrcode.make(code)
    buf = BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    return jsonify({
        "code": code,
        "qr_b64": qr_b64,
        "period": period,
        "next_update": next_update
    })


@app.after_request
def add_header(response):
    """Disable caching for /totp responses."""
    response.headers["Cache-Control"] = "no-store"
    return response



@app.route("/voucher")
@login_required
def voucher_page():

    if getattr(config, "AUTH_MODE", "totp").lower() != "voucher":
        return redirect(url_for("token_page"))

    return render_template(
        "voucher.html",
        title=config.language["title"]
    )


@app.route("/voucher/generate", methods=["POST"])
@login_required
def generate_vouchers_admin():

    if getattr(config, "AUTH_MODE", "totp").lower() != "voucher":
        return "Voucher authentication is not enabled.", 400

    try:
        number = int(request.form.get("number", 0))
    except (ValueError, TypeError):
        return "Invalid voucher quantity.", 400

    if number < 1 or number > 1000:
        return "Generate between 1 and 1000 vouchers.", 400

    generated = []

    init_voucher_db()

    db = sqlite3.connect(get_voucher_db(), timeout=10)

    try:
        db.execute("BEGIN IMMEDIATE")
        now = datetime.datetime.now(datetime.timezone.utc)
        expires_at = now + datetime.timedelta(days=365)

        for _ in range(number):

            for attempt in range(100):
                code = secrets.token_hex(4).upper()

                code_hash = hashlib.sha256(
                    code.encode("utf-8")
                ).hexdigest()

                try:
                    db.execute("""
                        INSERT INTO vouchers (
                            code,
                            code_hash,
                            created_at,
                            expires_at
                        )
                        VALUES (?, ?, ?, ?)
                    """, (
                        code,
                        code_hash,
                        now.isoformat(),
                        expires_at.isoformat()
                    ))

                    # Successfully inserted.
                    generated.append({
                        "code": code,
                        "expires_at": expires_at.strftime("%B %d, %Y")
                    })

                    break

                except sqlite3.IntegrityError:
                    # Collision: generate another code.
                    continue

            else:
                raise RuntimeError(
                    "Unable to generate a unique voucher after 100 attempts."
                )
   
        db.commit()

    except Exception:
        db.rollback()
        app.logger.exception("Voucher generation failed")
        return "Voucher generation failed.", 500

    finally:
        db.close()


    return render_template(
        "voucher_print.html",
        business_name=config.BUSINESS_NAME,
        wifi_ssid=config.WIFI_SSID,
        vouchers=generated,
        generated_at=datetime.datetime.now().strftime("%B %d, %Y %I:%M %p")
    )



@app.route("/statistics")
@login_required
def statistics_page():

    if getattr(config, "AUTH_MODE", "totp").lower() != "voucher":
        return redirect(url_for("token_page"))

    # Ensure the database schema is up to date.
    init_voucher_db()

    db = sqlite3.connect(get_voucher_db())
    db.row_factory = sqlite3.Row

    try:
        stats = db.execute("""
            SELECT
                COUNT(*) AS total,

                SUM(
                    CASE
                        WHEN used_at IS NOT NULL THEN 1
                        ELSE 0
                    END
                ) AS used,

                SUM(
                    CASE
                        WHEN used_at IS NULL
                        AND datetime(
                            COALESCE(
                                expires_at,
                                datetime(created_at, '+365 days')
                            )
                        ) <= datetime('now')
                        THEN 1
                        ELSE 0
                    END
                ) AS expired,

                SUM(
                    CASE
                        WHEN used_at IS NULL
                        AND datetime(
                            COALESCE(
                                expires_at,
                                datetime(created_at, '+365 days')
                            )
                        ) > datetime('now')
                        THEN 1
                        ELSE 0
                    END
                ) AS available

            FROM vouchers
        """).fetchone()

        return render_template(
            "statistics.html",
            stats=dict(stats)
        )

    finally:
        db.close()

@app.route("/voucher/flush", methods=["POST"])
@login_required
def flush_vouchers():

    if getattr(config, "AUTH_MODE", "totp").lower() != "voucher":
        return redirect(url_for("token_page"))

    db = sqlite3.connect(get_voucher_db(), timeout=10)

    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM vouchers")
        db.commit()

        app.logger.warning("All vouchers have been deleted.")

        flash("All vouchers have been deleted successfully.", "success")

    except Exception:
        db.rollback()
        app.logger.exception("Failed to flush vouchers")
        flash("Failed to delete vouchers.", "danger")

    finally:
        db.close()

    return redirect(url_for("voucher_page"))


# policy

@app.route("/policy")
def policy():
    business_name = os.environ.get("BUSINESS_NAME", "Swamp Coffee")
    return render_template("policy.html", business_name=business_name)
    # return render_template("policy.html")

# run the web server
def run():
    app.run(debug=True, use_reloader=use_reloader,
            host='0.0.0.0', port=config.web["port"])

# run a command and return the output
def run_command(command):
    process = subprocess.Popen(
        command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = b''
    for line in process.stdout.readlines():
        output = output+line
    return output.rstrip()

# verify otp code
def verify_otp(code):
    command = "echo "+config.otp["password"]+code+" |sudo pamtester "+config.otp["pam_service"] + \
        " "+config.otp["username"] + \
        " authenticate 2>&1|grep -c 'successfully authenticated'"
    found = int(run_command(command))
    if found == 1:
        return True
    return False


# Static voucher database


def get_voucher_db():
    db_path = config.voucher["database"]
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    return db_path

def init_voucher_db():
    db = sqlite3.connect(get_voucher_db(), timeout=10)

    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS vouchers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT,
                code_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                used_at TEXT,
                used_by TEXT,
                bound_mac TEXT
            )
        """)

        columns = {
            row[1] for row in db.execute("PRAGMA table_info(vouchers)")
        }

        if "expires_at" not in columns:
            db.execute("ALTER TABLE vouchers ADD COLUMN expires_at TEXT")

        if "code" not in columns:
            db.execute("ALTER TABLE vouchers ADD COLUMN code TEXT")

        # Give existing vouchers 30 days from migration.
        migration_expiry = (
            datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=30)
        ).isoformat()

        db.execute("""
            UPDATE vouchers
            SET expires_at = ?
            WHERE expires_at IS NULL
        """, (migration_expiry,))

        db.commit()

    finally:
        db.close()

def verify_voucher(code, mac):

    if not code:
        return False

    # Normalize voucher input
    code = code.strip().upper().replace("-", "")

    code_hash = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    single_use = config.voucher["single_use"]
    bind_mac = config.voucher["bind_mac"]

    db = sqlite3.connect(
        get_voucher_db(),
        timeout=10
    )

    try:
        db.execute("BEGIN IMMEDIATE")

        voucher = db.execute("""
            SELECT id, used_at, bound_mac
            FROM vouchers
            WHERE code_hash = ?
        """, (code_hash,)).fetchone()

        if not voucher:
            db.rollback()
            return False

        voucher_id, used_at, bound_mac = voucher

        # Reject already redeemed vouchers
        if single_use and used_at is not None:
            db.rollback()
            return False

        # Enforce device binding
        if bind_mac:
            if bound_mac and bound_mac.lower() != mac.lower():
                db.rollback()
                return False

            if not bound_mac:
                db.execute("""
                    UPDATE vouchers
                    SET bound_mac = ?
                    WHERE id = ?
                """, (mac.lower(), voucher_id))

        # Mark voucher as redeemed
        if single_use:
            db.execute("""
                UPDATE vouchers
                SET used_at = ?, used_by = ?
                WHERE id = ?
            """, (
                datetime.datetime.now().isoformat(),
                mac,
                voucher_id
            ))

        db.commit()
        return True

    except Exception:
        db.rollback()
        app.logger.exception("Voucher verification error")
        return False

    finally:
        db.close()


@app.route("/voucher/reprint", methods=["POST"])
@login_required
def reprint_unused_vouchers():

    if getattr(config, "AUTH_MODE", "totp").lower() != "voucher":
        return redirect(url_for("token_page"))

    db = sqlite3.connect(get_voucher_db())
    db.row_factory = sqlite3.Row

    try:
        vouchers = db.execute("""
            SELECT code, expires_at
            FROM vouchers
            WHERE used_at IS NULL
              AND code IS NOT NULL
              AND datetime(expires_at) > datetime('now')
            ORDER BY id ASC
        """).fetchall()

        if not vouchers:
            flash("No unused vouchers available for reprinting.", "warning")
            return redirect(url_for("statistics_page"))

        generated = [
            {
                "code": row["code"],
                "expires_at": datetime.datetime.fromisoformat(
                    row["expires_at"]
                ).strftime("%B %d, %Y")
            }
            for row in vouchers
        ]

        return render_template(
            "voucher_print.html",
            business_name=config.BUSINESS_NAME,
            wifi_ssid=config.WIFI_SSID,
            vouchers=generated,
            generated_at=datetime.datetime.now().strftime(
                "%B %d, %Y %I:%M %p"
            )
        )

    finally:
        db.close()


def verify_access_code(code, mac):

    mode = getattr(config, "AUTH_MODE", "totp").lower()

    if mode == "totp":
        if not config.otp["enabled"]:
            return True

        return verify_otp(code)

    elif mode == "voucher":
        return verify_voucher(code, mac)

    else:
        app.logger.error(
            "Unknown authentication mode: %s", mode
        )
        return False



if __name__ == '__main__':

    mode = getattr(config, "AUTH_MODE", "totp").lower()

    if mode == "voucher":
        init_voucher_db()
        logging.info("Static voucher authentication enabled")

    logging.info("Welcome to OTPspot v" + version)
    run()
