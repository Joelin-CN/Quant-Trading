"""Signal routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.ws import broadcast_sync
from app.core.config import get_settings
from app.core.db import get_db
from app.execution.paper import PaperEngine
from app.models import Signal
from app.schemas.signals import SignalConfirm, SignalOut
from app.services import audit_service, live_service

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("", response_model=list[SignalOut])
def list_signals(status: str = "pending", db: Session = Depends(get_db)):
    q = select(Signal).order_by(Signal.created_at.desc())
    if status and status != "all":
        q = q.where(Signal.status == status)
    return list(db.execute(q).scalars())


@router.post("/{signal_id}/confirm")
def confirm(signal_id: int, body: SignalConfirm, db: Session = Depends(get_db)):
    sig = db.get(Signal, signal_id)
    if sig is None:
        raise HTTPException(status_code=404, detail="signal not found")
    if body.decision not in ("confirm", "reject"):
        raise HTTPException(status_code=422, detail="decision must be confirm or reject")
    if sig.status != "pending":
        raise HTTPException(status_code=409, detail=f"signal already {sig.status}")
    if body.mode == "live" and not get_settings().live_enabled:
        audit_service.log(
            db,
            "signal_confirm_blocked",
            {
                "signal_id": signal_id,
                "symbol": sig.symbol,
                "mode": body.mode,
                "reason": "live trading is not enabled",
            },
        )
        raise HTTPException(status_code=403, detail="live trading is not enabled")
    if body.mode == "live":
        return live_service.confirm_live(db, sig, body.decision)
    engine = PaperEngine(db)
    result = engine.confirm(sig, body.decision)
    audit_service.log(
        db,
        f"signal_{body.decision}",
        {"signal_id": signal_id, "symbol": sig.symbol, "mode": body.mode},
    )
    broadcast_sync("signal_status", {"id": signal_id, "status": result["status"]})
    return result
