from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List, Dict

from app.database import get_db
from app.models import Expense, Payment, ExpenseGroupMember
from app.schemas import BalanceRow, Settlement
from app.auth import get_current_user # adjust path

router = APIRouter(prefix="/groups/{group_id}/balances", tags=["balances"])

def ensure_member(db: Session, group_id: int, user_id: int):
    m = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )).first()
    if not m:
        raise HTTPException(status_code=404, detail="Not a member of this group")

@router.get("", response_model=List[BalanceRow])
def compute_balances(
    group_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)

    member_ids = [uid for (uid,) in db.execute(
        select(ExpenseGroupMember.user_id).where(ExpenseGroupMember.group_id == group_id)
    ).all()]
    mcount = max(len(member_ids), 1)

    # paid totals per user
    paid_rows = db.execute(
        select(Expense.paid_by_id, func.coalesce(func.sum(Expense.amount), 0))
        .where(Expense.group_id == group_id)
        .group_by(Expense.paid_by_id)
    ).all()
    paid_map: Dict[int, float] = {uid: float(total or 0) for uid, total in paid_rows}

    # total expenses → equal split owed per member
    total_expense = float(db.scalar(
        select(func.coalesce(func.sum(Expense.amount), 0)).where(Expense.group_id == group_id)
    ) or 0)
    owed_per_member = total_expense / mcount if mcount else 0
    owed_map = {uid: owed_per_member for uid in member_ids}

    balances = {uid: round(paid_map.get(uid, 0) - owed_map.get(uid, 0), 2) for uid in member_ids}

    # apply payments (from -> to)
    pay_rows = db.execute(
        select(Payment.from_user_id, Payment.to_user_id, func.coalesce(func.sum(Payment.amount), 0))
        .where(Payment.group_id == group_id)
        .group_by(Payment.from_user_id, Payment.to_user_id)
    ).all()
    for f, t, amt in pay_rows:
        amt = float(amt or 0)
        balances[f] = round(balances.get(f, 0) - amt, 2)
        balances[t] = round(balances.get(t, 0) + amt, 2)

    return [{"user_id": uid, "balance": bal} for uid, bal in balances.items()]

@router.get("/settlements", response_model=List[Settlement])
def suggested_settlements(
    group_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    rows = compute_balances(group_id, db, me)  # reuse logic
    debtors = sorted([r for r in rows if r["balance"] < -0.01], key=lambda x: x["balance"])   # most negative
    creditors = sorted([r for r in rows if r["balance"] > 0.01], key=lambda x: -x["balance"])  # most positive

    i = j = 0
    res: List[Settlement] = []
    while i < len(debtors) and j < len(creditors):
        owe_amt = min(-debtors[i]["balance"], creditors[j]["balance"])
        res.append(Settlement(
            from_user_id=debtors[i]["user_id"],
            to_user_id=creditors[j]["user_id"],
            amount=round(owe_amt, 2)
        ))
        debtors[i]["balance"] += owe_amt
        creditors[j]["balance"] -= owe_amt
        if abs(debtors[i]["balance"]) <= 0.01: i += 1
        if abs(creditors[j]["balance"]) <= 0.01: j += 1

    return res
