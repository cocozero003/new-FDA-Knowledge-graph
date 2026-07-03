import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy.exc import IntegrityError

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.auth import create_user, get_user_by_email  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the first admin user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", help="Admin password. If omitted, prompts securely.")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Admin password: ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")

    init_db()
    db = SessionLocal()
    try:
        existing = get_user_by_email(db, args.email)
        if existing is not None:
            raise SystemExit(f"User already exists: {args.email}")
        user = create_user(db, args.email, password, role="admin")
        print({"id": user.id, "email": user.email, "role": user.role})
    except IntegrityError as exc:
        db.rollback()
        raise SystemExit(f"Could not create admin user: {exc}") from exc
    finally:
        db.close()


if __name__ == "__main__":
    main()
