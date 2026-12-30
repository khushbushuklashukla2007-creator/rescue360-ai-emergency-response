"""Idempotent CLI script to seed an Admin account from environment variables.

Usage (from /backend):
  SEED_ADMIN_EMAIL=admin@example.com SEED_ADMIN_PASSWORD='StrongPassword!' .venv/bin/python scripts/seed_admin.py
"""

import os
import sys

# Ensure backend root is importable when run as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.common import AccountStatus, UserRole
from app.models.support import AuditLog
from app.models.users import User


def main() -> None:
    email = os.getenv("SEED_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("SEED_ADMIN_PASSWORD", "")
    full_name = os.getenv("SEED_ADMIN_NAME", "RESCUE360 Admin").strip()

    if not email or len(password) < 8:
        print("Error: set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD (min 8 chars).")
        sys.exit(1)

    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"Admin user already exists: {existing.email} (role={existing.role.value})")
            return

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            account_status=AccountStatus.ACTIVE,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        db.add(
            AuditLog(
                actor_user_id=admin.id,
                action="admin.seed_created",
                target_type="user",
                target_id=admin.id,
            )
        )
        db.commit()
        print(f"Created admin user: {admin.email} (id={admin.id})")


if __name__ == "__main__":
    main()
