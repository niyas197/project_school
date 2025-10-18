from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List

from app.database import get_db
from app.models import Expense, ExpenseGroupMember
from app.models import GroupRole, AuditEntity, AuditAction

from app.utils.audit import log_audit
from app.schemas import ExpenseCreate, ExpenseOut
from app.auth import get_current_user  # adjust path

router = APIRouter(prefix="/groups/{group_id}/expenses", tags=["expenses"])

def ensure_member(db: Session, group_id: int, user_id: int):
    m = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )).first()
    if not m:
        raise HTTPException(status_code=404, detail="Not a member of this group")

@router.get("", response_model=List[ExpenseOut])
def list_expenses(
    group_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    stmt = select(Expense).where(Expense.group_id == group_id).order_by(Expense.date.desc(), Expense.id.desc())
    return list(db.scalars(stmt).all())

@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    group_id: int,
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    ensure_member(db, group_id, payload.paid_by_id)  # payer must be a member
    row = Expense(group_id=group_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)

    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.expense,
        action=AuditAction.create,
        actor_id=me.id,
        entity_id=row.id,
        before=None,
        after={"id": row.id, "amount": float(row.amount), "paid_by_id": row.paid_by_id}
    )
    return row

@router.get("/{expense_id}", response_model=ExpenseOut)
def get_expense(
    group_id: int,
    expense_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    row = db.get(Expense, expense_id)
    if not row or row.group_id != group_id:
        raise HTTPException(status_code=404, detail="Expense not found")
    return row

@router.patch("/{expense_id}", response_model=ExpenseOut)
def update_expense(
    group_id: int,
    expense_id: int,
    partial: dict,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    row = db.get(Expense, expense_id)
    if not row or row.group_id != group_id:
        raise HTTPException(status_code=404, detail="Expense not found")

    # only admin can edit any expense; members can edit only their own
    mem = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == me.id
    )).first()
    if mem and mem.role != GroupRole.owner.value and row.paid_by_id != me.id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this expense")

    allowed = {"amount", "currency", "description", "date", "paid_by_id"}
    if not partial or not set(partial).issubset(allowed):
        raise HTTPException(status_code=400, detail="Invalid fields in PATCH body")
    if "paid_by_id" in partial:
        ensure_member(db, group_id, partial["paid_by_id"])

    # snapshot before
    before = {
        "amount": float(row.amount),
        "currency": row.currency,
        "description": row.description,
        "date": str(row.date),
        "paid_by_id": row.paid_by_id,
    }

    # apply changes
    for k, v in partial.items():
        setattr(row, k, v)

    db.add(row)
    db.commit()
    db.refresh(row)

    # snapshot after + audit
    after = {
        "amount": float(row.amount),
        "currency": row.currency,
        "description": row.description,
        "date": str(row.date),
        "paid_by_id": row.paid_by_id,
    }
    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.expense,
        action=AuditAction.update,
        actor_id=me.id,
        entity_id=row.id,
        before=before,
        after=after
    )
    return row

@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    group_id: int,
    expense_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    row = db.get(Expense, expense_id)
    if not row or row.group_id != group_id:
        raise HTTPException(status_code=404, detail="Expense not found")

    # only admin can delete any expense; members can delete only their own
    mem = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == me.id
    )).first()
    if mem and mem.role != GroupRole.owner.value and row.paid_by_id != me.id:
        raise HTTPException(status_code=403, detail="Not allowed to delete this expense")

    # snapshot before
    before = {"id": row.id, "amount": float(row.amount), "paid_by_id": row.paid_by_id}

    db.delete(row)
    db.commit()

    # audit
    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.expense,
        action=AuditAction.delete,
        actor_id=me.id,
        entity_id=expense_id,
        before=before,
        after=None
    )
    return
