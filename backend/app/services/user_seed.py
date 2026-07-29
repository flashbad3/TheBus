"""Seed users from config/demo_users.csv into the users table (hashed passwords)."""

from __future__ import annotations

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.passwords import hash_password
from app.models.user import User
from app.repositories.users import UserRepository


def seed_users_from_csv(db: Session, csv_path: Path, *, commit: bool = True) -> dict:
    """
    Insert users from CSV if username does not already exist.
    Passwords in the CSV are hashed before storage — login always checks the DB hash.
    """
    if not csv_path.is_file():
        raise FileNotFoundError(f"User seed file not found: {csv_path}")

    repo = UserRepository(db)
    created = 0
    skipped = 0

    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            username = (row.get("username") or "").strip()
            password = row.get("password") or ""
            if not username or not password:
                continue
            if repo.get_by_username(username):
                skipped += 1
                continue
            phone = (row.get("phone") or username).strip()
            # phone must be unique — reuse existing phone row by upgrading it
            existing_phone = repo.get_by_phone(phone)
            if existing_phone:
                existing_phone.username = username
                existing_phone.password_hash = hash_password(password)
                existing_phone.display_name = (row.get("display_name") or "").strip() or None
                existing_phone.email = (row.get("email") or "").strip() or None
                existing_phone.bio = (row.get("bio") or "").strip() or None
                db.flush()
                created += 1
                continue

            user = User(
                phone=phone,
                username=username,
                password_hash=hash_password(password),
                display_name=(row.get("display_name") or "").strip() or None,
                email=(row.get("email") or "").strip() or None,
                bio=(row.get("bio") or "").strip() or None,
            )
            db.add(user)
            db.flush()
            created += 1

    if commit:
        db.commit()
    return {"created": created, "skipped": skipped, "source": str(csv_path)}
