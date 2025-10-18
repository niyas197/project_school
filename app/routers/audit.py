# app/routers/audit.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models import AuditLog, ExpenseGroupMember, GroupRole
from app.deps import get_current_user

router = APIRouter(prefix="/groups/{group_id}/audit", tags=["audit"])

@router.get("", response_model=list[dict])
def list_audit(
    group_id: int,
    db: Session = Depends(get_db),
    me = Depends(get_current_user),
):
    # must be member
    mem = db.scalars(
        select(ExpenseGroupMember).where(
            ExpenseGroupMember.group_id == group_id,
            ExpenseGroupMember.user_id == me.id
        )
    ).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Not a member of this group")

    # only owner/admin can view
    if mem.role != GroupRole.owner.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can view audit logs")

    rows = db.scalars(
        select(AuditLog).where(AuditLog.group_id == group_id).order_by(AuditLog.at.desc())
    ).all()

    # return plain dicts (so we don't expose SQLAlchemy objects)
    return [
        {
            "id": r.id,
            "group_id": r.group_id,
            "entity": r.entity,
            "entity_id": r.entity_id,
            "action": r.action,
            "actor_id": r.actor_id,
            "at": r.at,
            "before": r.before,
            "after": r.after,
        }
        for r in rows
    ]
