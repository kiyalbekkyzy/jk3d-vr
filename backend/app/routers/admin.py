"""Administrator: designer accounts, AI Guide add-on, AI usage per designer (FR-23, FR-24)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import hash_key, new_key, require_admin

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _designer_or_404(db: Session, designer_id: str) -> models.Designer:
    d = db.get(models.Designer, designer_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"designer '{designer_id}' not found")
    return d


@router.post("/designers", response_model=schemas.DesignerCreated, status_code=status.HTTP_201_CREATED)
def create_designer(body: schemas.DesignerCreate, db: Session = Depends(get_db)):
    if db.get(models.Designer, body.id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"designer '{body.id}' already exists")
    key = new_key()
    d = models.Designer(**body.model_dump(), key_hash=hash_key(key))
    db.add(d)
    db.commit()
    return schemas.DesignerCreated(**schemas.DesignerOut.model_validate(d).model_dump(), api_key=key)


@router.patch("/designers/{designer_id}", response_model=schemas.DesignerOut)
def update_designer(designer_id: str, body: schemas.DesignerUpdate, db: Session = Depends(get_db)):
    d = _designer_or_404(db, designer_id)
    for name, value in body.model_dump(exclude_unset=True).items():
        setattr(d, name, value)
    db.commit()
    return d


@router.post("/designers/{designer_id}/rotate-key", response_model=schemas.DesignerCreated)
def rotate_key(designer_id: str, db: Session = Depends(get_db)):
    d = _designer_or_404(db, designer_id)
    key = new_key()
    d.key_hash = hash_key(key)
    db.commit()
    return schemas.DesignerCreated(**schemas.DesignerOut.model_validate(d).model_dump(), api_key=key)


@router.get("/designers/{designer_id}/usage", response_model=schemas.UsageOut)
def usage(designer_id: str, month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-12"]),
          db: Session = Depends(get_db)):
    _designer_or_404(db, designer_id)
    y, m = map(int, month.split("-"))
    start = datetime(y, m, 1, tzinfo=timezone.utc)
    end = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=timezone.utc)
    rows = db.scalars(select(models.UsageRecord).where(
        models.UsageRecord.designer_id == designer_id,
        models.UsageRecord.created_at >= start, models.UsageRecord.created_at < end)).all()
    by_kind: dict[str, dict[str, int]] = {}
    for r in rows:
        k = by_kind.setdefault(r.kind, {"requests": 0, "chars": 0})
        k["requests"] += 1
        k["chars"] += r.chars
    return schemas.UsageOut(designer_id=designer_id, month=month, by_kind=by_kind,
                            total_requests=sum(k["requests"] for k in by_kind.values()),
                            total_chars=sum(k["chars"] for k in by_kind.values()))
