from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List

from app.database import get_db
from app.models import User, ExpenseGroup, ExpenseGroupMember, GroupRole
from app.schemas import (
    GroupCreate, GroupUpdate, GroupOut,
    GroupMemberCreate, GroupMemberOut
)

from app.utils.audit import log_audit
from app.models import AuditEntity, AuditAction

from app.routers.auth import get_current_user

router = APIRouter(prefix="/groups", tags=["groups"])

# --- helpers ---
def ensure_member(db: Session, group_id: int, user_id: int) -> ExpenseGroupMember:
    stmt = select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )
    m = db.scalars(stmt).first()
    if not m:
        raise HTTPException(status_code=404, detail="Not a member of this group")
    return m

# --- groups CRUD ---
@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    grp = ExpenseGroup(name=payload.name, description=payload.description, created_by_id=me.id)
    db.add(grp)
    db.flush()  # to get grp.id

    # creator is owner
    db.add(ExpenseGroupMember(group_id=grp.id, user_id=me.id, role=GroupRole.owner.value))

    # optional initial members
    if payload.member_ids:
        to_add = set(payload.member_ids) - {me.id}
        if to_add:
            users = db.scalars(select(User.id).where(User.id.in_(to_add))).all()
            for uid in users:
                db.add(ExpenseGroupMember(group_id=grp.id, user_id=uid, role=GroupRole.member.value))

    db.commit()
    db.refresh(grp)
    return grp

@router.get("", response_model=List[GroupOut])
def list_groups(
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    stmt = (
        select(ExpenseGroup)
        .join(ExpenseGroupMember, ExpenseGroupMember.group_id == ExpenseGroup.id)
        .where(ExpenseGroupMember.user_id == me.id)
        .order_by(ExpenseGroup.id.desc())
    )
    return list(db.scalars(stmt).all())

@router.get("/{group_id}", response_model=GroupOut)
def get_group(
    group_id: int,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    grp = db.get(ExpenseGroup, group_id)
    if not grp:
        raise HTTPException(status_code=404, detail="Group not found")
    return grp

@router.patch("/{group_id}", response_model=GroupOut)
def update_group(
    group_id: int,
    payload: GroupUpdate,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    mem = ensure_member(db, group_id, me.id)
    if mem.role != GroupRole.owner.value:
        raise HTTPException(status_code=403, detail="Only owner can update group")

    grp = db.get(ExpenseGroup, group_id)
    if not grp:
        raise HTTPException(status_code=404, detail="Group not found")

    if payload.name is not None:
        grp.name = payload.name
    if payload.description is not None:
        grp.description = payload.description

    db.add(grp)
    db.commit()
    db.refresh(grp)
    return grp

@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(
    group_id: int,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    mem = ensure_member(db, group_id, me.id)
    if mem.role != GroupRole.owner.value:
        raise HTTPException(status_code=403, detail="Only owner can delete group")
    grp = db.get(ExpenseGroup, group_id)
    if not grp:
        raise HTTPException(status_code=404, detail="Group not found")
    db.delete(grp)
    db.commit()
    return

# --- members management ---
@router.get("/{group_id}/members", response_model=List[GroupMemberOut])
def list_members(
    group_id: int,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    ensure_member(db, group_id, me.id)
    stmt = select(ExpenseGroupMember).where(ExpenseGroupMember.group_id == group_id)
    return list(db.scalars(stmt).all())

@router.post("/{group_id}/members", response_model=GroupMemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    group_id: int,
    payload: GroupMemberCreate,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    mem = ensure_member(db, group_id, me.id)
    if mem.role != GroupRole.owner.value:
        raise HTTPException(status_code=403, detail="Only owner can add members")

    exists = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == payload.user_id
    )).first()
    if exists:
        raise HTTPException(status_code=409, detail="User already a member")

    newm = ExpenseGroupMember(
        group_id=group_id,
        user_id=payload.user_id,
        role=payload.role
    )
    db.add(newm)
    db.commit()
    db.refresh(newm)

    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.group_member,
        action=AuditAction.add,
        actor_id=me.id,
        entity_id=newm.user_id,
        before=None,
        after={"user_id": newm.user_id, "role": newm.role}
    )

    return newm

@router.delete("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    group_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    mem = ensure_member(db, group_id, me.id)
    # owner can remove anyone; non-owner can only remove self
    if mem.role != GroupRole.owner.value and me.id != user_id:
        raise HTTPException(status_code=403, detail="Only owner can remove others")

    to_del = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )).first()
    if not to_del:
        raise HTTPException(status_code=404, detail="Member not found")

    db.delete(to_del)
    db.commit()
    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.group_member,
        action=AuditAction.remove,
        actor_id=me.id,
        entity_id=user_id,
        before={"user_id": to_del.user_id, "role": to_del.role},
        after=None
    )

    return


# --- NEW: update member role ---
@router.patch("/{group_id}/members/{user_id}", response_model=GroupMemberOut)
def update_member_role(
    group_id: int,
    user_id: int,
    payload: GroupMemberCreate,   # reuse to carry "role"
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    mem = ensure_member(db, group_id, me.id)
    if mem.role != GroupRole.owner.value:
        raise HTTPException(status_code=403, detail="Only owner can update member roles")

    target = db.scalars(select(ExpenseGroupMember).where(
        ExpenseGroupMember.group_id == group_id,
        ExpenseGroupMember.user_id == user_id
    )).first()
    if not target:
        raise HTTPException(status_code=404, detail="Member not found")

    before = {"user_id": target.user_id, "role": target.role}
    target.role = payload.role
    db.add(target)
    db.commit()
    db.refresh(target)

    log_audit(
        db,
        group_id=group_id,
        entity=AuditEntity.member,
        action=AuditAction.update,
        actor_id=me.id,
        entity_id=target.id,
        before=before,
        after={"user_id": target.user_id, "role": target.role}
    )
    return target
