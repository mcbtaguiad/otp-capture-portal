#!/usr/bin/env python3

import sqlite3
import secrets
import hashlib
import datetime
import argparse
import os
import importlib.util


# base_dir = os.path.abspath(os.path.dirname(__file__))
#
# # Load configuration from app/config/config.py
# CONFIG_PATH = os.path.join(base_dir, "config", "config.py")
#
# spec = importlib.util.spec_from_file_location(
#     "otpspot_config",
#     CONFIG_PATH
# )
#
# config = importlib.util.module_from_spec(spec)
# spec.loader.exec_module(config)

base_dir = os.path.abspath(os.path.dirname(__file__))
use_reloader = False

# load configuration file
if os.path.isfile(base_dir+'/config_custom.py'):
    import config_custom
    config = config_custom
else:
    import config


# SQLite database
DB = config.voucher["database"]


def init_voucher_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)

    db = sqlite3.connect(DB)

    db.execute("""
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code_hash TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            used_at TEXT,
            used_by TEXT,
            bound_mac TEXT
        )
    """)

    db.commit()
    db.close()

    print(f"Voucher database initialized: {DB}")

def generate_code():
    return secrets.token_hex(4).upper()

def generate_vouchers(number):

    os.makedirs(os.path.dirname(DB), exist_ok=True)

    db = sqlite3.connect(DB)

    db.execute("""
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code_hash TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            used_at TEXT,
            used_by TEXT,
            bound_mac TEXT
        )
    """)

    db.commit()

    generated = []

    for _ in range(number):
        code = generate_code()

        code_hash = hashlib.sha256(
            code.encode("utf-8")
        ).hexdigest()

        db.execute("""
            INSERT INTO vouchers (
                code_hash,
                created_at
            )
            VALUES (?, ?)
        """, (
            code_hash,
            datetime.datetime.now().isoformat()
        ))

        generated.append(code)

    db.commit()
    db.close()

    return generated

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="OTPSpot Static Voucher Generator"
    )


    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize voucher database without generating vouchers"
    )

    args = parser.parse_args()

    if args.init_db:
        init_voucher_db()
        exit(0)

    if args.number < 1 or args.number > 10000:
        parser.error("Number must be between 1 and 10000")

    vouchers = generate_vouchers(args.number)

    print("\nOTPSpot Generated Vouchers\n")

    for voucher in vouchers:
        print(voucher)

    print("\nTotal:", len(vouchers))
