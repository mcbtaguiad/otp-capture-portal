#!/usr/bin/env python3

import sqlite3
import secrets
import hashlib
import datetime
import argparse
import os

base_dir = os.path.abspath(os.path.dirname(__file__))

# Load configuration
if os.path.isfile(os.path.join(base_dir, "config_custom.py")):
    import config_custom
    config = config_custom
else:
    import config

DB = config.voucher["database"]


def init_voucher_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)

    db = sqlite3.connect(DB, timeout=10)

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

        if "code" not in columns:
            db.execute("ALTER TABLE vouchers ADD COLUMN code TEXT")

        if "expires_at" not in columns:
            db.execute("ALTER TABLE vouchers ADD COLUMN expires_at TEXT")

        # Give existing vouchers 365 days from migration.
        migration_expiry = (
            datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=365)
        ).isoformat()

        db.execute("""
            UPDATE vouchers
            SET expires_at = ?
            WHERE expires_at IS NULL
        """, (migration_expiry,))

        db.commit()

        print(f"Voucher database initialized: {DB}")

    finally:
        db.close()


def generate_code():
    return secrets.token_hex(4).upper()


def generate_vouchers(number):
    init_voucher_db()

    db = sqlite3.connect(DB, timeout=10)

    generated = []

    try:
        db.execute("BEGIN IMMEDIATE")

        now = datetime.datetime.now(datetime.timezone.utc)
        expires_at = now + datetime.timedelta(days=365)

        for _ in range(number):

            for attempt in range(100):
                code = generate_code()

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

                    generated.append(code)
                    break

                except sqlite3.IntegrityError:
                    # Retry if the voucher code already exists.
                    continue

            else:
                raise RuntimeError(
                    "Unable to generate a unique voucher after 100 attempts."
                )

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    return generated


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="OTPSpot Static Voucher Generator"
    )

    parser.add_argument(
        "-n", "--number",
        type=int,
        default=1,
        help="Number of vouchers to generate"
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
