from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, user_id: UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_phone(self, phone: str) -> User | None:
        return self.db.query(User).filter(User.phone == phone).one_or_none()

    def get_by_username(self, username: str) -> User | None:
        return self.db.query(User).filter(User.username == username).one_or_none()

    def get_or_create_by_phone(self, phone: str) -> User:
        """Phone-only helper (Bruno). Does not set username/password."""
        user = self.get_by_phone(phone)
        if user:
            return user
        user = User(phone=phone)
        self.db.add(user)
        self.db.flush()
        return user
