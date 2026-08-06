"""Parameter routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.params import ParamsResponse, ParamsUpdate
from app.services import audit_service, param_service

router = APIRouter(prefix="/params", tags=["params"])


@router.get("", response_model=ParamsResponse)
def get_params(db: Session = Depends(get_db)):
    return {
        "version": param_service.current_version(db),
        "groups": param_service.load_groups(db),
    }


@router.put("", response_model=ParamsResponse)
def put_params(body: ParamsUpdate, db: Session = Depends(get_db)):
    try:
        groups = param_service.update_groups(db, body.groups)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    audit_service.log(db, "params_update", {"groups": list(body.groups.keys())})
    return {"version": param_service.current_version(db), "groups": param_service.load_groups(db)}


@router.post("/reset", response_model=ParamsResponse)
def reset_params(db: Session = Depends(get_db)):
    groups = param_service.reset_groups(db)
    audit_service.log(db, "params_reset", {})
    return {"version": param_service.current_version(db), "groups": groups}

