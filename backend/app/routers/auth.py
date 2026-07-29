from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.passwords import verify_password
from app.core.security import create_access_token, get_current_user_id
from app.core.settings import Settings, get_settings
from app.repositories.users import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenRequest(BaseModel):
    phone: str = "demo"


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str | None = None
    display_name: str | None = None


class ProfileResponse(BaseModel):
    user_id: str
    username: str | None
    display_name: str | None
    email: str | None
    phone: str
    bio: str | None
    created_at: str


def _token_for_user(user, settings: Settings) -> TokenResponse:
    token = create_access_token(str(user.id), settings)
    return TokenResponse(
        access_token=token,
        user_id=str(user.id),
        username=user.username,
        display_name=user.display_name,
    )


@router.post("/token", response_model=TokenResponse)
def issue_token(
    body: TokenRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Legacy / Bruno helper: get-or-create by phone (no password). Prefer /auth/login."""
    user = UserRepository(db).get_or_create_by_phone(body.phone)
    db.commit()
    return _token_for_user(user, settings)


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Validate username + password against the users table (password_hash), then issue JWT."""
    repo = UserRepository(db)
    user = repo.get_by_username(body.username.strip())
    if not user or not user.password_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    return _token_for_user(user, settings)


@router.get("/me", response_model=ProfileResponse)
def me(
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Logged-in profile loaded from the users table."""
    user = UserRepository(db).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return ProfileResponse(
        user_id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        phone=user.phone,
        bio=user.bio,
        created_at=user.created_at.isoformat() if user.created_at else "",
    )
