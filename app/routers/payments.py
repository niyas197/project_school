from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List

from app.utils.audit import log_audit
from app.models import AuditEntity, AuditAction

from app.database import get_db
from app.models import Payment, ExpenseGroupMember
from app.schemas import PaymentCreate, PaymentOut
from app.auth import get_current_user  # adjust path

router = APIRouter(prefix="/groups/{group_id}/payments", tags=["payments"])

def ensure_member(db: Session, group_id: int, user_id: int):
    m = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )).first()
    if not m:
        raise HTTPException(status_code=404, detail="Not a member of this group")

@router.get("", response_model=List[PaymentOut])
def list_payments(
    group_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    stmt = select(Payment).where(Payment.group_id == group_id).order_by(Payment.date.desc(), Payment.id.desc())
    return list(db.scalars(stmt).all())

@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(
    group_id: int,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    ensure_member(db, group_id, payload.from_user_id)
    ensure_member(db, group_id, payload.to_user_id)
    row = Payment(group_id=group_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)

    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.payment,
        action=AuditAction.create,
        actor_id=me.id,
        entity_id=row.id,
        before=None,
        after={"id": row.id, "amount": float(row.amount), "from_user_id": row.from_user_id, "to_user_id": row.to_user_id}
    )
    return row

@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment(
    group_id: int,
    payment_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    row = db.get(Payment, payment_id)
    if not row or row.group_id != group_id:
        raise HTTPException(status_code=404, detail="Payment not found")

    # snapshot before delete
    before = {
        "id": row.id,
        "from": row.from_user_id,
        "to": row.to_user_id,
        "amount": float(row.amount),
    }

    db.delete(row)
    db.commit()

    # Audit: payment deleted
    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.payment,
        action=AuditAction.delete,
        actor_id=me.id,
        entity_id=payment_id,
        before=before,
        after=None,
    )
    return
