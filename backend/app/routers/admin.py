from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.settings import Settings, get_settings
from app.services.config_import import ConfigImportError, ConfigImportService

router = APIRouter(prefix="/admin", tags=["admin"])


class ImportRequest(BaseModel):
    directory: str = "config/bengaluru"


@router.post("/config/import")
def import_config(
    body: ImportRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_admin_key: str = Header(default=""),
) -> dict:
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        return ConfigImportService(db).import_dir(Path(body.directory))
    except ConfigImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
