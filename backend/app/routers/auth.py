from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import create_access_token
from app.core.settings import Settings, get_settings
from app.repositories.users import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenRequest(BaseModel):
    phone: str = "demo"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str


@router.post("/token", response_model=TokenResponse)
def issue_token(
    body: TokenRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    user = UserRepository(db).get_or_create_by_phone(body.phone)
    db.commit()
    token = create_access_token(str(user.id), settings)
    return TokenResponse(access_token=token, user_id=str(user.id))
